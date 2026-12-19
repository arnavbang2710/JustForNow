"""AWS SDK integration using Moto for resources and recorded-shape CloudTrail events."""

from unittest.mock import Mock
import json
import boto3
import pytest
from moto import mock_aws

from backend import cloud, server
from backend.aws import Sandbox
from backend.engine import shift, assess

REGION = "ap-south-1"
NAME = "justfornow-demo-reporting-job"
REPORT = "arn:aws:lambda:ap-south-1:123456789012:function:report"
NOW = "2026-12-19T02:00:00+00:00"


def evidence(op="DisableRule", ident="a", name=NAME):
    return {
        "CloudTrailEvent": json.dumps(
            {
                "eventSource": "events.amazonaws.com",
                "eventName": op,
                "eventTime": NOW,
                "eventID": ident,
                "requestParameters": {"name": name},
            }
        )
    }


@pytest.fixture
def stack(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setattr(cloud, "timestamp", lambda: NOW)
    with mock_aws():
        table = boto3.resource("dynamodb").create_table(
            TableName="reviews",
            KeySchema=[dict(AttributeName="pk", KeyType="HASH")],
            AttributeDefinitions=[dict(AttributeName="pk", AttributeType="S")],
            BillingMode="PAY_PER_REQUEST",
        )
        events = boto3.client("events")
        arn = events.put_rule(
            Name=NAME, ScheduleExpression="rate(1 hour)", State="ENABLED"
        )["RuleArn"]
        events.put_targets(Rule=NAME, Targets=[dict(Id="one", Arn=REPORT)])
        aws = Sandbox(REGION, arn, REPORT)
        aws.table = table
        db = cloud.Journal(table)
        aws.trail = Mock()
        pages = aws.trail.get_paginator.return_value
        pages.paginate.return_value = [
            {"Events": [evidence(), evidence(), evidence(name="other")]}
        ]
        cloud.tick(aws, db)
        events.disable_rule(Name=NAME)
        yield aws, db, pages


def schedule(aws, db):
    s = cloud.transact(aws, db)
    x = s["items"][0]
    return cloud.transact(
        aws,
        db,
        dict(
            action="confirm",
            reason="Pause reporting for sale",
            id=x["id"],
            rev=s["rev"],
            due=shift(NOW, 1),
        ),
    )


def due(aws, db, monkeypatch):
    schedule(aws, db)
    monkeypatch.setattr(cloud, "timestamp", lambda: shift(NOW, 2))
    cloud.tick(aws, db)
    s = db.load()
    return dict(action="restore", id=s["items"][0]["id"], approved=True, rev=s["rev"])


def test_full_aws_path(stack, monkeypatch):
    aws, db, _ = stack
    published = []
    cloud.tick(aws, db, published.append)
    cloud.tick(aws, db, published.append)
    assert len(published) == 1
    request = due(aws, db, monkeypatch)
    assert aws.read()[0] == "DISABLED"
    assert len(db.load()["outbox"]) == 1
    with pytest.raises(ValueError, match="disabled"):
        cloud.transact(aws, db, request)
    monkeypatch.setattr(server, "aws", aws, raising=False)
    monkeypatch.setattr(server, "writes", True, raising=False)
    assert server.transact(request)["items"][0]["status"] == "Resolved"
    assert aws.read()[0] == "ENABLED"
    assert not db.load()["outbox"]
    with pytest.raises(ValueError):
        server.transact(request)


def test_stale_extension(stack, monkeypatch):
    aws, db, _ = stack
    request = due(aws, db, monkeypatch)
    s = cloud.transact(
        aws, db, dict(request, action="extend", due=shift(NOW, 4), reason="Still busy")
    )
    assert not s["outbox"]
    with pytest.raises(ValueError):
        cloud.transact(aws, db, request, True)
    assert aws.read()[0] == "DISABLED"


def test_delayed_evidence(stack, monkeypatch):
    aws, db, pages = stack
    pages.paginate.return_value = [{"Events": []}]
    request = due(aws, db, monkeypatch)
    s = db.load()
    assert assess(s["items"][0], s["now"])[0] == "Blocked"
    pages.paginate.return_value = [{"Events": [evidence()]}]
    with pytest.raises(ValueError, match="Refresh"):
        cloud.transact(aws, db, request, True)
    assert aws.read()[0] == "DISABLED"


def test_unknown_outcome(stack, monkeypatch):
    aws, db, _ = stack
    request = due(aws, db, monkeypatch)
    aws.events.enable_rule = Mock(side_effect=TimeoutError)
    with pytest.raises(TimeoutError):
        cloud.transact(aws, db, request, True)
    cloud.tick(aws, db)
    with pytest.raises(ValueError):
        cloud.transact(aws, db, dict(request, rev=db.load()["rev"]), True)
    aws.events.enable_rule.assert_called_once()


def test_conflicting_update(stack, monkeypatch):
    aws, db, pages = stack
    request = due(aws, db, monkeypatch)
    pages.paginate.return_value = [
        {"Events": [evidence(), evidence("PutTargets", "b")]}
    ]
    with pytest.raises(ValueError):
        cloud.transact(aws, db, request, True)
    assert db.load()["items"][0]["conflict"]
    assert aws.read()[0] == "DISABLED"


def test_dynamo_concurrency(stack):
    _, db, _ = stack
    a, b = db.load(), db.load()
    db.save(a)
    with pytest.raises(ValueError, match="Another operator"):
        db.save(b)


def test_delivery_retry(stack):
    aws, db, _ = stack
    with pytest.raises(TimeoutError):
        cloud.tick(aws, db, Mock(side_effect=TimeoutError))
    pending = db.load()["outbox"]
    published = []
    cloud.tick(aws, db, published.append)
    assert pending == published and len(published) == 1
    assert db.load()["outbox"] == []


def test_wrong_target(stack):
    aws, db, _ = stack
    aws.events.put_targets(Rule=NAME, Targets=[dict(Id="one", Arn=REPORT + "2")])
    with pytest.raises(ValueError, match="Unexpected"):
        cloud.tick(aws, db)


def test_watcher_entrypoint(stack, monkeypatch):
    aws, db, pages = stack
    monkeypatch.setenv("TABLE", db.table.name)
    monkeypatch.setenv("REPORT_ARN", REPORT)
    monkeypatch.setenv("RULE_ARN", aws.arn)
    monkeypatch.setenv("TOPIC", "")
    monkeypatch.setattr(
        cloud.Sandbox,
        "history",
        lambda self, since: [(NOW, "DisableRule", "one", "TestOperator")],
    )
    result = cloud.handler({"action": "restore", "approved": True}, None)
    assert result["open"] == 1
    assert db.load()["items"][0]["actor"] == "TestOperator"
    assert aws.read()[0] == "DISABLED"


def test_handover_replaces_outstanding_notice(stack):
    aws, db, _ = stack
    s = cloud.transact(aws, db)
    x = s["items"][0]
    s = cloud.transact(
        aws,
        db,
        dict(
            action="handover",
            rev=s["rev"],
            id=x["id"],
            owner="Holiday cover",
            note="Check pending reports",
        ),
    )
    assert len(s["outbox"]) == 1
    assert "Holiday cover" in s["outbox"][0]["message"]


def test_opt_in_sns_delivery(stack, monkeypatch):
    aws, db, _ = stack
    sns = boto3.client("sns")
    sqs = boto3.client("sqs")
    topic = sns.create_topic(Name="reviews")["TopicArn"]
    queue = sqs.create_queue(QueueName="notices")["QueueUrl"]
    arn = sqs.get_queue_attributes(QueueUrl=queue, AttributeNames=["QueueArn"])[
        "Attributes"
    ]["QueueArn"]
    sns.subscribe(TopicArn=topic, Protocol="sqs", Endpoint=arn)
    for k, v in dict(
        TABLE=db.table.name, REPORT_ARN=REPORT, RULE_ARN=aws.arn, TOPIC=topic
    ).items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(
        cloud.Sandbox,
        "history",
        lambda self, since: [(NOW, "DisableRule", "one", "Operator")],
    )
    cloud.handler({}, None)
    cloud.handler({}, None)
    result = sqs.receive_message(QueueUrl=queue, MaxNumberOfMessages=10)["Messages"]
    assert len(result) == 1 and "Was this pause temporary?" in result[0]["Body"]
    assert not db.load()["outbox"]


def test_inline_watcher(stack, monkeypatch):
    from pathlib import Path
    from textwrap import dedent
    from scripts.inline import render

    aws, db, _ = stack
    template = render(Path(__file__).resolve().parents[1])
    assert len(template.encode()) < 51200
    src = dedent(template.split("InlineCode: |")[-1].split("\n      Timeout:")[0])
    module = {}
    exec(compile(src, "index.py", "exec"), module)
    for k, v in dict(
        TABLE=db.table.name, REPORT_ARN=REPORT, RULE_ARN=aws.arn, TOPIC=""
    ).items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(
        module["Sandbox"],
        "history",
        lambda self, since: [(NOW, "DisableRule", "a", "Operator")],
    )
    assert module["handler"]({}, None)["open"] == 1
    assert db.load()["items"][0]["evidence"] == "a"
    assert aws.read()[0] == "DISABLED"


@pytest.fixture
def alarm_stack(stack):
    from backend.aws import Alarm

    aws, db, _ = stack
    name = "justfornow-demo-report-errors"
    arn = f"arn:aws:cloudwatch:{REGION}:123456789012:alarm:{name}"
    alarm = Alarm(boto3.Session(region_name=REGION), arn, REPORT, "123456789012")
    aws.alarm = alarm
    alarm.cw.put_metric_alarm(
        AlarmName=name,
        ActionsEnabled=True,
        MetricName="Errors",
        Namespace="AWS/Lambda",
        Dimensions=[dict(Name="FunctionName", Value="report")],
        Statistic="Sum",
        Period=300,
        EvaluationPeriods=1,
        Threshold=1,
        ComparisonOperator="GreaterThanOrEqualToThreshold",
    )
    alarm.trail = Mock()
    alarm.trail.get_paginator.return_value.paginate.return_value = [
        {
            "Events": [
                {
                    "CloudTrailEvent": json.dumps(
                        dict(
                            eventSource="monitoring.amazonaws.com",
                            eventName="DisableAlarmActions",
                            eventID="muted",
                            eventTime=NOW,
                            requestParameters=dict(alarmNames=[name]),
                        )
                    )
                }
            ]
        }
    ]
    cloud.tick(aws, db)
    alarm.cw.disable_alarm_actions(AlarmNames=[name])
    yield aws, db, alarm


def test_alarm_isolation(alarm_stack, monkeypatch):
    aws, db, alarm = alarm_stack
    request = due(aws, db, monkeypatch)
    before = db.load()
    assert len(before["items"]) == 2
    assert before["items"][0]["evidence"] == "muted"
    assert before["items"][1]["evidence"] == "a"
    after = cloud.transact(aws, db, request, True)
    assert after["items"][0]["closed"]
    assert not after["items"][1]["closed"]
    assert alarm.read()[0] == "ENABLED"
    assert aws.read()[0] == "DISABLED"


def test_alarm_guard(alarm_stack):
    aws, db, alarm = alarm_stack
    a = alarm.cw.describe_alarms(AlarmNames=[alarm.name])["MetricAlarms"][0]
    a["AlarmActions"] = ["arn:aws:sns:ap-south-1:123456789012:unexpected"]
    alarm.cw.describe_alarms = Mock(return_value={"MetricAlarms": [a]})
    with pytest.raises(ValueError, match="real actions"):
        cloud.transact(aws, db)
