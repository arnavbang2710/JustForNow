"""On-device semantic retrieval. Never infer an action or change priority."""

import json
import math
import re
import subprocess
import sys
from pathlib import Path

QUESTIONS = {
    "Blocked": [
        (
            "later change edited configuration overwrite teammate override",
            "Who made the latest edit, and which settings need to be preserved?",
        ),
        (
            "missing baseline original setting verified",
            "Where can the owner verify the original setting?",
        ),
        (
            "waiting evidence cloudtrail confirmed pause",
            "Which CloudTrail event confirms the pause?",
        ),
        (
            "restart pending verify reporting job",
            "What evidence confirms the job's current state?",
        ),
    ],
    "Restore": [
        (
            "alarm muted actions disabled maintenance errors",
            "Has maintenance ended, and what is the alarm reporting now?",
        ),
        (
            "rule disabled dependencies restart pause reports",
            "Are the scheduled job's dependencies ready, and is the pause still needed?",
        ),
        (
            "peak demand samples capacity headroom",
            "Does the latest demand still leave enough headroom at the original capacity?",
        ),
    ],
    "Scheduled": [
        (
            "review window owner hand over",
            "Who will check the change when the review window closes?",
        ),
        (
            "promotional emails campaign holiday marketing",
            "Who can confirm the campaign end time before email delivery resumes?",
        ),
        (
            "traffic capacity search warm peak demand",
            "Which demand samples will be available at the scheduled review?",
        ),
    ],
    "Extend": [
        (
            "demand peaked capacity headroom",
            "When will fresh demand samples show whether the original capacity is sufficient?",
        ),
        (
            "observations insufficient missing samples",
            "When will six complete observations be available for review?",
        ),
    ],
    "Pending": [
        (
            "temporary permanent reason review date",
            "Who can confirm whether this is temporary and set a review time?",
        ),
        (
            "pause job reports disabled",
            "Why was the job paused, and when should its owner review it?",
        ),
    ],
}


def vectors(words):
    if sys.platform != "darwin":
        return {}
    try:
        cache = Path(__file__).resolve().parents[1] / ".swift-cache"
        result = subprocess.run(
            [
                "/usr/bin/swift",
                "-module-cache-path",
                cache,
                str(Path(__file__).with_name("embeddings.swift")),
            ],
            input=json.dumps(sorted(words)),
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}


def similarity(texts):
    tokens = [
        set(re.findall(r"[a-z]{4,}", t.lower()))
        - {
            "this",
            "that",
            "with",
            "before",
            "after",
            "have",
            "still",
            "could",
            "would",
            "from",
        }
        for t in texts
    ]
    lookup = vectors(set.union(*tokens))

    def unit(words):
        values = [lookup[w] for w in words if w in lookup]
        total = [sum(col) for col in zip(*values)]
        norm = math.hypot(*total) or 1
        return [n / norm for n in total]

    matrix = [unit(t) for t in tokens]

    def score(i, j):
        common = len(tokens[i] & tokens[j]) / (
            math.sqrt(len(tokens[i]) * len(tokens[j])) or 1
        )
        return common + sum(a * b for a, b in zip(matrix[i], matrix[j]))

    return score, (
        "On-device AI · Apple word embeddings" if lookup else "Local keyword matching"
    )


def question(item):
    options = QUESTIONS[item["status"]]
    text = " ".join([item["title"], item["detail"], str(item["reason"])[:350]])
    score, source = similarity([text] + [example for example, _ in options])
    best = max(range(len(options)), key=lambda i: score(0, i + 1))
    return options[best][1], source


def digest(items):
    # Keep the highest priority item, then balance urgency and new evidence.
    score, source = similarity([x["title"] + " " + x["detail"] for x in items])
    selected = [0]
    remaining = set(range(1, len(items)))
    while remaining and len(selected) < 3:

        def relevance(i):
            return items[i]["score"] / 100 - 0.25 * max(score(i, j) for j in selected)

        pick = max(remaining, key=lambda i: (relevance(i), -i))
        remaining.remove(pick)
        if all(items[pick]["title"] != items[j]["title"] for j in selected):
            selected.append(pick)
    return (
        "\n".join(
            f'• {items[i]["name"]} — {items[i]["detail"].split(". ")[0].rstrip(".")}.'
            for i in sorted(selected)
        ),
        source,
    )
