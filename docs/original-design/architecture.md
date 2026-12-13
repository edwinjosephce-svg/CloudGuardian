# CloudGuardian — Architecture (Day 2 draft)

> Draft: read every section, change anything that does not match your own thinking, and be able to explain it out loud.

## 1. Overview

CloudGuardian is a small serverless platform for a fictional retailer, NovaRetail. It does two things:

1. **Product inventory API.** Authenticated users can read products. Admins can create, update and delete them.
2. **Security incident detection.** When a risky change happens in the AWS account (for example, a security group opened to the internet), the system detects it, records one incident, and emails an alert.

Users: **admins** (full control) and **normal users** (read-only).
Out of scope: frontend UI, multi-Region, containers, NAT Gateway.

## 2. Application flow (product API)

```mermaid
flowchart LR
  C[Client] --> A[API Gateway<br/>Cognito JWT authorizer]
  A -->|valid token| L[Lambda handlers<br/>create / get / list / update / delete]
  A -->|no or bad token| R1[401 Unauthorized]
  L -->|wrong group| R2[403 Forbidden]
  L -->|bad input| R3[400 Bad Request]
  L --> D[(DynamoDB<br/>Products table)]
  L --> CW[CloudWatch Logs]
  H[GET /health<br/>public] --> LH[Health Lambda]
```

Every route except `/health` requires a valid Cognito token. Each Lambda has its own IAM role with only the DynamoDB actions it needs.

## 3. Incident flow (security watchdog)

```mermaid
flowchart LR
  X[Change in AWS account] --> T[CloudTrail]
  T --> E[EventBridge rule<br/>matches risky events only]
  E -->|match| I[Incident Lambda<br/>validate, severity, dedupe]
  E -.->|no match| N[Ignored]
  I --> D[(DynamoDB<br/>Incidents table)]
  I --> S[SNS email alert]
  I -.->|on failure| Q[SQS dead-letter queue]
  I --> CW[CloudWatch Logs]
```

Duplicate events are blocked with a conditional write on the event hash, so one event produces one incident and one email.

## 4. Trust boundaries

| Boundary | Risk | Protection |
|---|---|---|
| Internet → API Gateway | Anyone can send anything | Cognito JWT authorizer, request validation, throttling |
| API Gateway → Lambda | Valid token but wrong role | Check the Cognito group inside the handler |
| Lambda → DynamoDB | Over-broad access | Per-function IAM role, exact actions on exact table |
| EventBridge → Incident Lambda | Malformed or repeated events | Validate fields, deduplicate, DLQ for failures |
| Developer → AWS | Leaked credentials | MFA, no root use, gitleaks, GitHub OIDC (no stored keys) |

## 5. Data model

### Products table
- **Partition key:** `productId` (string, UUID)
- **Attributes:** `name`, `category`, `price`, `quantity`, `createdAt`, `updatedAt`
- **Access patterns:**
  - Get one product by ID → GetItem
  - List all products → Scan (fine at this scale; chosen deliberately)
  - Create → PutItem with a condition that the ID does not exist
  - Update → UpdateItem with a condition that the item exists
  - Delete → DeleteItem (admin only)
- **Billing:** on-demand. **PITR:** enabled before the recovery test.

### Incidents table
- **Partition key:** `incidentId` (string, a hash of eventId + eventName + source)
- **Attributes:** `severity`, `status`, `eventName`, `actor`, `eventTime`, `createdAt`
- **Status lifecycle:** DETECTED → RECORDED → INVESTIGATED → RESOLVED
- **Access patterns:**
  - Record an incident → PutItem with `attribute_not_exists(incidentId)` (this is the dedupe)
  - Get one incident by ID → GetItem
  - List recent incidents (admin) → Scan
- Only needed fields are stored, not the full raw event.

## 6. Assumptions and decisions

- One AWS Region: `ap-south-1` (Mumbai), used for everything.
- All infrastructure is defined in SAM/CloudFormation, with no manual console creation.
- DynamoDB is on-demand and CloudWatch log retention is 7 days, to stay inside the ₹1,000 budget.
- No Docker, NAT Gateway or multi-Region.
- Moto is used for logic tests only. Cognito, IAM and EventBridge behaviour is verified on real AWS.
