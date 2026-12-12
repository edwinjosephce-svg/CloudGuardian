from common.auth import get_caller, is_admin
from common.db import get_incidents_table
from common.logs import log, log_error
from common.responses import forbidden, response, server_error


def handler(event, context):
    try:
        if not is_admin(event):
            log(
                "WARNING",
                "forbidden",
                context,
                action="list_incidents",
                caller=get_caller(event),
            )
            return forbidden()

        table = get_incidents_table()
        result = table.scan()
        items = result["Items"]

        while "LastEvaluatedKey" in result:
            result = table.scan(
                ExclusiveStartKey=result["LastEvaluatedKey"]
            )
            items.extend(result["Items"])

        log(
            "INFO",
            "admin_action",
            context,
            action="list_incidents",
            caller=get_caller(event),
        )

        return response(200, {
            "items": items,
            "count": len(items)
        })

    except Exception as exc:
        log_error(
            "unexpected_error",
            context,
            exc,
            handler="list_incidents",
        )
        return server_error()