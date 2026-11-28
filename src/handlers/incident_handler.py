from botocore.exceptions import ClientError

from common.db import get_incidents_table
from common.helpers import now_iso
from common.incidents import InvalidEvent, actor_of, classify, clip, make_incident_id, validate_event
from common.logs import log, log_error


def handler(event, context):
    try:
        detail = validate_event(event)
    except InvalidEvent as exc:
        # Log why, never the event itself, then fail so the event reaches the dead-letter queue.
        log("ERROR", "invalid_event", context, reason=str(exc))
        raise

    result = classify(detail)
    incident_id = make_incident_id(detail)

    item = {
        "incidentId": incident_id,
        "status": "DETECTED",
        "severity": result["severity"],
        "category": result["category"],
        "summary": clip(result["summary"]),
        "resource": clip(result["resource"] or "none"),
        "eventName": clip(detail["eventName"]),
        "eventSource": clip(detail["eventSource"]),
        "eventTime": clip(detail["eventTime"]),
        "awsRegion": clip(detail.get("awsRegion", event.get("region", "unknown"))),
        "actor": clip(actor_of(detail)),
        "createdAt": now_iso(),
    }

    try:
        get_incidents_table().put_item(Item=item, ConditionExpression="attribute_not_exists(incidentId)")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            log("INFO", "incident_duplicate", context, incidentId=incident_id, eventName=detail["eventName"])
            return {"result": "duplicate", "incidentId": incident_id}
        log_error("storage_error", context, exc, handler="incident_handler", incidentId=incident_id)
        raise

    log("INFO", "incident_recorded", context, incidentId=incident_id, severity=result["severity"],
        category=result["category"], eventName=detail["eventName"])
    return {"result": "recorded", "incidentId": incident_id, "severity": result["severity"]}