"""Adapters restricted to the reporting rule and its actionless sandbox alarm."""

from datetime import datetime, timezone, timedelta
import json
import time
from .engine import record, log

STACK = "justfornow-sandbox"


class Sandbox:
    kind = "EventBridge"
    pause = "DisableRule"
    alarm = None

    def __init__(
        self, region, rule_arn=None, report_arn=None, alarm_arn=None, session=None
    ):
        import boto3

        session = session or boto3.Session(region_name=region)
        self.events = session.client("events")
        self.trail = session.client("cloudtrail")
        if not rule_arn:
            stack = session.client("cloudformation").describe_stacks(StackName=STACK)[
                "Stacks"
            ][0]
            outputs = {v["OutputKey"]: v["OutputValue"] for v in stack["Outputs"]}
            rule_arn, report_arn = outputs["RuleArn"], outputs["ReportArn"]
            alarm_arn = outputs.get("AlarmArn")
            self.table = session.resource("dynamodb").Table(outputs["JournalName"])
        self.arn = rule_arn
        self.report = report_arn
        self.name = self.arn.split("/")[-1]
        if self.name != "justfornow-demo-reporting-job":
            raise ValueError("Unexpected sandbox rule.")
        self.account = self.arn.split(":")[4]
        if alarm_arn:
            self.alarm = Alarm(session, alarm_arn, self.report, self.account)

    def read(self):
        rule = self.events.describe_rule(Name=self.name)
        if rule["Arn"] != self.arn or rule.get("ManagedBy"):
            raise ValueError("Unexpected rule identity.")
        targets = self.events.list_targets_by_rule(Rule=self.name)
        if targets.get("NextToken") or len(targets["Targets"]) != 1:
            raise ValueError("Unexpected reporting targets.")
        if (
            targets["Targets"][0]["Arn"] != self.report
            or rule.get("ScheduleExpression") != "rate(1 hour)"
            or rule.get("EventPattern")
            or rule.get("State") not in ("ENABLED", "DISABLED")
        ):
            raise ValueError("Unexpected reporting configuration. Inspect the sandbox.")
        return rule["State"], json.dumps(
            [
                rule.get("ScheduleExpression"),
                rule.get("EventPattern"),
                rule.get("RoleArn"),
                rule.get("Description"),
                targets["Targets"],
            ],
            sort_keys=True,
        )

    def matches(self, e, args):
        return (
            e.get("eventSource") == "events.amazonaws.com"
            and (args.get("name") or args.get("rule")) == self.name
            and args.get("eventBusName", "default") == "default"
            and e["eventName"]
            in {
                "EnableRule",
                "DisableRule",
                "PutRule",
                "DeleteRule",
                "PutTargets",
                "RemoveTargets",
            }
        )

    def history(self, since):
        start = datetime.fromisoformat(since)
        found = {}
        page_num = 0
        for page in self.trail.get_paginator("lookup_events").paginate(
            LookupAttributes=[
                {
                    "AttributeKey": "ReadOnly",
                    "AttributeValue": "false",
                }
            ],
            StartTime=start,
            PaginationConfig={"PageSize": 50, "MaxItems": 1000},
        ):
            page_num += 1
            for event in page["Events"]:
                e = json.loads(event["CloudTrailEvent"])
                args = e.get("requestParameters") or {}
                if not e.get("errorCode") and self.matches(e, args):
                    actor = (
                        event.get("Username")
                        or (e.get("userIdentity") or {}).get("type")
                        or "Unidentified principal"
                    )
                    found[e["eventID"]] = (
                        e["eventTime"],
                        e["eventName"],
                        e["eventID"],
                        actor,
                    )
            if page.get("NextToken") and len(found) > 1:
                break
            if page.get("NextToken") and page_num >= 20:
                raise ValueError("Too much event history. Review the sandbox manually.")
        return sorted(found.values())

    def sync(self, s):
        self.observe(s, s)
        if self.alarm:
            self.alarm.observe(s, s.setdefault("alarm_state", {}))

    def observe(self, s, base):
        state, fingerprint = self.read()
        if "baseline" not in base:
            if state != "ENABLED":
                raise ValueError("Start monitoring before disabling the demo rule.")
            base.update(baseline=fingerprint, since=s["now"])
            s["team"] = ["Operator", "Holiday cover"]
        x = next(
            (x for x in s["items"] if x["name"] == self.name and not x["closed"]), None
        )
        if state == "DISABLED" and x is None:
            x = record(
                self.name,
                self.kind,
                "Enabled",
                "Disabled",
                "",
                "Operator",
                s["now"],
                connected=True,
            )
            s["items"].insert(0, x)
            log(
                s,
                x,
                "Sandbox state changed from Enabled to Disabled. Checking CloudTrail evidence.",
            )
        elif state == "ENABLED" and x:
            x.pop("restoring", None)
            x.update(current="Enabled", closed="Verified enabled in AWS.")
            log(s, x, x["closed"])
            base.update(since=s["now"], baseline=fingerprint)
            return
        if not x:
            return
        events = self.history(base["since"])
        if (
            fingerprint != base["baseline"]
            or len(events) > 1
            or (events and events[0][1] != self.pause)
        ):
            if not x["conflict"]:
                log(
                    s,
                    x,
                    "Configuration or event history changed. Manual review required.",
                )
            x["conflict"] = True
        if len(events) == 1 and events[0][1] == self.pause:
            if x.get("evidence") and x["evidence"] != events[0][2]:
                x["conflict"] = True
            else:
                if not x.get("evidence") and len(events[0]) > 3:
                    x["actor"] = events[0][3]
                    log(
                        s,
                        x,
                        f'CloudTrail confirmed {self.pause} by {x["actor"]} at {events[0][0]}.',
                    )
                x["evidence"] = events[0][2]
        elif not events:
            x.pop("evidence", None)

    def enable(self):
        self.events.enable_rule(Name=self.name)

    def restore(self, s, x):
        if self.alarm and x["kind"] == "CloudWatch":
            return self.alarm.restore(s["alarm_state"], x)
        base = s
        if x["name"] != self.name or not x.get("evidence"):
            raise ValueError(
                "Waiting for CloudTrail evidence. Refresh before approving."
            )
        history = self.history(base["since"])
        if (
            len(history) != 1
            or history[0][1] != self.pause
            or history[0][2] != x["evidence"]
            or self.read() != ("DISABLED", s["baseline"])
        ):
            raise ValueError("Rule or event history changed. Refresh and investigate.")
        self.enable()
        for _ in range(5):
            if self.read() == ("ENABLED", s["baseline"]):
                s["since"] = (
                    datetime.now(timezone.utc) + timedelta(seconds=1)
                ).isoformat()
                return
            time.sleep(1)
        raise ValueError("Enable requested, but verification is pending. Refresh.")


