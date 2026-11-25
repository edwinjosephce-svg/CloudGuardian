import hashlib

SENSITIVE_PORTS = {22, 3389, 1433, 3306, 5432, 5439, 6379, 9200, 11211, 27017}
WEB_PORTS = {80, 443}
SEVERITY_ORDER = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
REQUIRED_DETAIL_FIELDS = ("eventID", "eventName", "eventSource", "eventTime")
MAX_TEXT = 200


class InvalidEvent(ValueError):
    """The event is malformed. Retrying will not help, so it should go to the dead-letter queue."""


def clip(value, limit=MAX_TEXT):
    return str(value)[:limit]


def validate_event(event):
    """Return the CloudTrail record inside the EventBridge event, or raise InvalidEvent."""
    if not isinstance(event, dict):
        raise InvalidEvent("event must be an object")
    if event.get("detail-type") != "AWS API Call via CloudTrail":
        raise InvalidEvent("unexpected detail-type")
    detail = event.get("detail")
    if not isinstance(detail, dict):
        raise InvalidEvent("detail is missing")
    missing = [f for f in REQUIRED_DETAIL_FIELDS if not isinstance(detail.get(f), str) or not detail[f]]
    if missing:
        raise InvalidEvent("detail is missing: " + ", ".join(missing))
    return detail


def make_incident_id(detail):
    """Same event in, same ID out. This is what makes duplicates detectable."""
    key = "|".join([detail["eventID"], detail["eventName"], detail["eventSource"]])
    return hashlib.sha256(key.encode()).hexdigest()[:32]


def actor_of(detail):
    identity = detail.get("userIdentity")
    if isinstance(identity, dict):
        return str(identity.get("arn") or identity.get("principalId") or identity.get("type") or "unknown")
    return "unknown"


# ---------- helpers for security group events ----------
def _items(container):
    if isinstance(container, dict) and isinstance(container.get("items"), list):
        return [i for i in container["items"] if isinstance(i, dict)]
    return []


def _to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _open_to_world(item):
    v4 = [r.get("cidrIp") for r in _items(item.get("ipRanges"))]
    v6 = [r.get("cidrIpv6") for r in _items(item.get("ipv6Ranges"))]
    return "0.0.0.0/0" in v4 or "::/0" in v6


def _port_severity(item):
    if str(item.get("ipProtocol")) == "-1":
        return "CRITICAL"  # every protocol and port
    low, high = _to_int(item.get("fromPort")), _to_int(item.get("toPort"))
    if low is None or high is None:
        return "MEDIUM"
    if low <= 0 and high >= 65535:
        return "CRITICAL"  # every port
    if any(low <= port <= high for port in SENSITIVE_PORTS):
        return "HIGH"  # SSH, RDP, databases
    if low == high and low in WEB_PORTS:
        return "LOW"  # a public web server is normal
    return "MEDIUM"


def _describe(item):
    protocol = str(item.get("ipProtocol"))
    if protocol == "-1":
        return "all traffic"
    low, high = item.get("fromPort"), item.get("toPort")
    if low is None or high is None:
        return protocol
    return f"{protocol} {low}" if low == high else f"{protocol} {low}-{high}"


def classify(detail):
    """Decide what kind of incident this is and how serious."""
    name = detail.get("eventName", "")
    source = detail.get("eventSource", "")
    params = detail.get("requestParameters")
    if not isinstance(params, dict):
        params = {}

    if name == "AuthorizeSecurityGroupIngress":
        group = str(params.get("groupId", "unknown"))
        open_items = [i for i in _items(params.get("ipPermissions")) if _open_to_world(i)]
        if open_items:
            severity = max((_port_severity(i) for i in open_items), key=SEVERITY_ORDER.index)
            what = ", ".join(_describe(i) for i in open_items)
            return {
                "category": "SECURITY_GROUP_OPEN_TO_WORLD",
                "severity": severity,
                "summary": f"Security group {group} opened to the internet ({what})",
                "resource": group,
            }
        return {
            "category": "SECURITY_GROUP_CHANGED",
            "severity": "LOW",
            "summary": f"Security group {group} ingress changed (not open to the internet)",
            "resource": group,
        }

    if name in ("StopLogging", "DeleteTrail"):
        trail = str(params.get("name", "unknown"))
        return {
            "category": "AUDIT_LOGGING_DISABLED",
            "severity": "CRITICAL",
            "summary": f"CloudTrail {name} on {trail}",
            "resource": trail,
        }

    if name in ("AttachUserPolicy", "AttachRolePolicy", "AttachGroupPolicy"):
        arn = str(params.get("policyArn", ""))
        target = str(params.get("userName") or params.get("roleName") or params.get("groupName") or "unknown")
        if arn.endswith("/AdministratorAccess"):
            return {
                "category": "ADMIN_POLICY_ATTACHED",
                "severity": "CRITICAL",
                "summary": f"AdministratorAccess attached to {target}",
                "resource": target,
            }
        return {
            "category": "IAM_POLICY_ATTACHED",
            "severity": "MEDIUM",
            "summary": f"Policy attached to {target}",
            "resource": target,
        }

    return {
        "category": "UNCLASSIFIED",
        "severity": "MEDIUM",
        "summary": f"{name} on {source}",
        "resource": "",
    }