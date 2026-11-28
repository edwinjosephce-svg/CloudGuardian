from common.db import get_table
from common.helpers import get_product_id, valid_product_id
from common.logs import log_error
from common.responses import bad_request, not_found, response, server_error


def handler(event, context):
    try:
        product_id = get_product_id(event)
        if not valid_product_id(product_id):
            return bad_request(["productId must be a valid UUID"])

        result = get_table().get_item(Key={"productId": product_id})
        if "Item" not in result:
            return not_found()
        return response(200, result["Item"])
    except Exception as exc:
        log_error("unexpected_error", context, exc, handler="get_product")
        return server_error()