class Alarm(Sandbox):
    kind = "CloudWatch"
    pause = "DisableAlarmActions"

    def __init__(self, session, arn, report, account):
        self.name = "justfornow-demo-report-errors"
        self.arn = arn
        self.function = report.split(":")[-1]
        if (
            arn
            != f"arn:aws:cloudwatch:{session.region_name}:{account}:alarm:{self.name}"
        ):
            raise ValueError("Unexpected alarm identity.")
        self.cw = session.client("cloudwatch")
        self.trail = session.client("cloudtrail")

    def read(self):
        alarms = self.cw.describe_alarms(AlarmNames=[self.name])["MetricAlarms"]
        if len(alarms) != 1:
            raise ValueError("Expected one sandbox alarm.")
        a = alarms[0]
        if (
            a["AlarmArn"] != self.arn
            or a.get("MetricName") != "Errors"
            or a.get("Namespace") != "AWS/Lambda"
            or a.get("Dimensions") != [{"Name": "FunctionName", "Value": self.function}]
            or any(
                a.get(k)
                for k in ("AlarmActions", "OKActions", "InsufficientDataActions")
            )
            or not isinstance(a.get("ActionsEnabled"), bool)
        ):
            raise ValueError(
                "Sandbox alarm changed or has real actions. Manual review required."
            )
        config = {
            k: v
            for k, v in a.items()
            if not k.startswith("State")
            and k
            not in {
                "AlarmConfigurationUpdatedTimestamp",
                "ActionsEnabled",
                "EvaluationState",
            }
        }
        return (
            "ENABLED" if a["ActionsEnabled"] else "DISABLED",
            json.dumps(config, sort_keys=True),
        )

    def matches(self, e, args):
        names = args.get("alarmNames") or []
        if isinstance(names, dict):
            names = names.get("member", [])
        return (
            e.get("eventSource") == "monitoring.amazonaws.com"
            and (self.name in names if isinstance(names, list) else self.name == names)
            and e["eventName"]
            in {"EnableAlarmActions", "DisableAlarmActions", "DeleteAlarms"}
        ) or (
            e.get("eventSource") == "monitoring.amazonaws.com"
            and e["eventName"] in {"PutMetricAlarm", "PutCompositeAlarm"}
            and args.get("alarmName") == self.name
        )

    def enable(self):
        self.cw.enable_alarm_actions(AlarmNames=[self.name])
