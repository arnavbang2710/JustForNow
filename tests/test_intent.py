import json
import pytest
from backend.intent import proposal
from unittest.mock import Mock

NOW = "2026-12-31T19:00:00+00:00"
DUE = "2027-01-02T10:00:00+05:30"


def test_local_midnight():
    assert proposal("until 10 AM tomorrow for the sale", NOW) == dict(
        needs_confirmation=True, source="local", due=DUE, reason="the sale"
    )
    assert "question" in proposal("until Jan 2ish", NOW)


@pytest.mark.parametrize(
    "extra",
    [
        {"action": "restore"},
        {"due": "2026-12-01T10:00:00+05:30"},
        {"due": "2027-01-02T10:00:00"},
        {"reason": "fabricated"},
        {},
    ],
)
def test_constrained_bedrock(extra):
    client = Mock()
    payload = {"due": DUE, "reason": "peak demand", **extra}
    client.converse.return_value = {
        "stopReason": "end_turn",
        "output": {"message": {"content": [{"text": json.dumps(payload)}]}},
    }
    result = proposal("peak demand until Jan 2 at 10am", NOW, client, "test")
    assert result["needs_confirmation"]
    assert ("question" in result) == bool(extra)
    assert "action" not in result


def test_year_and_relative_times():
    assert proposal("Until 2 January 2027 at 10 AM IST for returns", NOW)["due"] == DUE
    assert (
        proposal("In 30 minutes for the sale", NOW)["due"]
        == "2027-01-01T01:00:00+05:30"
    )
    for text in [
        "Until 31 Feb 2027 at 10 AM for returns",
        "In 0 hours for sale",
        "In 9999 days for sale",
        "On 2 Jan for the sale",
    ]:
        assert "question" in proposal(text, NOW)
