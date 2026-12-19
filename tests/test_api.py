from http.client import HTTPConnection
import threading, json
import pytest
from backend import server


@pytest.fixture
def api(monkeypatch, tmp_path):
    with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as srv:
        host = "127.0.0.1:" + str(srv.server_port)
        for key, value in dict(
            host=host, aws=None, writes=False, db=tmp_path / "test.db"
        ).items():
            monkeypatch.setattr(server, key, value, raising=False)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()

        def request(path, body=None, **headers):
            conn = HTTPConnection(host, timeout=3)
            conn.request(
                "GET" if body is None else "POST",
                "/api/" + path,
                None if body is None else json.dumps(body),
                {"Origin": "http://" + host, "X-Session": server.token, **headers},
            )
            r = conn.getresponse()
            value = json.loads(r.read())
            conn.close()
            return r.status, value

        try:
            yield request
        finally:
            srv.shutdown()
            thread.join()


def test_local_operator_flow(api):
    code, state = api("state")
    assert code == 200
    action = dict(rev=state["rev"], action="detect")
    assert api("action", action, Origin="https://example.org")[0] == 403
    assert api("action", action, **{"X-Session": "missing"})[0] == 403
    code, pending = api("action", action)
    assert code == 200
    assert api("action", action)[0] == 409
    item = pending["items"][0]
    note = {"note": "until 10 AM tomorrow for the holiday sale"}
    assert api("propose", dict(note, action="restore"))[0] == 409
    code, draft = api("propose", note)
    assert code == 200 and draft["needs_confirmation"]
    assert api("state")[1] == pending
    code, scheduled = api(
        "action",
        dict(
            action="confirm",
            rev=pending["rev"],
            id=item["id"],
            due=draft["due"],
            reason=draft["reason"],
        ),
    )
    assert code == 200 and scheduled["items"][0]["status"] == "Scheduled"


def brief_request(api):
    state = api("state")[1]
    return dict(id=state["items"][0]["id"], rev=state["rev"], ai=False)


def test_preview_only(api):
    body = brief_request(api)
    assert api("brief", body, Origin="https://example.com")[0] == 403
    assert api("brief", dict(body, rev=-1))[0] == 409
    code, draft = api("brief", body)
    assert code == 200 and "Local rules" in draft["text"]
    assert api("slack", {"draft": draft["draft"]})[0] == 409


def test_slack_once(api, monkeypatch):
    from unittest.mock import Mock
    from backend import brief

    conn = Mock()
    response = conn.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = b"ok"
    monkeypatch.setattr(brief, "HTTPSConnection", conn)
    monkeypatch.setattr(server, "hook", "https://hooks.slack.com/services/T1/B2/secret")
    assert "secret" not in json.dumps(api("state"))
    preview = api("brief", brief_request(api))[1]
    body = dict(draft=preview["draft"])
    assert api("slack", dict(body, text="replacement"))[0] == 409
    conn.assert_not_called()
    assert api("slack", body) == (200, {"sent": True})
    assert api("slack", body)[0] == 409
    conn.assert_called_once_with("hooks.slack.com", timeout=6)
    payload = json.loads(conn.return_value.request.call_args.args[2])
    assert payload["blocks"][0]["text"] == dict(
        type="plain_text", text=preview["text"], emoji=False
    )


def test_changed_review_blocks_send(api, monkeypatch):
    monkeypatch.setattr(server, "hook", "invalid")
    request = brief_request(api)
    draft = api("brief", request)[1]
    assert api("action", dict(action="detect", rev=request["rev"]))[0] == 200
    assert "expired" in api("slack", dict(draft=draft["draft"]))[1]["error"]


@pytest.mark.parametrize(
    "answer", ["What demand did the last samples show?", "Send <@channel>?", None]
)
def test_bedrock_brief(api, monkeypatch, answer):
    from unittest.mock import Mock

    client = Mock()
    if answer:
        client.converse.return_value = {
            "stopReason": "end_turn",
            "output": {"message": {"content": [{"text": answer}]}},
        }
    else:
        client.converse.side_effect = RuntimeError("access denied")
    monkeypatch.setattr(server, "model", "test")
    monkeypatch.setattr(server, "bedrock", client)
    body = brief_request(api)
    local = api("brief", body)[1]["text"]
    client.converse.assert_not_called()
    result = api("brief", dict(body, ai=True))[1]["text"]
    client.converse.assert_called_once()
    assert result.split("Review question")[0] == local.split("Review question")[0]
    if answer and "@" not in answer:
        assert "Amazon Bedrock" in result and answer in result
    else:
        assert "Local rules" in result and "@channel" not in result


def test_forbid_alternate_destination():
    from backend.brief import deliver

    with pytest.raises(ValueError, match="webhook"):
        deliver("https://hooks.slack.com.example.org/services/a/b/c", "hello")


def test_shift_priorities(api):
    s = api("state")[1]
    body = dict(rev=s["rev"], ai=False)
    assert api("shift", body, **{"X-Session": "bad"})[0] == 403
    assert api("shift", dict(body, rev=-1))[0] == 409
    code, result = api("shift", body)
    assert code == 200 and result["source"] == "Local rules"
    assert "payments-fleet" in result["text"].splitlines()[1]
    assert all(0 <= x["score"] <= 100 for x in s["items"])
    assert api("state")[1] == s


