import json
from pathlib import Path

import pytest

from common.incidents import InvalidEvent, classify, make_incident_id, validate_event
from handlers.incident_handler import handler

EVENTS = Path(__file__).resolve().parents[2] / "monitoring" / "test-events"
EXPECTED_KEYS = {
    "incidentId", "status", "severity", "category", "summary", "resource",
    "eventName", "eventSource", "eventTime", "awsRegion", "actor", "createdAt",
}


def load(name):
    return json.loads((EVENTS / name).read_text(encoding="utf-8-sig"))


def sg_detail(protocol, from_port, to_port, cidr="0.0.0.0/0"):
    item = {"ipProtocol": protocol, "ipRanges": {"items": [{"cidrIp": cidr}]}}
    if from_port is not None:
        item["fromPort"] = from_port
        item["toPort"] = to_port
    return {
        "eventName": "AuthorizeSecurityGroupIngress",
        "requestParameters": {"groupId": "sg-1", "ipPermissions": {"items": [item]}},
    }


# ---------- classification, using your real and synthetic events ----------
def test_real_open_ssh_is_high():
    result = classify(load("sg-open-ssh.json")["detail"])
    assert result["category"] == "SECURITY_GROUP_OPEN_TO_WORLD"
    assert result["severity"] == "HIGH"


def test_ipv6_open_is_detected():
    result = classify(load("synthetic/sg-open-ipv6.json")["detail"])
    assert result["category"] == "SECURITY_GROUP_OPEN_TO_WORLD"


def test_private_cidr_is_not_open_to_world():
    result = classify(load("synthetic/sg-open-private.json")["detail"])
    assert result["category"] == "SECURITY_GROUP_CHANGED"
    assert result["severity"] == "LOW"


def test_benign_create_is_unclassified():
    result = classify(load("sg-create-benign.json")["detail"])
    assert result["category"] == "UNCLASSIFIED"
    assert result["severity"] == "MEDIUM"


@pytest.mark.parametrize("name", ["cloudtrail-stoplogging.json", "cloudtrail-deletetrail.json"])
def test_logging_disabled_is_critical(name):
    result = classify(load(f"synthetic/{name}")["detail"])
    assert result["category"] == "AUDIT_LOGGING_DISABLED"
    assert result["severity"] == "CRITICAL"


def test_admin_policy_is_critical():
    result = classify(load("synthetic/iam-attach-admin.json")["detail"])
    assert result["category"] == "ADMIN_POLICY_ATTACHED"
    assert result["severity"] == "CRITICAL"


def test_readonly_policy_is_medium():
    result = classify(load("iam-attach-policy.json")["detail"])
    assert result["category"] == "IAM_POLICY_ATTACHED"
    assert result["severity"] == "MEDIUM"


# ---------- severity rules for open security groups ----------
@pytest.mark.parametrize(
    "protocol,low,high,expected",
    [
        ("tcp", 22, 22, "HIGH"),
        ("tcp", 3389, 3389, "HIGH"),
        ("tcp", 3306, 3306, "HIGH"),
        ("tcp", 20, 25, "HIGH"),
        ("tcp", 443, 443, "LOW"),
        ("tcp", 80, 80, "LOW"),
        ("tcp", 8080, 8080, "MEDIUM"),
        ("tcp", 0, 65535, "CRITICAL"),
        ("-1", None, None, "CRITICAL"),
    ],
)
def test_port_severity(protocol, low, high, expected):
    assert classify(sg_detail(protocol, low, high))["severity"] == expected


def test_highest_severity_wins():
    detail = sg_detail("tcp", 443, 443)
    detail["requestParameters"]["ipPermissions"]["items"].append(
        {"ipProtocol": "tcp", "fromPort": 22, "toPort": 22, "ipRanges": {"items": [{"cidrIp": "0.0.0.0/0"}]}}
    )
    assert classify(detail)["severity"] == "HIGH"


def test_private_range_is_ignored_when_mixed_with_world():
    detail = sg_detail("tcp", 22, 22, cidr="10.0.0.0/8")
    assert classify(detail)["category"] == "SECURITY_GROUP_CHANGED"


# ---------- validation ----------
@pytest.mark.parametrize(
    "bad",
    [
        "not a dict",
        None,
        {},
        {"detail-type": "AWS API Call via CloudTrail"},
        {"detail-type": "AWS API Call via CloudTrail", "detail": {"eventName": "X"}},
        {"detail-type": "Something else", "detail": {"eventID": "1", "eventName": "X", "eventSource": "s", "eventTime": "t"}},
    ],
)
def test_bad_events_are_rejected(bad):
    with pytest.raises(InvalidEvent):
        validate_event(bad)


def test_incident_id_is_stable_and_unique():
    a = load("sg-open-ssh.json")["detail"]
    b = load("sg-create-benign.json")["detail"]
    assert make_incident_id(a) == make_incident_id(a)
    assert make_incident_id(a) != make_incident_id(b)


# ---------- the handler, against fake AWS ----------
def test_handler_records_incident(incidents_table):
    result = handler(load("sg-open-ssh.json"), None)
    assert result["result"] == "recorded"
    assert result["severity"] == "HIGH"
    items = incidents_table.scan()["Items"]
    assert len(items) == 1
    assert items[0]["status"] == "DETECTED"


def test_stored_item_has_only_the_expected_fields(incidents_table):
    handler(load("sg-open-ssh.json"), None)
    item = incidents_table.scan()["Items"][0]
    assert set(item) == EXPECTED_KEYS  # the raw event is never stored


def test_duplicate_delivery_is_ignored(incidents_table):
    event = load("sg-open-ssh.json")
    assert handler(event, None)["result"] == "recorded"
    assert handler(event, None)["result"] == "duplicate"
    assert len(incidents_table.scan()["Items"]) == 1


def test_duplicate_flood_creates_one_incident(incidents_table):
    event = load("sg-open-ssh.json")
    results = [handler(event, None)["result"] for _ in range(20)]
    assert results.count("recorded") == 1
    assert results.count("duplicate") == 19
    assert len(incidents_table.scan()["Items"]) == 1


def test_different_events_make_different_incidents(incidents_table):
    handler(load("sg-open-ssh.json"), None)
    handler(load("synthetic/cloudtrail-stoplogging.json"), None)
    assert len(incidents_table.scan()["Items"]) == 2


def test_invalid_event_raises_so_it_reaches_the_dead_letter_queue(incidents_table):
    with pytest.raises(InvalidEvent):
        handler({"detail-type": "AWS API Call via CloudTrail", "detail": {}}, None)
    assert incidents_table.scan()["Items"] == []


def test_long_text_is_clipped(incidents_table):
    event = load("sg-create-benign.json")
    event["detail"]["eventID"] = "unique-long-1"
    event["detail"]["eventName"] = "X" * 5000
    handler(event, None)
    item = incidents_table.scan()["Items"][0]
    assert len(item["eventName"]) == 200
    assert len(item["summary"]) <= 200


def test_storage_failure_is_raised_not_swallowed(monkeypatch):
    monkeypatch.delenv("INCIDENTS_TABLE_NAME", raising=False)
    with pytest.raises(KeyError):
        handler(load("sg-open-ssh.json"), None)