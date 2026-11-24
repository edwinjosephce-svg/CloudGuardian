import json
import logging
import uuid

from handlers.create_product import handler as create
from handlers.get_product import handler as get
from handlers.list_products import handler as list_all
from handlers.update_product import handler as update

ADMIN = {"authorizer": {"claims": {"cognito:groups": "admin"}}}
def event(body=None, product_id=None, raw=None):
    return {
        "body": raw if raw is not None else (json.dumps(body) if body is not None else None),
        "pathParameters": {"productId": product_id} if product_id else None,
        "requestContext": ADMIN,
    }


def good():
    return {"name": "Laptop", "category": "Electronics", "price": 100, "quantity": 5}


def create_one(data=None):
    resp = create(event(data or good()), None)
    assert resp["statusCode"] == 201
    return json.loads(resp["body"])


def test_huge_name_rejected(table):
    data = good()
    data["name"] = "x" * 10_000
    assert create(event(data), None)["statusCode"] == 400


def test_unicode_name_accepted(table):
    data = good()
    data["name"] = "ലാപ്ടോപ്പ് 笔记本"
    item = create_one(data)
    resp = get(event(product_id=item["productId"]), None)
    assert json.loads(resp["body"])["name"] == data["name"]


def test_name_is_trimmed(table):
    data = good()
    data["name"] = "  Laptop  "
    assert create_one(data)["name"] == "Laptop"


def test_same_data_twice_makes_two_products(table):
    a = create_one()
    b = create_one()
    assert a["productId"] != b["productId"]
    assert json.loads(list_all({}, None)["body"])["count"] == 2


def test_body_json_null_rejected(table):
    assert create(event(raw="null"), None)["statusCode"] == 400


def test_body_json_array_rejected(table):
    assert create(event(raw="[1, 2, 3]"), None)["statusCode"] == 400


def test_float_quantity_rejected(table):
    data = good()
    data["quantity"] = 2.5
    assert create(event(data), None)["statusCode"] == 400


def test_cannot_change_created_at_via_update(table):
    item = create_one()
    resp = update(event({"createdAt": "2000-01-01"}, item["productId"]), None)
    assert resp["statusCode"] == 400


def test_uppercase_id_still_finds_product(table):
    item = create_one()
    resp = get(event(product_id=item["productId"].upper()), None)
    assert resp["statusCode"] == 200


def test_errors_are_logged_but_not_leaked(table, monkeypatch, caplog):
    monkeypatch.delenv("TABLE_NAME", raising=False)
    with caplog.at_level(logging.ERROR):
        resp = list_all({}, None)
    assert resp["statusCode"] == 500
    assert any(r.levelname == "ERROR" for r in caplog.records)
    assert "TABLE_NAME" not in resp["body"]
    
def test_oversized_body_rejected_before_parsing(table):
    resp = create(event(raw="x" * 20_000), None)
    assert resp["statusCode"] == 400
    assert "too large" in resp["body"]