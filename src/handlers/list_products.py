import logging

from common.db import get_table
from common.responses import response, server_error

logger = logging.getLogger()
logger.setLevel(logging.INFO)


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
    except Exception:
        logger.exception("list_products failed")
        return server_error()