# Detections

| Risky event | Source | Region where the event appears | Severity | Priority |
|---|---|---|---|---|
| Security group opened to 0.0.0.0/0 or ::/0 | ec2: AuthorizeSecurityGroupIngress | ap-south-1 (confirmed day 15) | HIGH | Must |
| Logging turned off | cloudtrail: StopLogging, DeleteTrail | the trail's Region | CRITICAL | Must |
| Admin policy attached to a user or role | iam: AttachUserPolicy, AttachRolePolicy | us-east-1 (edit to match what you saw) | CRITICAL | Optional, needs a second Region |

Should NOT trigger: sg-create-benign.json (a new group with no rules).
Rules only match write events. Read-only calls like Describe* are not delivered by default.

## Patterns (day 16)
- monitoring/patterns/sg-open-world.json: matches AuthorizeSecurityGroupIngress open to 0.0.0.0/0 or ::/0 (any port; severity is decided by the handler)
- monitoring/patterns/logging-disabled.json: matches StopLogging and DeleteTrail
- monitoring/patterns/iam-admin-policy.json: matches AdministratorAccess attached to a user, role or group (needs a us-east-1 rule, optional)
- Tested with scripts/test-patterns.ps1 (12 cases). `StopLogging` uses a redacted real event captured on Day 18. `DeleteTrail` and admin-policy positives use synthetic fixtures.
- Known gaps: ModifySecurityGroupRules not covered; trail edits other than StopLogging/DeleteTrail not covered.

## Severity rules (day 17, in src/common/incidents.py)
| Situation | Severity |
|---|---|
| Open to the world on all traffic or all ports | CRITICAL |
| Open to the world on SSH, RDP or a database port | HIGH |
| Open to the world on any other port | MEDIUM |
| Open to the world on 80 or 443 only | LOW |
| Security group changed but not open to the world | LOW |
| CloudTrail StopLogging or DeleteTrail | CRITICAL |
| AdministratorAccess attached | CRITICAL |
| Another policy attached, or an unrecognised event | MEDIUM |

Incident ID is a hash of the CloudTrail eventID, eventName and eventSource, so a repeat delivery is ignored.

## Deployment (Day 18)

The CloudTrail trail records write management events in `ap-south-1`. EventBridge uses the logging trail to deliver matching events to the incident handler. The handler writes one DynamoDB incident per event ID. If the handler raises an error during an asynchronous invocation, Lambda retries up to twice, then sends the invocation record to the SQS dead-letter queue.

The deployed handler recorded the SSH fixture as HIGH, treated a repeat invocation as a duplicate, and returned `InvalidEvent` for malformed input. The live SSH ingress test produced exactly one incident with severity `HIGH`, category `SECURITY_GROUP_OPEN_TO_WORLD`, and status `DETECTED`.

The live `StopLogging` test produced exactly one incident with severity `CRITICAL`, category `AUDIT_LOGGING_DISABLED`, and status `DETECTED`. Logging was restored immediately and verified on.

The asynchronous malformed fixture reached the queue with `RetriesExhausted` and `InvalidEvent` after three attempts. All 18 deployed configuration checks passed. [Day 18 check results](../evidence/day18-checks.txt)

The ingress rule requires the nested `requestParameters.ipPermissions` layout. CloudTrail captured a legacy ingress request that used top-level port and CIDR fields, and that event produced no match. IAM admin-policy detection and email alerts are planned.
