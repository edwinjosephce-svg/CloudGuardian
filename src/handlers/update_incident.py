import json
import re

from botocore.exceptions import ClientError

from common.auth import get_caller, is_admin
from common.db import get_incidents_table
from common.helpers import now_iso
from common.logs import log, log_error
from common.responses import (
    bad_request,
    forbidden,
    not_found,
    response,
    server_error,
)


PREVIOUS_STATUS = {
    "RECORDED": "DETECTED",
    "INVESTIGATED": "RECORDED",
    "RESOLVED": "INVESTIGATED",
}


def handler(event, context):
    try:
        if not is_admin(event):
            log(
                "WARNING",
                "forbidden",
                context,
                action="update_incident",
                caller=get_caller(event),
            )
            return forbidden()

        params = event.get("pathParameters") or {}
        incident_id = params.get("incidentId", "")

        if not isinstance(incident_id, str) or not re.fullmatch(
            r"[a-f0-9]{32}", incident_id
        ):
            return bad_request(["Invalid incident ID"])

        try:
            body = json.loads(event.get("body") or "{}")
        except (json.JSONDecodeError, TypeError):
            return bad_request(["Invalid JSON"])

        if not isinstance(body, dict) or set(body) != {"status"}:
            return bad_request(["Only status is allowed"])

        status = body.get("status")

        if not isinstance(status, str) or status not in PREVIOUS_STATUS:
            return bad_request(["Invalid incident status"])

        table = get_incidents_table()
        caller = get_caller(event)
        updated_at = now_iso()

        try:
            table.update_item(
                Key={"incidentId": incident_id},
                UpdateExpression=(
                    "SET #s = :new, updatedAt = :time, "
                    "updatedBy = :caller"
                ),
                ConditionExpression=(
                    "attribute_exists(incidentId) AND #s = :old"
                ),
                ExpressionAttributeNames={
                    "#s": "status"
                },
                ExpressionAttributeValues={
                    ":new": status,
                    ":old": PREVIOUS_STATUS[status],
                    ":time": updated_at,
                    ":caller": caller,
                },
                ReturnValuesOnConditionCheckFailure="ALL_OLD",
            )

        except ClientError as exc:
            if exc.response["Error"]["Code"] == (
                "ConditionalCheckFailedException"
            ):
                if not exc.response.get("Item"):
                    return not_found()

                return response(
                    409,
                    {"message": "Invalid status transition"}
                )

            raise

        log(
            "INFO",
            "incident_status_updated",
            context,
            incidentId=incident_id,
            status=status,
            caller=caller,
        )

        return response(
            200,
            {
                "incidentId": incident_id,
                "status": status,
                "updatedAt": updated_at,
            },
        )

    except Exception as exc:
        log_error(
            "unexpected_error",
            context,
            exc,
            handler="update_incident",
        )
        return server_error()