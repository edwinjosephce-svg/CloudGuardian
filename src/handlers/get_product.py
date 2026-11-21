import logging

from common.db import get_table
from common.helpers import get_product_id, valid_product_id
from common.responses import bad_request, not_found, response, server_error

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    try: 
        product_id = get_product_id(event)
        if not valid_product_id(product_id):
            return bad_request(["productId must be a valid UUID"])

        result = get_table().get_item(Key={"productId": product_id})
        if "Item" not in result:
            return not_found()
        return response(200, result["Item"])
    except Exception:
        logger.exception("get_product failed")
        return server_error()