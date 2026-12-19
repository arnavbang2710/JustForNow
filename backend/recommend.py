"""Explainable handover ranking. Only completed restorations count as experience."""

from collections import Counter
from datetime import datetime
import re


def words(reason):
    return set(re.findall(r"[a-z0-9]{4,}", reason.lower())) - {
        "with",
        "this",
        "from",
        "until",
        "during",
        "after",
        "before",
        "that",
        "have",
        "been",
        "were",
    }


def precedents(item, items):
    """Only prior, approved restorations in this workspace can inform a handover."""
    terms = words(item["reason"])
    matches = []
    for previous in items:
        if (
            not previous.get("restored_by_operator")
            or not previous["closed"]
            or previous["kind"] != item["kind"]
            or previous["id"] == item["id"]
        ):
            continue
        other = words(previous["reason"])
        shared = sorted(terms & other)
        same = previous["name"] == item["name"]
        if not same and not shared:
            continue
        matches.append(
            dict(
                name=previous["name"],
                owner=previous["owner"],
                at=previous["at"],
                same=same,
                shared=shared[:4],
                score=4 * int(same) + len(shared) / max(1, len(terms | other)),
            )
        )
    return sorted(
        matches,
        key=lambda m: (m["score"], datetime.fromisoformat(m["at"])),
        reverse=True,
    )


def rank_team(item, items, team, matches=None):
    """Prefer relevant successful reviews, breaking ties by open workload."""
    if item["closed"]:
        return []
    load = Counter(x["owner"] for x in items if not x["closed"])
    reason = words(item["reason"])
    if matches is None:
        matches = precedents(item, items)
    candidates = []
    for owner in team:
        if owner == item["owner"]:
            continue
        best = next((m for m in matches if m["owner"] == owner), None)
        basis = "No matching restorations"
        if best:
            basis = f'Previously restored {best["name"]}'
            if not best["same"]:
                basis += " · shared terms: " + ", ".join(best["shared"])
        candidates.append(
            dict(
                owner=owner,
                open=load[owner],
                basis=basis,
                score=best["score"] if best else 0,
            )
        )
    return sorted(candidates, key=lambda c: (-c["score"], c["open"], c["owner"]))


def enrich(s):
    for x in s["items"]:
        matches = [] if x["closed"] else precedents(x, s["items"])
        x["precedents"] = matches[:3]
        x["candidates"] = rank_team(x, s["items"], s["team"], matches)
