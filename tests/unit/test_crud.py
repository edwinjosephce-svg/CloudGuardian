import json
import uuid

from handlers.create_product import handler as create
from handlers.delete_product import handler as delete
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
    return {"name": "Laptop", "category": "Electronics", "price": 49999.5, "quantity": 5}


def create_one():
    resp = create(event(good()), None)
    assert resp["statusCode"] == 201
    return json.loads(resp["body"])


def test_create_returns_201_with_id(table):
    item = create_one()
    assert item["name"] == "Laptop"
    assert uuid.UUID(item["productId"])
    assert item["createdAt"] == item["updatedAt"]


def test_create_invalid_returns_400(table):
    resp = create(event({"name": "", "price": -1}), None)
    assert resp["statusCode"] == 400


def test_create_bad_json_returns_400(table):
    resp = create(event(raw="not json"), None)
    assert resp["statusCode"] == 400


def test_create_cannot_set_own_id(table):
    data = good()
    data["productId"] = "hacked"
    assert create(event(data), None)["statusCode"] == 400


def test_get_existing(table):
    item = create_one()
    resp = get(event(product_id=item["productId"]), None)
    assert resp["statusCode"] == 200
    assert json.loads(resp["body"])["name"] == "Laptop"


def test_get_missing_returns_404(table):
    assert get(event(product_id=str(uuid.uuid4())), None)["statusCode"] == 404


def test_get_bad_id_returns_400(table):
    assert get(event(product_id="abc"), None)["statusCode"] == 400


def test_list_returns_all(table):
    create_one()
    create_one()
    body = json.loads(list_all({}, None)["body"])
    assert body["count"] == 2


def test_list_empty(table):
    body = json.loads(list_all({}, None)["body"])
    assert body == {"items": [], "count": 0}


def test_update_changes_fields(table):
    item = create_one()
    resp = update(event({"quantity": 9}, item["productId"]), None)
    assert resp["statusCode"] == 200
    updated = json.loads(resp["body"])
    assert updated["quantity"] == 9
    assert updated["name"] == "Laptop"
    assert updated["updatedAt"] >= item["updatedAt"]


def test_update_name_works_despite_reserved_word(table):
    item = create_one()
    resp = update(event({"name": "Phone"}, item["productId"]), None)
    assert json.loads(resp["body"])["name"] == "Phone"


def test_update_missing_returns_404(table):
    resp = update(event({"quantity": 1}, str(uuid.uuid4())), None)
    assert resp["statusCode"] == 404


def test_update_empty_body_returns_400(table):
    item = create_one()
    assert update(event({}, item["productId"]), None)["statusCode"] == 400


def test_update_invalid_value_returns_400(table):
    item = create_one()
    assert update(event({"quantity": -3}, item["productId"]), None)["statusCode"] == 400


def test_delete_then_get_returns_404(table):
    item = create_one()
    assert delete(event(product_id=item["productId"]), None)["statusCode"] == 200
    assert get(event(product_id=item["productId"]), None)["statusCode"] == 404


def test_delete_missing_returns_404(table):
    assert delete(event(product_id=str(uuid.uuid4())), None)["statusCode"] == 404


def test_server_error_hides_details(monkeypatch):
    # No table fixture and no TABLE_NAME: the handler must fail safely.
    monkeypatch.delenv("TABLE_NAME", raising=False)
    resp = list_all({}, None)
    assert resp["statusCode"] == 500
    assert "TABLE_NAME" not in resp["body"]