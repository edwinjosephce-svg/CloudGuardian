"""Check that explicit grants in a CloudFormation template stay scoped."""

import sys

from cfnlint.decode import cfn_yaml


def statements(value):
    if isinstance(value, dict):
        if value.get("Effect") == "Allow":
            yield value
        for child in value.values():
            yield from statements(child)
    elif isinstance(value, list):
        for child in value:
            yield from statements(child)


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)


def findings(template):
    for name, resource in template.get("Resources", {}).items():
        properties = resource.get("Properties", {})
        for statement in statements(properties):
            actions = strings(statement.get("Action"))
            if "NotAction" in statement or any("*" in action or "?" in action for action in actions):
                yield f"{name} grants actions by wildcard or NotAction"

            resources = statement.get("Resource")
            cloudtrail_log_prefix = (
                resource["Type"] == "AWS::S3::BucketPolicy"
                and statement.get("Principal") == {"Service": "cloudtrail.amazonaws.com"}
                and statement.get("Action") == "s3:PutObject"
                and resources == {"Fn::Sub": "${TrailBucket.Arn}/AWSLogs/${AWS::AccountId}/*"}
            )
            if "NotResource" in statement or (
                not cloudtrail_log_prefix and any("*" in arn or "?" in arn for arn in strings(resources))
            ):
                yield f"{name} grants resources by wildcard or NotResource"

        policy_names = strings([properties.get("Policies"), properties.get("ManagedPolicyArns")])
        for policy in policy_names:
            if policy.rsplit("/", 1)[-1] in {"AdministratorAccess", "PowerUserAccess"}:
                yield f"{name} attaches {policy}"


if __name__ == "__main__":
    violations = list(findings(cfn_yaml.load(sys.argv[1])))
    print("\n".join(violations) if violations else "No broad policy grants found")
    sys.exit(bool(violations))
