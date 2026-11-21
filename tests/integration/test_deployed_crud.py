import json
import os
import uuid

import boto3
import pytest

# These tests call REAL AWS, so they only run when you ask for them.
pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_INTEGRATION") != "1",
    reason="set RUN_INTEGRATION=1 to run against real AWS",
)

STACK = os.environ.get("CG_STACK", "cloudguardian-dev")
REGION = os.environ.get("CG_REGION", "ap-south-1")
lam = boto3.client("lambda", region_name=REGION)


def call(name, event):
    event.setdefault("requestContext", {"authorizer": {"claims": {"cognito:groups": "admin"}}})
    """Invoke a deployed function and return (status_code, parsed_body)."""
    resp = lam.invoke(FunctionName=f"{STACK}-{name}", Payload=json.dumps(event).encode())
    payload = json.loads(resp["Payload"].read())
    assert "FunctionError" not in resp, payload  # an unhandled crash is always a failure
    return payload["statusCode"], json.loads(payload["body"])


def by_id(product_id, body=None):
    event = {"pathParameters": {"productId": product_id}}
    if body is not None:
        event["body"] = json.dumps(body)
    return event


@pytest.fixture
def product():
    data = {
        "name": f"it-{uuid.uuid4().hex[:8]}",
        "category": "IntegrationTest",
        "price": 10.5,
        "quantity": 3,
    }
    status, body = call("create-product", {"body": json.dumps(data)})
    assert status == 201, body
    yield body
    # Always clean up, even if the test failed. A 404 here is fine.
    call("delete-product", by_id(body["productId"]))


def test_create_returns_product(product):
    assert product["category"] == "IntegrationTest"
    assert product["quantity"] == 3
    assert product["createdAt"] == product["updatedAt"]


def test_get_returns_same_product(product):
    status, body = call("get-product", by_id(product["productId"]))
    assert status == 200
    assert body["name"] == product["name"]


def test_list_contains_product(product):
    status, body = call("list-products", {})
    assert status == 200
    assert product["productId"] in [p["productId"] for p in body["items"]]


def test_update_changes_quantity_only(product):
    status, body = call("update-product", by_id(product["productId"], {"quantity": 9}))
    assert status == 200
    assert body["quantity"] == 9
    assert body["name"] == product["name"]


def test_delete_removes_product(product):
    assert call("delete-product", by_id(product["productId"]))[0] == 200
    assert call("get-product", by_id(product["productId"]))[0] == 404


def test_invalid_input_rejected():
    status, body = call("create-product", {"body": json.dumps({"name": "", "price": -5})})
    assert status == 400
    assert body["errors"]


def test_unknown_field_rejected():
    data = {"name": "x", "category": "c", "price": 1, "quantity": 1, "isAdmin": True}
    status, _ = call("create-product", {"body": json.dumps(data)})
    assert status == 400


def test_missing_product_returns_404():
    assert call("get-product", by_id(str(uuid.uuid4())))[0] == 404


def test_bad_id_returns_400():
    assert call("get-product", by_id("abc"))[0] == 400