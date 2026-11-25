import json
import logging

from botocore.exceptions import ClientError

from common.db import get_incidents_table
from common.helpers import now_iso
from common.incidents import InvalidEvent, actor_of, classify, clip, make_incident_id, validate_event

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    try:
        detail = validate_event(event)
    except InvalidEvent as exc:
        # Log why, never the event itself, then fail so the event reaches the dead-letter queue.
        logger.error(json.dumps({"message": "invalid event", "reason": str(exc)}))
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
            logger.info(json.dumps({"message": "duplicate event ignored", "incidentId": incident_id}))
            return {"result": "duplicate", "incidentId": incident_id}
        logger.exception("could not store incident")
        raise

    logger.info(json.dumps({
        "message": "incident recorded",
        "incidentId": incident_id,
        "severity": result["severity"],
        "category": result["category"],
    }))
    return {"result": "recorded", "incidentId": incident_id, "severity": result["severity"]}