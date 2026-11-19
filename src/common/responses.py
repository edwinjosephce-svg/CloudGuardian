import json


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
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