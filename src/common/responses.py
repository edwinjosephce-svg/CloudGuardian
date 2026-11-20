import json
from decimal import Decimal


def _default(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"Cannot serialize {type(value)}")


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=_default),
    }


def bad_request(errors):
    return response(400, {"message": "Validation failed", "errors": errors})


def unauthorized():
    return response(401, {"message": "Unauthorized"})


def forbidden():
    return response(403, {"message": "Forbidden"})


def not_found():
    return response(404, {"message": "Not found"})


def server_error():
    # Never leak internal details to the caller
    return response(500, {"message": "Internal server error"})