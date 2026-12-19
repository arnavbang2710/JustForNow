"""One sandbox rule, one versioned DynamoDB record. No automatic restores."""

from datetime import datetime
import json
import os
from uuid import uuid4

from .aws import Sandbox
from .engine import log, timestamp, update


class Journal:
    def __init__(self, table):
        self.table = table

    def load(self):
        row = self.table.get_item(Key={"pk": "reporting"}, ConsistentRead=True).get(
            "Item"
        )
        if row:
            return json.loads(row["body"])
        return dict(
            mode="AWS",
            team=["Operator", "Holiday cover"],
            rev=0,
            items=[],
            history=[],
            outbox=[],
        )

    def save(self, s):
        # Reserve the next revision before any external side effect.
        rev = s["rev"]
        body = json.dumps({**s, "rev": rev + 1}, ensure_ascii=False)
        if len(body.encode()) > 390000:
            raise ValueError("Sandbox journal is full. Archive it before continuing.")
        try:
            self.table.put_item(
                Item={"pk": "reporting", "rev": rev + 1, "body": body},
                ConditionExpression=(
                    "attribute_not_exists(pk)" if not rev else "rev = :expected"
                ),
                **({"ExpressionAttributeValues": {":expected": rev}} if rev else {}),
            )
        except self.table.meta.client.exceptions.ConditionalCheckFailedException as exc:
            raise ValueError(
                "Another operator updated this review. Refresh first."
            ) from exc
        s["rev"] += 1


def notices(s):
    for x in s["items"]:
        if x["closed"]:
            continue
        if x.get("restoring"):
            kind = "Verify restore manually"
        elif x["conflict"]:
            kind = "Later edit detected"
        elif not x["due"]:
            kind = (
                "Were alarm actions muted temporarily?"
                if x["kind"] == "CloudWatch"
                else "Was this pause temporary?"
            )
        elif datetime.fromisoformat(x["due"]) <= datetime.fromisoformat(s["now"]):
            kind = "Review due"
        else:
            kind = "Review scheduled"
        key = [kind, x["owner"], x["due"]]
        if x.get("notified") == key:
            continue
        x["notified"] = key
        if kind == "Review scheduled":
            continue
        message = f'{kind} · {x["name"]} · {x["owner"]}. Open JustForNow to review.'
        log(s, x, message)
        s["outbox"].append(
            dict(id=uuid4().hex, change=x["id"], key=key, message=message)
        )
    # Never send a stale reminder after an extension, reassignment or resolution.
    active = {x["id"]: x.get("notified") for x in s["items"] if not x["closed"]}
    s["outbox"] = [m for m in s["outbox"] if active.get(m["change"]) == m["key"]]


def transact(aws, journal, command=None, writes=False):
    s = journal.load()
    s["now"] = timestamp()
    previous = json.dumps(s)
    aws.sync(s)
    notices(s)
    changed = previous != json.dumps(s)
    if command is not None:
        if changed or command.get("rev") != s["rev"]:
            if changed:
                journal.save(s)
            raise ValueError("State changed. Refresh and review before acting.")
        if command["action"] not in {"confirm", "extend", "handover", "restore"}:
            raise ValueError("Unavailable in the AWS sandbox.")

        def restore(x):
            if x.get("restoring") or not x.get("evidence"):
                raise ValueError("Check AWS and CloudTrail before approving.")
            x["restoring"] = True
            log(s, x, "Operator approved restoration. Awaiting AWS verification.")
            journal.save(s)
            aws.restore(s, x)
            x.pop("restoring")

        update(s, command, restore if writes else None)
        notices(s)
    if command is not None or changed:
        journal.save(s)
    return s


def tick(aws, journal, publish=None):
    s = transact(aws, journal)
    if publish:
        for m in list(s["outbox"]):
            publish(m)
            s["outbox"].remove(m)
            journal.save(s)
    return {"revision": s["rev"], "open": sum(not x["closed"] for x in s["items"])}


def handler(event, context):
    import boto3

    if boto3.DEFAULT_SESSION is None:
        boto3.setup_default_session()
    session = boto3.DEFAULT_SESSION
    aws = Sandbox(
        session.region_name,
        os.environ["RULE_ARN"],
        os.environ["REPORT_ARN"],
        os.getenv("ALARM_ARN"),
        session=session,
    )
    journal = Journal(session.resource("dynamodb").Table(os.environ["TABLE"]))
    topic = os.getenv("TOPIC")
    publish = None
    if topic:
        sns = session.client("sns")

        def publish(m):
            sns.publish(
                TopicArn=topic,
                Subject="JustForNow review",
                Message=m["message"] + " Reference " + m["id"],
            )

    return tick(aws, journal, publish)
