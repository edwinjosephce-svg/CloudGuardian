import os

import boto3
from botocore.exceptions import ClientError

from common.db import get_incidents_table
from common.logs import log

sns = boto3.client("sns")


def handler(event, context):
    topic_arn = os.environ["ALERT_TOPIC_ARN"]
    table = get_incidents_table()

    for record in event["Records"]:
        if record["eventName"] != "INSERT":
            continue

        item = record["dynamodb"]["NewImage"]
        severity = item["severity"]["S"]

        if severity not in ("HIGH", "CRITICAL"):
            continue

        incident_id = item["incidentId"]["S"]
        category = item["category"]["S"]
        summary = item["summary"]["S"]
        event_time = item["eventTime"]["S"]

        key = {"incidentId": incident_id}

        # Claim the incident before publishing.
        try:
            table.update_item(
                Key=key,
                UpdateExpression="SET alertState = :pending",
                ConditionExpression=(
                    "attribute_exists(incidentId) AND "
                    "attribute_not_exists(alertState)"
                ),
                ExpressionAttributeValues={
                    ":pending": "PUBLISHING"
                },
                ReturnValuesOnConditionCheckFailure="ALL_OLD",
            )

        except ClientError as exc:
            if exc.response["Error"]["Code"] != (
                "ConditionalCheckFailedException"
            ):
                raise

            previous = exc.response.get("Item", {})

            if not previous:
                continue

            if "alertMessageId" in previous:
                log(
                    "INFO",
                    "duplicate_alert_skipped",
                    context,
                    incidentId=incident_id,
                )
                continue

            # An earlier publish is still unresolved.
            raise

        message = (
            "CloudGuardian Security Alert\n\n"
            f"Severity: {severity}\n"
            f"Category: {category}\n"
            f"Summary: {summary}\n"
            f"Incident ID: {incident_id}\n"
            f"Event Time: {event_time}\n"
        )

        try:
            response = sns.publish(
                TopicArn=topic_arn,
                Subject=f"CloudGuardian - {severity} Security Alert",
                Message=message,
            )

        except ClientError as exc:
            status = exc.response["ResponseMetadata"]["HTTPStatusCode"]

            if 400 <= status < 500:
                table.update_item(
                    Key=key,
                    UpdateExpression="REMOVE alertState",
                    ConditionExpression="alertState = :pending",
                    ExpressionAttributeValues={
                        ":pending": "PUBLISHING"
                    },
                )
            raise

        table.update_item(
            Key=key,
            UpdateExpression=(
                "SET alertState = :sent, alertMessageId = :message_id"
            ),
            ConditionExpression="alertState = :pending",
            ExpressionAttributeValues={
                ":sent": "SENT",
                ":pending": "PUBLISHING",
                ":message_id": response["MessageId"],
            },
        )

        log(
            "INFO",
            "alert_sent",
            context,
            incidentId=incident_id,
            severity=severity,
        )