def test_shift_ai(api, monkeypatch):
    from unittest.mock import Mock

    client = Mock()
    client.converse.return_value = {
        "stopReason": "end_turn",
        "output": {"message": {"content": [{"text": "A later edit requires review."}]}},
    }
    monkeypatch.setattr(server, "bedrock", client)
    monkeypatch.setattr(server, "model", "demo")
    body = dict(rev=api("state")[1]["rev"], ai=True)
    assert api("shift", body)[1]["source"] == "Amazon Bedrock"
    client.converse.side_effect = RuntimeError()
    assert api("shift", body)[1]["source"].startswith("Local rules")


def test_handover_reaches_preview_and_summary(api):
    s = api("state")[1]
    x = s["items"][0]
    owner = x["candidates"][0]["owner"]
    body = dict(
        rev=s["rev"],
        action="handover",
        id=x["id"],
        owner=owner,
        note="Verify the queue before restart.",
    )
    code, updated = api("action", body)
    assert code == 200
    req = dict(rev=updated["rev"], ai=False)
    text = api("brief", dict(req, id=x["id"]))[1]["text"]
    assert body["note"] in text and owner in text
    assert "Review:" in api("shift", req)[1]["text"]


def test_urgency_levels():
    from backend.brief import priority

    now = "2026-12-19T08:00:00+05:30"
    x = dict(status="Scheduled", kind="EventBridge", due="2026-12-19T03:00:00+00:00")
    assert priority(x, now) == ("Low", 20)
    assert priority(dict(x, kind="CloudWatch"), now) == ("High", 55)
    assert priority(dict(x, due=now), now) == ("Medium", 45)
    assert priority(dict(x, status="Blocked", due=None), now) == ("Critical", 100)
    assert priority(dict(x, status="Resolved"), now) == ("Closed", 0)


def test_local_slack_setup(api, monkeypatch):
    body = {"webhook": "https://hooks.slack.com/services/T1/B2/testvalue"}
    assert api("connect-slack", body)[0] == 409
    monkeypatch.setattr(server, "setup_slack", True)
    monkeypatch.setattr(server, "hook", None)
    monkeypatch.setattr(server, "drafts", server.Drafts())
    assert api("connect-slack", body, Origin="https://example.org")[0] == 403
    assert api("connect-slack", {"webhook": "https://example.org"})[0] == 409
    draft = api("brief", brief_request(api))[1]
    assert api("connect-slack", body) == (200, {"configured": True})
    state = api("state")[1]
    assert state["slack"] and not state["slackSetup"]
    assert "testvalue" not in json.dumps(state)
    assert not server.drafts.entries
    assert api("connect-slack", body)[0] == 409


def test_bedrock_operation_not_allowed(api, monkeypatch):
    from unittest.mock import Mock
    from botocore.exceptions import ClientError

    client = Mock()
    client.converse.side_effect = ClientError(
        {"Error": {"Code": "ValidationException", "Message": "Operation not allowed"}},
        "Converse",
    )
    monkeypatch.setattr(server, "bedrock", client)
    monkeypatch.setattr(server, "model", "apac.amazon.nova-lite-v1:0")
    body = brief_request(api)
    for route, payload, key in [
        ("shift", {"rev": body["rev"]}, "source"),
        ("brief", body, "text"),
    ]:
        status, result = api(route, dict(payload, ai=True))
        assert status == 200
        assert "Local rules" in result[key]
        assert "operation not allowed" in result[key]


def test_local_drafts(api, monkeypatch):
    from backend import local_ai

    state = api("state")[1]
    assert state["localAI"] and not state["model"]
    body = dict(rev=state["rev"], ai=True)
    blocked = next(x for x in state["items"] if x["name"] == "payments-fleet")
    monkeypatch.setattr(
        local_ai, "vectors", lambda words: {"edited": [1, 0], "changed": [1, 0]}
    )
    preview = api("brief", dict(body, id=blocked["id"]))[1]["text"]
    assert "Apple word embeddings" in preview and "latest edit" in preview
    report = api("shift", body)[1]
    assert "Apple word embeddings" in report["source"]
    highlights, queue = report["text"].split("Review queue")
    assert "payments-fleet" in highlights and "payments-fleet" in queue
    monkeypatch.setattr(local_ai, "vectors", lambda words: {})
    assert api("shift", body)[1]["source"] == "Local keyword matching"
    assert api("state")[1] == state


def test_ollama_drafts_and_offline_fallback(api, monkeypatch):
    from backend import gemma, local_ai
    from unittest.mock import Mock

    monkeypatch.setattr(server, "model", gemma.MODEL)
    monkeypatch.setattr(local_ai, "vectors", lambda words: {})
    generate = Mock(
        side_effect=[
            "Which edit changed the baseline?",
            '{"ids":[0,1]}',
            ValueError(),
            ValueError(),
            ValueError(),
        ]
    )
    monkeypatch.setattr(gemma, "generate", generate)
    state = api("state")[1]
    data = dict(rev=state["rev"], ai=True)
    item = dict(data, id=state["items"][0]["id"])
    assert gemma.LABEL in api("brief", item)[1]["text"]
    assert api("shift", data)[1]["source"] == gemma.LABEL
    assert "Gemma fallback" in api("brief", item)[1]["text"]
    assert "Gemma fallback" in api("shift", data)[1]["source"]
    assert "question" in api("propose", {"note": "sale through Friday"})[1]
    assert api("state")[1] == state
    assert generate.call_count == 5
