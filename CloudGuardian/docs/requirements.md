# Requirements

## 1. Business problem

NovaRetail runs an online inventory application. It cannot afford an enterprise security platform and needs a small, cost-conscious cloud platform that:

1. exposes a secure API for inventory operations,
2. stores application data,
3. restricts sensitive operations to authorized users,
4. records important cloud activity,
5. detects selected security-related events and notifies administrators,
6. lets engineers investigate application failures,
7. recovers data after accidental deletion,
8. recreates its infrastructure consistently,
9. keeps cloud spending under control.

## 2. Functional requirements

| ID | Requirement |
| --- | --- |
| F1 | Create a product (name, quantity, unit price). Backend validates every field and generates the product ID. |
| F2 | List products. An empty table returns an empty list. |
| F3 | Get one product. A missing product returns 404. |
| F4 | Update a product. Only the intended record changes and invalid values are rejected. |
| F5 | Delete a product. Admin only. |
| F6 | List incidents. Admin only. |
| F7 | Health endpoint returns minimal status only. |

## 3. API standards

- Status codes: 200, 201, 400, 401, 403, 404, 500.
- No stack traces, secrets, or infrastructure details in responses.
- Backend validates required fields, types, maximum lengths, quantity and price ranges, product ID format, and rejects unexpected fields. The frontend is never trusted.

## 4. Security requirements

| ID | Requirement |
| --- | --- |
| S1 | Requests to protected routes require a valid Cognito token. |
| S2 | Users in the `admin` group can delete products and read incidents. Users in the `user` group cannot. |
| S3 | One IAM role per Lambda function with only the actions and resources it needs. |
| S4 | No AWS access keys in the repository. CI/CD uses OIDC. |
| S5 | Incident records store selected fields only, not full raw event payloads. |
| S6 | Automated remediation is out of scope for version 1. Detection, recording and notification only. |

## 5. Incident detection requirements

- Detect a small set of explicit events (for example IAM policy attachment changes and security group ingress changes).
- A non-matching event must not create an incident.
- Duplicate events must not create duplicate incidents or alerts.
- Handler failures must be visible in logs and a dead-letter queue.
- Lifecycle: DETECTED, RECORDED, INVESTIGATED, RESOLVED.

## 6. Recovery requirements

- Restore data to a new table after a simulated deletion, verify the records, and record the measured RPO and RTO.
- Check pricing before enabling any backup feature.

## 7. Infrastructure requirements

- All deployed resources are defined in SAM / CloudFormation templates.
- The stack can be deleted and recreated, and the integration tests pass afterward.

## 8. Cost constraints

- Hard limit: INR 1,000. Target: as close to INR 0 as practical.
- Budget alerts before any deployment.
- No NAT Gateway, load balancer, EC2, or RDS.
- Log retention 7 days.
- Cost ledger updated whenever a new service is enabled.

## 9. Out of scope

Docker deployments (ECS/ECR), automated remediation, multi-Region deployment, enterprise-grade security claims.

## 10. Acceptance

The project is complete when every item in the definition of done in the 30-day plan has recorded evidence.
