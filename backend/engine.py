"""Decision rules shared by demo and sandbox. No model has write access."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

TEAM = ["Arnav Bang", "Aditi Shah", "Kabir Rao", "Maya Jain"]
CLOCK = "2026-12-26T10:00:00+05:30"


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def shift(t, hours):
    return (datetime.fromisoformat(t) + timedelta(hours=hours)).isoformat()


def log(state, item, message):
    state["history"].insert(
        0, dict(at=state["now"], name=item["name"], id=item["id"], message=message)
    )


def record(
    name, kind, before, after, reason, owner, at, due=None, samples=None, **extra
):
    return dict(
        id=uuid4().hex,
        name=name,
        kind=kind,
        before=before,
        after=after,
        current=after,
        reason=reason,
        owner=owner,
        original=owner,
        at=at,
        due=due,
        samples=samples,
        closed=False,
        conflict=False,
        **extra,
    )


def seed():
    s = dict(now=CLOCK, mode="Demo", rev=0, items=[], history=[], team=TEAM)
    rows = [
        (
            "checkout-api",
            "Lambda",
            20,
            80,
            "Extra checkout capacity for the Christmas sale.",
            0,
            -4,
            [
                13,
                22,
                34,
                51,
                60,
                47,
                30,
                28,
                19,
                14,
                12,
                10,
                13,
                9,
                8,
                11,
                10,
                8,
                7,
                9,
                8,
                6,
                8,
                7,
            ],
        ),
        (
            "orders-worker",
            "Lambda",
            15,
            60,
            "Process the gift order backlog after Christmas.",
            1,
            -3,
            [
                8,
                10,
                18,
                30,
                38,
                42,
                47,
                45,
                39,
                42,
                36,
                44,
                40,
                32,
                42,
                39,
                40,
                37,
                41,
                36,
                32,
                36,
                30,
                28,
            ],
        ),
        (
            "payments-fleet",
            "EC2",
            10,
            40,
            "Increase the capacity floor for festive traffic.",
            2,
            -2,
            [
                9,
                13,
                28,
                32,
                40,
                46,
                42,
                39,
                38,
                30,
                28,
                22,
                18,
                16,
                14,
                11,
                8,
                10,
                9,
                8,
                7,
                6,
                7,
                8,
            ],
        ),
        (
            "daily-reports",
            "EventBridge",
            "Enabled",
            "Disabled",
            "Pause nonessential reports during the sale.",
            0,
            -1,
            None,
        ),
        (
            "search-api",
            "Lambda",
            25,
            55,
            "Keep search warm through Boxing Day.",
            3,
            6,
            [12, 22, 47, 40, 36, 31, 25, 21, 22, 18, 20, 17],
        ),
        (
            "email-digest",
            "EventBridge",
            "Enabled",
            "Disabled",
            "Hold promotional emails until the holiday campaign ends.",
            1,
            24,
            None,
        ),
    ]
    for n, (name, k, b, a, why, who, due, samples) in enumerate(rows):
        item = record(
            name,
            k,
            b,
            a,
            why,
            TEAM[who],
            shift(CLOCK, -52 + n),
            shift(CLOCK, due),
            samples,
        )
        s["items"].append(item)
        s["now"] = item["at"]
        log(s, item, f'{item["owner"]} changed {b} → {a}. {why}')
    s["now"] = shift(CLOCK, -6)
    s["items"][2].update(current=65, conflict=True)
    log(s, s["items"][2], "A later update changed the capacity floor from 40 to 65.")
    s["now"] = CLOCK
    return s


def assess(x, now):
    if x["closed"]:
        return "Resolved", "Review closed", x["closed"]
    if x["current"] == x["before"] and x["before"] is not None:
        return (
            "Resolved",
            "Already restored",
            "The resource is already at the original setting.",
        )
    if x.get("restoring"):
        return (
            "Blocked",
            "Restart pending",
            "Verify the reporting job in AWS before any further changes.",
        )
    if x["conflict"] or x["current"] != x["after"]:
        return (
            "Blocked",
            "Later change detected",
            "The resource changed after this override. Restoring the old setting could overwrite a teammate’s work. Review the latest configuration with the owner.",
        )
    if not x["due"]:
        return (
            "Pending",
            "Was this temporary?",
            "Record the reason and review date, or confirm this is a permanent change.",
        )
    if datetime.fromisoformat(x["due"]) > datetime.fromisoformat(now):
        return (
            "Scheduled",
            "Review scheduled",
            "The review window is still open. The owner can extend it or hand it over.",
        )
    if x["before"] is None:
        return (
            "Blocked",
            "Missing baseline",
            "The original setting could not be verified.",
        )
    if x.get("connected") and not x.get("evidence"):
        return (
            "Blocked",
            "Waiting for evidence",
            "CloudTrail has not yet confirmed the pause. Check AWS again.",
        )
    if x["kind"] == "CloudWatch":
        return (
            "Restore",
            "Review muted alarm actions",
            "The alarm keeps evaluating errors while its actions are disabled. Verify maintenance is over before re-enabling actions. This sandbox alarm has no notification targets.",
        )
    if x["kind"] == "EventBridge":
        return (
            "Restore",
            "Review before restarting",
            "The rule is still disabled. Confirm its dependencies are ready and the pause is no longer necessary before enabling it.",
        )
    samples = x["samples"]
    if not samples or len(samples) < 6 or any(v is None for v in samples[-6:]):
        return (
            "Blocked",
            "Missing evidence",
            "Six recent observations are required for a capacity review.",
        )
    peak = max(samples[-6:])
    if peak > x["before"] * 0.8:
        return (
            "Extend",
            "Demand is still elevated",
            f"Recent demand peaked at {peak}. The original capacity of {x['before']} would leave less than 20% headroom. Extend the override and review again.",
        )
    return (
        "Restore",
        "Demand has settled",
        f"Peak demand was {peak} across the last six samples. The original capacity of {x['before']} leaves at least 20% headroom. No later changes detected.",
    )


def update(s, data, restore=None):
    action = data["action"]
    if action == "reset" and s["mode"] == "Demo":
        fresh = seed()
        fresh["rev"] = s["rev"]
        s.update(fresh)
        return
    if action == "advance" and s["mode"] == "Demo":
        s["now"] = shift(s["now"], 24)
        return
    if action == "detect" and s["mode"] == "Demo":
        item = record(
            "gift-summary-" + str(len(s["items"]) - 6 + 1),
            "EventBridge",
            "Enabled",
            "Disabled",
            "",
            TEAM[0],
            s["now"],
        )
        s["items"].insert(0, item)
        log(
            s,
            item,
            "Demo event received · DisableRule. Waiting for the owner's decision.",
        )
        return
    x = next((x for x in s["items"] if x["id"] == data.get("id")), None)
    if not x or x["closed"]:
        raise ValueError("Select an open change.")
    status = assess(x, s["now"])[0]
    if (
        action == "handover"
        and data.get("owner") in s["team"]
        and data["owner"] != x["owner"]
    ):
        note = str(data.get("note", "")).strip()[:300]
        if not note:
            raise ValueError("Provide handover instructions.")
        log(s, x, f'{x["owner"]} handed over to {data["owner"]}. {note}')
        x.update(owner=data["owner"], note=note)
    elif action in ("confirm", "extend") and status in (
        "Pending",
        "Scheduled",
        "Extend",
        "Restore",
    ):
        reason = str(data.get("reason", "")).strip()[:300]
        if not reason or (action == "confirm") != (status == "Pending"):
            raise ValueError("Check the change and enter a reason.")
        due = datetime.fromisoformat(data["due"])
        if not due.tzinfo or due <= max(
            datetime.fromisoformat(s["now"]),
            datetime.fromisoformat(x["due"] or s["now"]),
        ):
            raise ValueError("Pick a later review time.")
        x.update(due=due.isoformat(), reason=reason)
        log(s, x, f'Review set for {due.isoformat(timespec="minutes")}. {reason}')
    elif (
        action == "conflict"
        and s["mode"] == "Demo"
        and status in ("Scheduled", "Restore", "Extend")
    ):
        x["conflict"] = True
        if isinstance(x["after"], int):
            x["current"] += 10
        log(
            s,
            x,
            "Another engineer edited the configuration. Previous approval invalidated.",
        )
    elif action == "restore" and status == "Restore" and data.get("approved") is True:
        if s["mode"] != "Demo":
            if not restore:
                raise ValueError("Sandbox writes disabled.")
            restore(x)
        x.update(
            restored_by_operator=True,
            current=x["before"],
            closed="Original setting restored after operator approval.",
        )
        log(s, x, x["closed"])
    elif (
        action == "keep"
        and status in ("Pending", "Blocked", "Restore", "Scheduled", "Extend")
        and data.get("approved") is True
    ):
        x["closed"] = (
            "Operator acknowledged the current state. No configuration was changed."
        )
        log(s, x, x["closed"])
    else:
        raise ValueError(
            "This action is unavailable. Refresh and review the latest state."
        )
