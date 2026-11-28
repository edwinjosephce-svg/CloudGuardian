import json
import logging
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from botocore.exceptions import ClientError

import handlers.get_product as get_product_module
import handlers.incident_handler as incident_module
from common.auth import get_caller
from common.incidents import InvalidEvent
from common.logs import log, log_error
from handlers.create_product import handler as create
from handlers.delete_product import handler as delete
from handlers.get_product import handler as get
from handlers.incident_handler import handler as handle_incident

EVENTS = Path(__file__).resolve().parents[2] / "monitoring" / "test-events"
CONTEXT = SimpleNamespace(aws_request_id="req-123")


def load(name):
    return json.loads((EVENTS / name).read_text(encoding="utf-8-sig"))


def lines(caplog):
    """Every log message that is a JSON line, as a dict."""
    out = []
    for record in caplog.records:
        try:
            out.append(json.loads(record.getMessage()))
        except ValueError:
            pass
    return out


def names(caplog):
    return [entry["event"] for entry in lines(caplog)]


def ctx(groups, sub="user-123", email="person@example.com"):
    claims = {"cognito:groups": groups, "sub": sub, "email": email}
    return {"authorizer": {"claims": claims}}


GOOD = json.dumps({"name": "Laptop", "category": "Electronics", "price": 10, "quantity": 1})


# ---------- the helper ----------
def test_log_writes_one_json_line_with_request_id(caplog):
    with caplog.at_level(logging.INFO):
        log("INFO", "something_happened", CONTEXT, answer=42)
    entry = lines(caplog)[-1]
    assert entry == {"event": "something_happened", "level": "INFO", "requestId": "req-123", "answer": 42}


def test_log_works_without_a_context(caplog):
    with caplog.at_level(logging.INFO):
        log("INFO", "no_context")
    assert "requestId" not in lines(caplog)[-1]


def test_log_error_includes_type_and_trace(caplog):
    try:
        raise RuntimeError("boom")
    except RuntimeError as exc:
        with caplog.at_level(logging.INFO):
            log_error("unexpected_error", CONTEXT, exc, handler="x")
    entry = lines(caplog)[-1]
    assert entry["errorType"] == "RuntimeError"
    assert "RuntimeError" in entry["trace"]
    assert entry["level"] == "ERROR"


def test_get_caller_reads_only_the_user_id():
    assert get_caller({"requestContext": ctx("admin", sub="abc")}) == "abc"
    assert get_caller({}) == "unknown"


# ---------- who did what ----------
def test_forbidden_attempt_is_logged_with_caller_but_no_personal_data(table, caplog):
    event = {"body": GOOD, "requestContext": ctx("user", sub="user-123", email="person@example.com")}
    with caplog.at_level(logging.INFO):
        assert create(event, CONTEXT)["statusCode"] == 403
    entry = [e for e in lines(caplog) if e["event"] == "forbidden"][0]
    assert entry["caller"] == "user-123"
    assert entry["action"] == "create_product"
    assert "person@example.com" not in caplog.text


def test_admin_actions_are_logged_with_caller(table, caplog):
    admin = ctx("admin", sub="admin-999")
    with caplog.at_level(logging.INFO):
        created = create({"body": GOOD, "requestContext": admin}, CONTEXT)
        pid = json.loads(created["body"])["productId"]
        delete({"pathParameters": {"productId": pid}, "requestContext": admin}, CONTEXT)
    actions = [e for e in lines(caplog) if e["event"] == "admin_action"]
    assert [a["action"] for a in actions] == ["create_product", "delete_product"]
    assert all(a["caller"] == "admin-999" and a["productId"] == pid for a in actions)


def test_non_text_body_is_rejected_not_crashed(table):
    event = {"body": 123, "requestContext": ctx("admin")}
    assert create(event, CONTEXT)["statusCode"] == 400


# ---------- failure logging ----------
def test_unexpected_error_is_logged_and_hidden_from_the_caller(monkeypatch, caplog):
    def explode():
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(get_product_module, "get_table", explode)
    event = {"pathParameters": {"productId": str(uuid.uuid4())}}
    with caplog.at_level(logging.INFO):
        resp = get(event, CONTEXT)
    assert resp["statusCode"] == 500
    assert "secret internal detail" not in resp["body"]
    entry = [e for e in lines(caplog) if e["event"] == "unexpected_error"][0]
    assert entry["errorType"] == "RuntimeError"
    assert entry["handler"] == "get_product"


# ---------- incident handler logging ----------
def test_incident_recorded_then_duplicate_are_logged(incidents_table, caplog):
    event = load("sg-open-ssh.json")
    with caplog.at_level(logging.INFO):
        handle_incident(event, CONTEXT)
        handle_incident(event, CONTEXT)
    assert names(caplog) == ["incident_recorded", "incident_duplicate"]
    recorded = lines(caplog)[0]
    assert recorded["severity"] == "HIGH"
    assert "requestParameters" not in caplog.text  # the raw event is never logged


def test_invalid_event_is_logged_with_a_reason(incidents_table, caplog):
    with caplog.at_level(logging.INFO):
        with pytest.raises(InvalidEvent):
            handle_incident({"detail-type": "AWS API Call via CloudTrail", "detail": {}}, CONTEXT)
    entry = [e for e in lines(caplog) if e["event"] == "invalid_event"][0]
    assert "missing" in entry["reason"]


def test_storage_error_is_logged_and_raised(incidents_table, monkeypatch, caplog):
    class BrokenTable:
        def put_item(self, **kwargs):
            raise ClientError({"Error": {"Code": "ProvisionedThroughputExceededException", "Message": "slow down"}}, "PutItem")

    monkeypatch.setattr(incident_module, "get_incidents_table", lambda: BrokenTable())
    with caplog.at_level(logging.INFO):
        with pytest.raises(ClientError):
            handle_incident(load("sg-open-ssh.json"), CONTEXT)
    entry = [e for e in lines(caplog) if e["event"] == "storage_error"][0]
    assert entry["handler"] == "incident_handler"
    assert entry["errorType"] == "ClientError"