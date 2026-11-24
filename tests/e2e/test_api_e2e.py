import base64
import json
import os
import urllib.error
import urllib.request
import uuid

import boto3
import pytest

# These tests log in and call the REAL API, so they only run when you ask for them.
pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_E2E") != "1",
    reason="set RUN_E2E=1 to run against the real API",
)

STACK = os.environ.get("CG_STACK", "cloudguardian-dev")
REGION = os.environ.get("CG_REGION", "ap-south-1")
ADMIN_EMAIL = "admin@cloudguardian.test"
USER_EMAIL = "user@cloudguardian.test"


# ---------- helpers ----------
def login(outputs, email, password):
    idp = boto3.client("cognito-idp", region_name=REGION)
    resp = idp.initiate_auth(
        ClientId=outputs["UserPoolClientId"],
        AuthFlow="USER_PASSWORD_AUTH",
        AuthParameters={"USERNAME": email, "PASSWORD": password},
    )
    return resp["AuthenticationResult"]["IdToken"]


def api(outputs, method, path, token=None, body=None):
    """Call the API and return (status_code, parsed_body)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(outputs["ApiUrl"] + path, data=data, method=method)
    if token:
        req.add_header("Authorization", token)
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status, text = resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        status, text = err.code, err.read().decode()
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def claims(token):
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def tamper(token):
    """Change one character in the signature, so the token is no longer valid."""
    head, payload, sig = token.split(".")
    i = len(sig) // 2
    sig = sig[:i] + ("A" if sig[i] != "A" else "B") + sig[i + 1:]
    return ".".join([head, payload, sig])


def password(name):
    value = os.environ.get(name)
    if not value:
        pytest.fail(f"set {name} in this terminal first")
    return value


# ---------- fixtures ----------
@pytest.fixture(scope="session")
def outputs():
    cfn = boto3.client("cloudformation", region_name=REGION)
    stack = cfn.describe_stacks(StackName=STACK)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}


@pytest.fixture(scope="session")
def admin_token(outputs):
    return login(outputs, ADMIN_EMAIL, password("CG_ADMIN_PASSWORD"))


@pytest.fixture(scope="session")
def user_token(outputs):
    return login(outputs, USER_EMAIL, password("CG_USER_PASSWORD"))


@pytest.fixture
def product(outputs, admin_token):
    data = {"name": f"e2e-{uuid.uuid4().hex[:8]}", "category": "E2E", "price": 10.5, "quantity": 3}
    status, body = api(outputs, "POST", "/products", admin_token, data)
    assert status == 201, body
    yield body
    api(outputs, "DELETE", f"/products/{body['productId']}", admin_token)  # cleanup, 404 is fine


# ---------- public and unauthenticated ----------
def test_health_is_public(outputs):
    status, body = api(outputs, "GET", "/health")
    assert status == 200
    assert body["status"] == "ok"


FAKE_ID = str(uuid.uuid4())


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/products"),
        ("POST", "/products"),
        ("GET", f"/products/{FAKE_ID}"),
        ("PATCH", f"/products/{FAKE_ID}"),
        ("DELETE", f"/products/{FAKE_ID}"),
    ],
)
def test_no_token_is_rejected(outputs, method, path):
    assert api(outputs, method, path, body={} if method in ("POST", "PATCH") else None)[0] == 401


def test_garbage_token_is_rejected(outputs):
    assert api(outputs, "GET", "/products", token="not-a-real-token")[0] == 401


def test_tampered_token_is_rejected(outputs, admin_token):
    # API Gateway may answer 401 or 403 here. What matters: it is rejected and no data comes back.
    status, body = api(outputs, "GET", "/products", token=tamper(admin_token))
    assert status in (401, 403)
    assert "items" not in body


# ---------- token contents ----------
def test_admin_token_contents(admin_token):
    c = claims(admin_token)
    assert c["token_use"] == "id"
    assert "admin" in c["cognito:groups"]
    assert c["exp"] - c["iat"] <= 3600  # tokens live at most one hour


def test_user_token_has_no_admin_group(user_token):
    assert "admin" not in claims(user_token).get("cognito:groups", [])


# ---------- normal user: read only ----------
def test_user_can_read(outputs, user_token, product):
    assert api(outputs, "GET", "/products", user_token)[0] == 200
    status, body = api(outputs, "GET", f"/products/{product['productId']}", user_token)
    assert status == 200
    assert body["name"] == product["name"]


def test_user_cannot_write_and_nothing_changes(outputs, user_token, admin_token, product):
    pid = product["productId"]
    new = {"name": "x", "category": "c", "price": 1, "quantity": 1}
    assert api(outputs, "POST", "/products", user_token, new)[0] == 403
    assert api(outputs, "PATCH", f"/products/{pid}", user_token, {"quantity": 99})[0] == 403
    assert api(outputs, "DELETE", f"/products/{pid}", user_token)[0] == 403
    status, body = api(outputs, "GET", f"/products/{pid}", admin_token)
    assert status == 200
    assert body["quantity"] == 3  # the forbidden update really did nothing


# ---------- admin: full lifecycle ----------
def test_admin_lifecycle(outputs, admin_token):
    data = {"name": f"e2e-{uuid.uuid4().hex[:8]}", "category": "E2E", "price": 20, "quantity": 1}
    status, created = api(outputs, "POST", "/products", admin_token, data)
    assert status == 201
    pid = created["productId"]
    assert api(outputs, "PATCH", f"/products/{pid}", admin_token, {"quantity": 7})[0] == 200
    assert api(outputs, "GET", f"/products/{pid}", admin_token)[1]["quantity"] == 7
    assert api(outputs, "DELETE", f"/products/{pid}", admin_token)[0] == 200
    assert api(outputs, "GET", f"/products/{pid}", admin_token)[0] == 404


# ---------- input validation over HTTPS ----------
def test_invalid_input_returns_400(outputs, admin_token):
    status, body = api(outputs, "POST", "/products", admin_token, {"name": "", "price": -5})
    assert status == 400
    assert body["errors"]


def test_unknown_field_returns_400(outputs, admin_token):
    data = {"name": "x", "category": "c", "price": 1, "quantity": 1, "isAdmin": True}
    assert api(outputs, "POST", "/products", admin_token, data)[0] == 400


def test_huge_name_returns_400(outputs, admin_token):
    data = {"name": "x" * 10_000, "category": "c", "price": 1, "quantity": 1}
    assert api(outputs, "POST", "/products", admin_token, data)[0] == 400


def test_bad_product_id_returns_400(outputs, admin_token):
    assert api(outputs, "GET", "/products/abc", admin_token)[0] == 400


def test_unknown_route_is_not_served(outputs, admin_token):
    assert api(outputs, "GET", "/nothing-here", admin_token)[0] in (403, 404)

    # ---------- Day 13: abuse cases ----------
@pytest.mark.parametrize(
    "name",
    ["'; DROP TABLE products; --", "<script>alert(1)</script>", "${jndi:ldap://x}", "../../etc/passwd"],
)
def test_hostile_strings_are_stored_as_plain_text(outputs, admin_token, name):
    data = {"name": name, "category": "abuse", "price": 1, "quantity": 1}
    status, created = api(outputs, "POST", "/products", admin_token, data)
    assert status == 201
    pid = created["productId"]
    try:
        status, body = api(outputs, "GET", f"/products/{pid}", admin_token)
        assert body["name"] == name  # returned exactly as stored, never executed
    finally:
        api(outputs, "DELETE", f"/products/{pid}", admin_token)


def test_injection_in_id_is_rejected(outputs, admin_token):
    assert api(outputs, "GET", "/products/%27%20OR%201%3D1", admin_token)[0] in (400, 403)


def test_empty_body_is_rejected(outputs, admin_token):
    assert api(outputs, "POST", "/products", admin_token)[0] == 400


def test_oversized_body_is_rejected(outputs, admin_token):
    data = {"name": "x" * 50_000, "category": "c", "price": 1, "quantity": 1}
    status, _ = api(outputs, "POST", "/products", admin_token, data)
    assert status == 400


def test_privilege_claim_in_body_is_ignored(outputs, user_token):
    data = {"name": "x", "category": "c", "price": 1, "quantity": 1, "cognito:groups": "admin"}
    assert api(outputs, "POST", "/products", user_token, data)[0] == 403


def test_unsupported_method_is_blocked(outputs, admin_token):
    assert api(outputs, "PUT", "/products", admin_token, {})[0] in (401, 403, 404, 405)