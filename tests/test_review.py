from unittest.mock import Mock
import pytest
from backend import server
from backend.engine import seed, update, assess, shift
from backend.aws import Sandbox


def status(s, x):
    return assess(x, s["now"])[0]


def test_full_flow():
    s = seed()
    update(s, dict(action="detect"))
    x = s["items"][0]
    assert status(s, x) == "Pending"
    params = dict(action="confirm", id=x["id"], reason="Holiday backlog")
    with pytest.raises(ValueError):
        update(s, dict(**params, due=s["now"]))
    update(s, dict(**params, due=shift(s["now"], 24)))
    assert status(s, x) == "Scheduled"
    update(
        s,
        dict(action="handover", id=x["id"], owner=s["team"][1], note="Verify backlog"),
    )
    assert x["owner"] == s["team"][1]
    update(s, dict(action="advance"))
    assert status(s, x) == "Restore"
    request = dict(action="restore", id=x["id"])
    with pytest.raises(ValueError):
        update(s, request)
    request["approved"] = True
    update(s, request)
    assert x["current"] == "Enabled" and status(s, x) == "Resolved"
    with pytest.raises(ValueError):
        update(s, request)


@pytest.mark.parametrize("case", ["conflict", "missing", "busy", "extended"])
def test_reject_unsafe(case):
    s = seed()
    x = s["items"][0]
    if case == "conflict":
        update(s, dict(action="conflict", id=x["id"]))
    elif case == "missing":
        x["samples"] = []
    elif case == "busy":
        x["samples"] = [x["before"]] * 6
    else:
        update(
            s,
            dict(
                action="extend", id=x["id"], due=shift(s["now"], 24), reason="New sale"
            ),
        )
    assert status(s, x) == dict(extended="Scheduled", busy="Extend").get(
        case, "Blocked"
    )
    with pytest.raises(ValueError):
        update(s, dict(action="restore", id=x["id"], approved=True))


def test_two_tabs(tmp_path, monkeypatch):
    for key, value in dict(db=tmp_path / "session.db", aws=None, writes=False).items():
        monkeypatch.setattr(server, key, value, raising=False)
    old = server.transact(None)
    command = dict(action="advance", rev=old["rev"])
    new = server.transact(command)
    with pytest.raises(ValueError, match="Refresh"):
        server.transact(command)
    assert server.transact(None) == new


@pytest.mark.parametrize("case", ["clean", "missing", "edited", "events", "readonly"])
def test_aws_restore(case):
    aws = Sandbox.__new__(Sandbox)
    aws.name = "justfornow-demo-reporting-job"
    aws.events = Mock()
    aws.read = Mock(return_value=("ENABLED", "baseline"))
    aws.history = Mock(return_value=[("t", "DisableRule", "event")])
    s = dict(mode="AWS", now=seed()["now"], items=[], history=[])
    aws.sync(s)
    aws.read.return_value = ("DISABLED", "baseline")
    aws.sync(s)
    aws.sync(s)
    assert len(s["items"]) == 1
    x = s["items"][0]
    update(
        s,
        dict(
            action="confirm", id=x["id"], reason="Maintenance", due=shift(s["now"], 1)
        ),
    )
    s["now"] = shift(s["now"], 2)
    if case == "missing":
        x.pop("evidence")
    if case == "edited":
        aws.read.return_value = ("DISABLED", "changed target")
    if case == "events":
        aws.history.return_value.append(("t2", "PutRule", "another"))

    def run():
        update(
            s,
            dict(action="restore", id=x["id"], approved=True),
            None if case == "readonly" else lambda item: aws.restore(s, item),
        )

    if case == "clean":
        aws.read.side_effect = [("DISABLED", "baseline"), ("ENABLED", "baseline")]
        run()
        aws.events.enable_rule.assert_called_once_with(Name=aws.name)
        assert x["current"] == "Enabled"
    else:
        with pytest.raises(ValueError):
            run()
        aws.events.enable_rule.assert_not_called()
        assert x["current"] == "Disabled"
