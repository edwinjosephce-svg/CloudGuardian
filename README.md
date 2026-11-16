# CloudGuardian

Secure serverless inventory API with automated incident detection, operational monitoring, and a tested disaster-recovery procedure on AWS.

> **Status:** Day 1 of 30. This README is a placeholder and will be rewritten on Day 29 once everything is built and tested.

## Honesty labels

Every feature in this repository is marked as one of:

- **Deployed**: running on AWS and tested, with evidence in `evidence/`
- **Simulated locally**: logic tested locally only
- **Planned**: not built yet

| Component | Status |
| --- | --- |
| Products API (API Gateway, Lambda, DynamoDB) | Planned |
| Cognito authentication and authorization | Planned |
| Least-privilege IAM roles | Planned |
| Incident detection (CloudTrail, EventBridge, Lambda, SNS) | Planned |
| Monitoring (CloudWatch) | Planned |
| Disaster recovery (DynamoDB PITR restore) | Planned |
| Infrastructure as code (SAM / CloudFormation) | Planned |
| CI/CD (GitHub Actions with OIDC) | Planned |

## Repository layout

See `docs/requirements.md` for scope and `docs/` for design documents as they are written.

## Security

No credentials are stored in this repository. Do not commit access keys, `.env` files, or unredacted logs.
