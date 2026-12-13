# Cost analysis

Hard limit: INR 1,000. Target: as close to zero as practical.

Estimates are not the bill. Billing data can lag by a day or more. Verify prices on the AWS pricing pages before enabling anything.

## Budget alerts (set up on Day 1)

| Threshold | Set up | Notes |
| --- | --- | --- |
| About INR 200 | [ ] | |
| About INR 500 | [ ] | |
| About INR 800 | [ ] | |
| Cost anomaly alert (if available) | [ ] | |

## Cost ledger

| Date | Service | Purpose | Resource | Estimated cost | Actual cost | Cleanup status |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-10-28 | Billing | Budget alerts | AWS Budgets | 0 | | n/a |

## Resources never to create

NAT Gateway, load balancers, EC2 instances, RDS databases, AWS Config recorders left running, X-Ray left on, CloudTrail data events.

## Regular checks

- [ ] Billing console checked every 3 days
- [ ] Resource list for the Region reviewed at the end of each week
- [ ] Everything tagged `project=cloudguardian`
