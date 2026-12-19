import json
from unittest.mock import Mock
import pytest

from backend import gemma
from backend.intent import proposal


@pytest.fixture
def daemon(monkeypatch):
    connect = Mock()
    monkeypatch.setattr(gemma, "HTTPConnection", connect)
    response = connect.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(
        {
            "done": True,
            "done_reason": "stop",
            "message": {"content": "Is demand back to normal?"},
        }
    ).encode()
    return connect


def test_loopback_only(daemon):
    assert gemma.generate("Verify", "test", 90) == "Is demand back to normal?"
    daemon.assert_called_once_with("127.0.0.1", 11434, timeout=60)
    method, path, body, _ = daemon.return_value.request.call_args.args
    assert (method, path) == ("POST", "/api/chat")
    assert json.loads(body)["model"] == "gemma3:4b"
    daemon.return_value.close.assert_called_once()


@pytest.mark.parametrize(
    "bad",
    [
        b"oops",
        b"null",
        b'{"done":false}',
        b'{"done":true,"done_reason":"length"}',
        b'{"done":true,"done_reason":"stop","message":{"tool_calls":[{}]}}',
    ],
)
def test_reject_bad_generation(daemon, bad):
    daemon.return_value.getresponse.return_value.read.return_value = bad
    with pytest.raises(ValueError):
        gemma.generate("Verify", "test", 90)
    daemon.return_value.close.assert_called_once()


def test_review_is_only_a_proposal(daemon):
    content = dict(reason="holiday traffic", due="2026-12-25T10:00:00+05:30")
    for valid in (True, False):
        if not valid:
            content["action"] = "restore"
        daemon.return_value.getresponse.return_value.read.return_value = json.dumps(
            dict(
                done=True, done_reason="stop", message=dict(content=json.dumps(content))
            )
        ).encode()
        result = proposal(
            "holiday traffic through 25 Dec 2026 10 AM IST",
            "2026-12-24T00:00:00+00:00",
            None,
            gemma.MODEL,
        )
        assert result["needs_confirmation"] and "action" not in result
        assert (result.get("source") == "ollama") == valid
        assert (
            json.loads(daemon.return_value.request.call_args.args[2])["format"]
            == "json"
        )


@pytest.mark.parametrize(
    "reply",
    [
        '{"ids":[-1]}',
        '{"ids":[true]}',
        '{"ids":[1]}',
        '{"ids":[0],"text":"restore now"}',
    ],
)
def test_no_unverified_evidence(monkeypatch, reply):
    monkeypatch.setattr(gemma, "generate", lambda *a, **kw: reply)
    with pytest.raises(ValueError):
        gemma.highlights(
            [
                dict(
                    kind="Lambda",
                    risk="High",
                    title="Elevated",
                    detail="Demand peaked at 41.",
                )
            ]
        )
