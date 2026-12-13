# CloudGuardian

[![CloudGuardian CI/CD](https://github.com/edwinjosephce-svg/CloudGuardian/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/edwinjosephce-svg/CloudGuardian/actions/workflows/ci.yml)

CloudGuardian is a serverless inventory API that also monitors the AWS account it runs in. Users can browse products. Administrators can change stock, receive alerts about risky infrastructure changes, and track incidents through resolution.

In a live drill, opening SSH to the internet on a test security group produced one **HIGH** incident. Replaying the event returned `duplicate`. A separate test of CloudTrail logging being stopped produced a **CRITICAL** incident. [Read the live test results](evidence/day18-live-test.txt).

[Architecture](#architecture) · [API](#api) · [Local tests](#run-locally) · [Deployment](#deploy-to-aws) · [Recovery](#recovery-and-rebuild)

## Architecture

The [AWS SAM template](template.yaml) defines eight API routes, ten Python Lambda functions and two on-demand DynamoDB tables in a single region. The development stack runs in Mumbai (`ap-south-1`).

```mermaid
flowchart TD
    Client["API client"] --> API["API Gateway"]
    Cognito["Cognito user pool"] -->|Validates tokens| API
    API --> ProductAPI["Product handlers"]
    API --> AdminAPI["Incident handlers"]
    API --> Health["Public health check"]
    ProductAPI --> Products[("Products")]
    AdminAPI --> Incidents[("Incidents")]
    Trail["CloudTrail"] --> S3["S3 audit logs"]
    Trail --> Rules["EventBridge rules"]
    Rules --> Recorder["Classify and record"]
    Recorder --> Incidents
    Incidents -->|DynamoDB Streams| Alerts["Alert handler"]
    Alerts -->|HIGH or CRITICAL| SNS["SNS email"]
    Recorder -.->|Exhausted retries| Queue["SQS dead-letter queue"]
    Alerts -.->|Discarded batches| Queue
```

### From AWS event to incident

1. **Detect.** Two EventBridge rules match public IPv4 or IPv6 ingress grants and CloudTrail `StopLogging` or `DeleteTrail` calls. The [event fixtures](monitoring/test-events/) let you exercise the classification logic without changing live security groups.
2. **Record.** The [recorder](src/handlers/incident_handler.py) derives an incident ID from the event ID, name and source. A conditional DynamoDB write prevents a replay from inserting a second record.
3. **Notify.** The [alert handler](src/handlers/incident_alert.py) processes new incidents. It claims a qualifying record before publishing to SNS, then stores the message ID. If the publish outcome is uncertain, the claim stays in `PUBLISHING` for investigation. A successful publish does not guarantee exactly-once email delivery.
4. **Resolve.** An administrator advances the incident through the allowed states. Each update checks the previous state and records the caller and timestamp. Remediation of the underlying AWS resource remains a human decision.

The stack includes seven saved CloudWatch Logs Insights queries. Start with `6-incident-summary` to group incidents by severity and category. Check the dead-letter queue for processing failures.

## API

Use a Cognito **ID token** in the `Authorization` header for protected routes. API Gateway validates the token. The [authorization helper](src/common/auth.py) checks the `admin` group for privileged operations.

| Method | Route | Access | Operation |
| --- | --- | --- | --- |
| GET | `/health` | Public | Check service health |
| GET | `/products` | Signed in | List products |
| GET | `/products/{productId}` | Signed in | Read one product |
| POST | `/products` | Admin | Create a product |
| PATCH | `/products/{productId}` | Admin | Update selected fields |
| DELETE | `/products/{productId}` | Admin | Delete a product |
| GET | `/incidents` | Admin | List security incidents |
| PATCH | `/incidents/{incidentId}` | Admin | Advance an incident |

For example, an administrator can send this body to `POST /products`. A successful request returns `201` with a generated product ID.

```json
{
  "name": "USB-C hub",
  "category": "Accessories",
  "price": 1499,
  "quantity": 12
}
```

For `PATCH /incidents/{incidentId}`, send one field such as `{"status":"RECORDED"}`. The [handler](src/handlers/update_incident.py) enforces the following sequence.

```text
DETECTED → RECORDED → INVESTIGATED → RESOLVED
```

A missing token returns `401`. A signed-in user without admin access receives `403`. Skipping or repeating a state returns `409`.

## Run locally

From the repository root, use Python 3.12 and PowerShell. The unit tests use Moto to simulate AWS services.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests/unit -q
.\.venv\Scripts\cfn-lint.exe -r ap-south-1 -t template.yaml
```

| Suite | Cases | What it exercises |
| --- | ---: | --- |
| [Unit](tests/unit/) | 109 | Validation, authorization, CRUD, event classification, deduplication and logging |
| [Integration](tests/integration/) | 9 | Direct invocations of deployed product functions |
| [End to end](tests/e2e/) | 27 | Cognito login, HTTP authorization, input handling and product operations |

The two live suites create temporary products. Use a disposable development stack and set `CG_STACK` and `CG_REGION` in your terminal. Enable integration tests with `RUN_INTEGRATION=1`. For the end-to-end suite, provision the two accounts named in the [test module](tests/e2e/test_api_e2e.py), assign their groups and supply `CG_ADMIN_PASSWORD`, `CG_USER_PASSWORD` and `RUN_E2E=1` through the environment. Run the corresponding test directory with pytest.

## Deploy to AWS

Install the AWS CLI and SAM CLI, then authenticate to the target AWS account. Review [the stack](template.yaml) and [deployment defaults](samconfig.toml) before deploying. CloudTrail, log storage, backups and restores can incur charges.

```powershell
aws sts get-caller-identity
sam build
sam deploy --guided --region ap-south-1
```

Choose a stack name, review the change set and acknowledge IAM role creation. Supply `AlertEmail` and confirm the SNS subscription to receive notifications. Leaving it blank creates the topic without an email subscriber. The stack creates the Cognito groups. Provision test users separately.

Check the deployed service using its CloudFormation output.

```powershell
$stack = Read-Host "Deployed stack name"
$healthUrl = aws cloudformation describe-stacks --stack-name $stack --region ap-south-1 --query "Stacks[0].Outputs[?OutputKey=='HealthUrl'].OutputValue | [0]" --output text
Invoke-RestMethod -Uri $healthUrl
```

A healthy deployment returns `{"status":"ok","service":"cloudguardian"}`.

### Continuous delivery

The [GitHub Actions workflow](.github/workflows/ci.yml) runs unit tests and template linting on pull requests. A successful push to `main` also builds the SAM application, uploads artifacts to S3, updates `cloudguardian-dev` through CloudFormation and checks `/health`.

GitHub obtains temporary credentials through OIDC. To reuse the workflow in another account, configure the GitHub identity provider, a deployment role restricted to your repository and branch, your own artifact bucket, and two GitHub Actions repository variables. Set `AWS_ROLE_ARN` to the deployment role ARN and `SAM_ARTIFACT_BUCKET` to the bucket name. The role and bucket are provisioned separately from the application stack.

## Recovery and rebuild

| Exercise | Observed result |
| --- | --- |
| Product recovery | Restored the Products table to a separate DynamoDB table using point-in-time recovery. The selected recovery point was **6 minutes 6 seconds** before the simulated deletion. The temporary table was removed. |
| Infrastructure rebuild | Created **57 resources** in an isolated stack. Health returned `200` and anonymous product and incident requests returned `401`. The drill used a disabled second trail and omitted the email subscription. All temporary stack resources were deleted. |

The recovery-point gap measures how far back the restore went. Time to verified recovery and a field-by-field comparison of the recovered product were not recorded.

## Scope and evidence

- **Detection coverage.** The ingress rule expects nested `ipPermissions`. The [live drill](evidence/day18-live-test.txt) identified a legacy request format it misses. The IAM policy pattern is a test fixture outside the two deployed rules.
- **Scale.** List handlers scan the tables and collect all pages in memory. Larger inventories need bounded API pagination.
- **Infrastructure ownership.** CloudFormation manages the two incident API log groups. The other eight functions had seven-day retention configured separately. A fresh deployment needs those retention settings applied again.
- **Verification.** Review the [authorization matrix](evidence/day10-auth-matrix.txt), [event-pattern tests](evidence/day16-pattern-tests.txt) and [monitoring checks](evidence/day18-checks.txt). These are dated snapshots. The [cost ledger](cost-analysis.md) tracks test resources and cleanup. The [original design](docs/original-design/) preserves early planning decisions.
