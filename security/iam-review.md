# IAM review (Day 12)

## Function roles
| Function | Allowed action | Resource |
|---|---|---|
| create-product | dynamodb:PutItem | Products table only |
| get-product | dynamodb:GetItem | Products table only |
| list-products | dynamodb:Scan | Products table only |
| update-product | dynamodb:UpdateItem | Products table only |
| delete-product | dynamodb:DeleteItem | Products table only |
| health | none | none |

Each function has its own role. The code's DynamoDB calls match the allowed actions one to one.
Verified with the IAM policy simulator: no function can touch the Incidents table, create users, list buckets, or call other services.

## Known limits (accepted for now)
- Log permissions come from AWSLambdaBasicExecutionRole, which allows logging to any log group. To tighten on Day 20 by defining each log group in the template and scoping the role to it.
- The Incidents table has no writer yet. The incident handler role is added in Week 3.
- The admin IAM user has broad permissions (edit this line to match what you saw). Protected by MFA, no root use, no keys in Git. The deploy key is replaced by GitHub OIDC on Day 22-23.
- Anyone with lambda:InvokeFunction can skip the Cognito check, so end users never receive that permission.

## Checks that can be re-run
- scripts/iam-check.ps1 (policy simulator, six functions)
- Select-String on template.yaml for wildcards (returns nothing)
