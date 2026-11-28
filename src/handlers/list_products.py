from common.db import get_table
from common.logs import log_error
from common.responses import response, server_error


def handler(event, context):
    try:
        table = get_table()
        result = table.scan()
        items = result["Items"]
        # A scan returns at most 1 MB per call, so keep reading until done.
        while "LastEvaluatedKey" in result:
            result = table.scan(ExclusiveStartKey=result["LastEvaluatedKey"])
            items.extend(result["Items"])
        return response(200, {"items": items, "count": len(items)})
    except Exception as exc:
        log_error("unexpected_error", context, exc, handler="list_products")
        return server_error()