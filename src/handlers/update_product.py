import logging

from botocore.exceptions import ClientError

from common.db import get_table
from common.auth import is_admin
from common.helpers import clean_fields, get_product_id, now_iso, parse_json_body, valid_product_id
from common.responses import bad_request, forbidden, not_found, response, server_error
from common.validation import validate_product

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    try:        
        if not is_admin(event):
            return forbidden()
        product_id = get_product_id(event)
        if not valid_product_id(product_id):
            return bad_request(["productId must be a valid UUID"])

        data, error = parse_json_body(event)
        if error:
            return bad_request([error])

        errors = validate_product(data, partial=True)
        if not errors and not data:
            errors = ["At least one field must be provided"]
        if errors:
            return bad_request(errors)

        names, values, parts = {}, {}, []
        for i, (field, value) in enumerate(clean_fields(data).items()):
            names[f"#f{i}"] = field          # placeholders avoid DynamoDB reserved words like "name"
            values[f":v{i}"] = value
            parts.append(f"#f{i} = :v{i}")
        names["#u"] = "updatedAt"
        values[":now"] = now_iso()
        parts.append("#u = :now")

        result = get_table().update_item(
            Key={"productId": product_id},
            UpdateExpression="SET " + ", ".join(parts),
            ConditionExpression="attribute_exists(productId)",
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
            ReturnValues="ALL_NEW",
        )
        return response(200, result["Attributes"])
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return not_found()
        logger.exception("update_product failed")
        return server_error()
    except Exception:
        logger.exception("update_product failed")
        return server_error()