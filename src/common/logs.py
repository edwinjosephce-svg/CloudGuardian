import json
import logging
import os
import traceback

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# In Lambda, print the bare JSON line so CloudWatch Logs Insights can read every field.
if os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
    for _handler in logger.handlers:
        _handler.setFormatter(logging.Formatter("%(message)s"))


def log(level, event_name, context=None, **fields):
    """Write one JSON line. Never pass tokens, emails or request bodies in fields."""
    record = {"event": event_name, "level": level}
    request_id = getattr(context, "aws_request_id", None)
    if request_id:
        record["requestId"] = request_id
    record.update(fields)
    logger.log(getattr(logging, level), json.dumps(record, default=str))


def log_error(event_name, context=None, exc=None, **fields):
    if exc is not None:
        fields["errorType"] = type(exc).__name__
        fields["trace"] = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-2000:]
    log("ERROR", event_name, context, **fields)