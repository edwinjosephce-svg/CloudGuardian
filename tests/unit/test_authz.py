import json
import uuid

import pytest

from common.auth import is_admin
from handlers.create_product import handler as create
from handlers.delete_product import handler as delete
from handlers.get_product import handler as get
from handlers.list_products import handler as list_all
from handlers.update_product import handler as update


def ctx(groups):
    claims = {} if groups is None else {"cognito:groups": groups}
    return {"authorizer": {"claims": claims}}


def good_body():
    return json.dumps({"name": "Laptop", "category": "Electronics", "price": 10, "quantity": 1})


def ev(groups, body=None, product_id=None):
    event = {"requestContext": ctx(groups)}
    if body is not None:
        event["body"] = body
    if product_id:
        event["pathParameters"] = {"productId": product_id}
    return event


@pytest.mark.parametrize("groups", ["user", None, "", "superadmin", "[user]"])
def test_non_admins_cannot_write(table, groups):
    pid = str(uuid.uuid4())
    assert create(ev(groups, good_body()), None)["statusCode"] == 403
    assert update(ev(groups, json.dumps({"quantity": 2}), pid), None)["statusCode"] == 403
    assert delete(ev(groups, product_id=pid), None)["statusCode"] == 403


def test_missing_request_context_is_forbidden(table):
    assert create({"body": good_body()}, None)["statusCode"] == 403


def test_admin_can_write(table):
    resp = create(ev("admin", good_body()), None)
    assert resp["statusCode"] == 201
    pid = json.loads(resp["body"])["productId"]
    assert update(ev("admin", json.dumps({"quantity": 2}), pid), None)["statusCode"] == 200
    assert delete(ev("admin", product_id=pid), None)["statusCode"] == 200


def test_regular_user_can_read(table):
    assert list_all(ev("user"), None)["statusCode"] == 200
    assert get(ev("user", product_id=str(uuid.uuid4())), None)["statusCode"] == 404


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("admin", True),
        ("[admin]", True),
        ("[user admin]", True),
        ("user,admin", True),
        ("user", False),
        ("superadmin", False),
        ("", False),
        (None, False),
    ],
)
def test_group_parsing(raw, expected):
    assert is_admin({"requestContext": ctx(raw)}) is expected