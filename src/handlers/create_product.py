import uuid

from common.auth import get_caller, is_admin
from common.db import get_table
from common.helpers import clean_fields, now_iso, parse_json_body
from common.logs import log, log_error
from common.responses import bad_request, forbidden, response, server_error
from common.validation import validate_product


def handler(event, context):
    try:
        if not is_admin(event):
            log("WARNING", "forbidden", context, action="create_product", caller=get_caller(event))
            return forbidden()

        data, error = parse_json_body(event)
        if error:
            log("INFO", "validation_failed", context, action="create_product", caller=get_caller(event))
            return bad_request([error])

        errors = validate_product(data)
        if errors:
            log("INFO", "validation_failed", context, action="create_product", caller=get_caller(event), problems=len(errors))
            return bad_request(errors)

        now = now_iso()
        item = {"productId": str(uuid.uuid4()), **clean_fields(data), "createdAt": now, "updatedAt": now}
        get_table().put_item(Item=item, ConditionExpression="attribute_not_exists(productId)")
        log("INFO", "admin_action", context, action="create_product", caller=get_caller(event), productId=item["productId"])
        return response(201, item)
    except Exception as exc:
        log_error("unexpected_error", context, exc, handler="create_product")
        return server_error()