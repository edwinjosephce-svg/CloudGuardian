import json
from src.handlers.health import handler

def test_health_returns_ok():
    resp = handler({}, None)
    assert resp["statusCode"] == 200
    assert json.loads(resp["body"])["status"] == "ok"