# CloudGuardian cost ledger

The project budget is ₹1,000. On 13 December 2026, AWS Budgets reported US$0.00 in month-to-date spending against a US$1 monthly budget. The configured alert threshold was US$0.01. These are account-level figures and billing data can arrive after a drill finishes.

| Milestone | Resources and observations |
| --- | --- |
| Day 1 · 28 Oct | Set up AWS Budgets. |
| Day 3 · 5 Nov | Installed local development tools at no charge. |
| Days 4–11 | Deployed the API, Lambda functions and data tables. Ran end-to-end tests against the live API. |
| Day 15 · 25 Nov | Checked CloudTrail management events. Deleted the temporary security group and IAM user. |
| Days 16–17 | Tested EventBridge patterns and the incident handler. The original ledger recorded three DynamoDB writes. |
| Day 18 · 28 Nov | Enabled a regional trail, seven-day S3 log expiration, two EventBridge rules, Lambda and SQS. The November account estimate rounded to US$0.00 before and after deployment. |
| Days 19–21 | Added structured logs, seven saved queries, DynamoDB Streams and SNS email alerts. |
| 12 Dec | Restored Products to a separate table using point-in-time recovery. Deleted the restore table after the drill. Continuous backups remain enabled on Products. |
| 13 Dec | Rebuilt the stack with the second trail disabled. Removed all 57 stack resources, remaining temporary log groups and rebuild artifacts. |

## Ongoing costs

The development stack uses on-demand DynamoDB tables. Monitor backup storage, API and Lambda requests, log ingestion, Insights queries, S3 storage and notifications. The development Lambda log groups had seven-day retention at the last audit.

[Original budget plan](docs/original-design/cost-plan.md) · [Deployment template](template.yaml)
