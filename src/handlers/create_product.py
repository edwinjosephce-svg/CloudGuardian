import logging
import uuid

from common.auth import is_admin
from common.db import get_table
from common.helpers import clean_fields, now_iso, parse_json_body
from common.responses import bad_request, forbidden, response, server_error
from common.validation import validate_product

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    try:
        if not is_admin(event):
            return forbidden()
        data, error = parse_json_body(event)
        if error:
            return bad_request([error])

        errors = validate_product(data)
        if errors:
            return bad_request(errors)

        now = now_iso()
        item = {"productId": str(uuid.uuid4()), **clean_fields(data), "createdAt": now, "updatedAt": now}
        get_table().put_item(Item=item, ConditionExpression="attribute_not_exists(productId)")
        logger.info("product created %s", item["productId"])
        return response(201, item)
    except Exception:
        logger.exception("create_product failed")
        return server_error()