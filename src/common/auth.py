import re


def get_groups(event):
    """Read the caller's Cognito groups from the claims API Gateway verified."""
    claims = ((event.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {}
    raw = claims.get("cognito:groups", "")
    if isinstance(raw, list):
        return set(raw)
    # REST APIs send groups as text, e.g. "admin" or "[admin user]"
    return {g for g in re.split(r"[,\s]+", str(raw).strip("[]")) if g}


def is_admin(event):
    return "admin" in get_groups(event)
def get_caller(event):
    """The caller's Cognito user ID (a random UUID). Never the email, never the token."""
    claims = ((event.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {}
    return str(claims.get("sub") or "unknown")