from backend.recommend import rank_team
from backend.engine import seed, update


def test_real_experience_and_load():
    s = seed()
    x = s["items"][0]
    owner = x["owner"]
    update(s, dict(id=x["id"], action="restore", approved=True))
    next_item = dict(
        x, id="new", closed=False, owner=s["team"][1], restored_by_operator=False
    )
    ranked = rank_team(next_item, s["items"], s["team"])
    assert ranked[0]["owner"] == owner
    assert all(c["owner"] != next_item["owner"] for c in ranked)
    assert "checkout-api" in ranked[0]["basis"]
    x.pop("restored_by_operator")
    ranked = rank_team(next_item, s["items"], s["team"])
    assert all(c["score"] == 0 for c in ranked)
    assert sorted(c["open"] for c in ranked) == [c["open"] for c in ranked]


def test_history_requires_a_distinct_verified_closed_change():
    from backend.recommend import precedents

    item = seed()["items"][0]
    prior = dict(item, id="old", closed="Restored", restored_by_operator=True)
    other = dict(prior, id="other", name="different-resource")
    ignored = [
        dict(prior, closed=False),
        dict(prior, id=item["id"]),
        dict(prior, kind="CloudWatch"),
        dict(prior, restored_by_operator=False),
    ]
    hits = precedents(item, ignored + [other, prior])
    assert [m["same"] for m in hits] == [True, False]
    assert "checkout" in hits[1]["shared"]
