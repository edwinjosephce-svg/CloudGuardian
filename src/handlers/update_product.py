from botocore.exceptions import ClientError

from common.auth import get_caller, is_admin
from common.db import get_table
from common.helpers import clean_fields, get_product_id, now_iso, parse_json_body, valid_product_id
from common.logs import log, log_error
from common.responses import bad_request, forbidden, not_found, response, server_error
from common.validation import validate_product


def handler(event, context):
    try:
        if not is_admin(event):
            log("WARNING", "forbidden", context, action="update_product", caller=get_caller(event))
            return forbidden()

        product_id = get_product_id(event)
        if not valid_product_id(product_id):
            return bad_request(["productId must be a valid UUID"])

        data, error = parse_json_body(event)
        if error:
            log("INFO", "validation_failed", context, action="update_product", caller=get_caller(event))
            return bad_request([error])

        errors = validate_product(data, partial=True)
        if not errors and not data:
            errors = ["At least one field must be provided"]
        if errors:
            log("INFO", "validation_failed", context, action="update_product", caller=get_caller(event), problems=len(errors))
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
        log("INFO", "admin_action", context, action="update_product", caller=get_caller(event),
            productId=product_id, fields=sorted(data))
        return response(200, result["Attributes"])
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return not_found()
        log_error("storage_error", context, exc, handler="update_product")
        return server_error()
    except Exception as exc:
        log_error("unexpected_error", context, exc, handler="update_product")
        return server_error()