# Detections

| Risky event | Source | Region where the event appears | Severity | Priority |
|---|---|---|---|---|
| Security group opened to 0.0.0.0/0 or ::/0 | ec2: AuthorizeSecurityGroupIngress | ap-south-1 (confirmed day 15) | HIGH | Must |
| Logging turned off | cloudtrail: StopLogging, DeleteTrail | the trail's Region | CRITICAL | Must |
| Admin policy attached to a user or role | iam: AttachUserPolicy, AttachRolePolicy | us-east-1 (edit to match what you saw) | CRITICAL | Optional, needs a second Region |

Should NOT trigger: sg-create-benign.json (a new group with no rules).
Rules only match write events. Read-only calls like Describe* are not delivered by default.
