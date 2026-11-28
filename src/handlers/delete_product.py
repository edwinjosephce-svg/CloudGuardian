from botocore.exceptions import ClientError

from common.auth import get_caller, is_admin
from common.db import get_table
from common.helpers import get_product_id, valid_product_id
from common.logs import log, log_error
from common.responses import bad_request, forbidden, not_found, response, server_error


def handler(event, context):
    try:
        if not is_admin(event):
            log("WARNING", "forbidden", context, action="delete_product", caller=get_caller(event))
            return forbidden()

        product_id = get_product_id(event)
        if not valid_product_id(product_id):
            return bad_request(["productId must be a valid UUID"])

        get_table().delete_item(
            Key={"productId": product_id},
            ConditionExpression="attribute_exists(productId)",
        )
        log("INFO", "admin_action", context, action="delete_product", caller=get_caller(event), productId=product_id)
        return response(200, {"message": "Deleted"})
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return not_found()
        log_error("storage_error", context, exc, handler="delete_product")
        return server_error()
    except Exception as exc:
        log_error("unexpected_error", context, exc, handler="delete_product")
        return server_error()