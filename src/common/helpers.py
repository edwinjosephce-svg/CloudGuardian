import json
import uuid
MAX_BODY_BYTES = 10_000
from datetime import datetime, timezone
from decimal import Decimal


def valid_product_id(value):
    try:
        return str(uuid.UUID(str(value))) == str(value).lower()
    except ValueError:
        return False


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def parse_json_body(event):
    """Return (data, error_message). Exactly one of them is None."""
    body = event.get("body") or ""
    if not isinstance(body, str):
        return None, "Request body must be valid JSON"
    if len(body) > MAX_BODY_BYTES:
        return None, "Request body too large"
    try:
        return json.loads(body), None
    except (json.JSONDecodeError, TypeError):
        return None, "Request body must be valid JSON"


def clean_fields(data):
    """Prepare validated fields for DynamoDB (floats are not allowed, Decimals are)."""
    out = {}
    for key, value in data.items():
        if key in ("name", "category"):
            out[key] = value.strip()
        elif key == "price":
            out[key] = Decimal(str(value))
        else:
            out[key] = value
    return out


def get_product_id(event):
    value = (event.get("pathParameters") or {}).get("productId")
    return value.lower() if isinstance(value, str) else value