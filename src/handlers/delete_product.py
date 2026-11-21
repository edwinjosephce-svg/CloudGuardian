import logging

from botocore.exceptions import ClientError
from common.auth import is_admin
from common.db import get_table
from common.helpers import get_product_id, valid_product_id
from common.responses import bad_request,forbidden, not_found, response, server_error

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    try:
        if not is_admin(event):
            return forbidden()

        product_id = get_product_id(event)
        if not valid_product_id(product_id):
            return bad_request(["productId must be a valid UUID"])

        get_table().delete_item(
            Key={"productId": product_id},
            ConditionExpression="attribute_exists(productId)",
        )
        logger.info("product deleted %s", product_id)
        return response(200, {"message": "Deleted"})
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return not_found()
        logger.exception("delete_product failed")
        return server_error()
    except Exception:
        logger.exception("delete_product failed")
        return server_error()