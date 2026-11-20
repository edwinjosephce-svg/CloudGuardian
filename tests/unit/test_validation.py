import json
import pytest
from common.validation import validate_product
from common.responses import bad_request, server_error


def good():
    return {"name": "Laptop", "category": "Electronics", "price": 49999.0, "quantity": 5}


def test_valid_product_has_no_errors():
    assert validate_product(good()) == []


def test_missing_fields_are_reported():
    errors = validate_product({})
    assert "name is required" in errors
    assert "price is required" in errors


def test_negative_quantity_rejected():
    data = good()
    data["quantity"] = -1
    assert "quantity must not be negative" in validate_product(data)


def test_zero_price_rejected():
    data = good()
    data["price"] = 0
    assert "price must be greater than 0" in validate_product(data)


def test_string_price_rejected():
    data = good()
    data["price"] = "free"
    assert "price must be a number" in validate_product(data)


@pytest.mark.parametrize("price", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_price_rejected(price):
    data = good()
    data["price"] = price
    assert "price must be a finite number" in validate_product(data)


def test_boolean_quantity_rejected():
    data = good()
    data["quantity"] = True
    assert "quantity must be a whole number" in validate_product(data)


def test_blank_name_rejected():
    data = good()
    data["name"] = "   "
    assert "name must be a non-empty string" in validate_product(data)


def test_too_long_name_rejected():
    data = good()
    data["name"] = "x" * 101
    assert any("at most" in e for e in validate_product(data))


def test_unknown_field_rejected():
    data = good()
    data["isAdmin"] = True
    assert "unknown field: isAdmin" in validate_product(data)


def test_body_must_be_object():
    assert validate_product("not a dict") == ["Request body must be a JSON object"]


def test_partial_update_allows_missing_fields():
    assert validate_product({"quantity": 10}, partial=True) == []


def test_partial_update_still_validates_sent_fields():
    assert validate_product({"quantity": -5}, partial=True) != []


def test_bad_request_response_shape():
    resp = bad_request(["name is required"])
    assert resp["statusCode"] == 400
    assert json.loads(resp["body"])["errors"] == ["name is required"]


def test_server_error_hides_details():
    resp = server_error()
    assert resp["statusCode"] == 500
    assert "Traceback" not in resp["body"]


def test_nan_price_rejected():
    data = good()
    data["price"] = float("nan")
    assert "price must be a finite number" in validate_product(data)
