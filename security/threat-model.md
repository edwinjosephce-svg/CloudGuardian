# CloudGuardian threat model

Status key: **Done** means built and proven. **Partial** means built with a stated gap. **Planned** means not built yet.

## Threats and defences

| # | What could go wrong | What stops it | Status | How I know |
|---|---|---|---|---|
| 1 | Anyone on the internet reads or changes products | Cognito authorizer on every route except /health | Done | test_no_token_is_rejected, test_garbage_token_is_rejected, scripts/verify-controls.ps1 |
| 2 | Forged or edited login token | API Gateway checks the token signature | Done | test_tampered_token_is_rejected |
| 3 | A normal user creates, edits or deletes products | Admin group check inside the handler | Done | test_user_cannot_write_and_nothing_changes, test_non_admins_cannot_write, test_group_parsing |
| 4 | A user claims to be admin in the request body | Admin status is read only from the verified token claims | Done | test_privilege_claim_in_body_is_ignored |
| 5 | Bad or hostile input (injection text, huge bodies, unknown fields) | Strict validation, unknown fields rejected, 10 KB body limit, DynamoDB parameters (no query strings built from input) | Done | test_hostile_strings_are_stored_as_plain_text, test_oversized_body_is_rejected, test_oversized_body_rejected_before_parsing, test_unknown_field_returns_400, test_invalid_input_returns_400 |
| 6 | A hacked function does more than its job | One role per function, one DynamoDB action on one table | Done | scripts/iam-check.ps1 (policy simulator) |
| 7 | Someone skips the login check by calling a Lambda directly | Only API Gateway is allowed to invoke the API functions; end users get no lambda:InvokeFunction | Done | scripts/verify-controls.ps1 (resource policies) |
| 8 | Error messages leak internal details | Handlers return a generic 500 and log the real cause | Done | test_server_error_hides_details |
| 9 | Secrets leak into Git | gitleaks pre-commit hook, .gitignore, passwords only in environment variables | Partial | The CLI access key still exists until GitHub OIDC replaces it (days 22-23) |
| 10 | Account takeover of the admin user | MFA on root and the admin IAM user, no root access keys | Done | scripts/verify-controls.ps1 |
| 11 | Request flood causes cost or outage | API throttle of 10 per second (burst 20), billing budget alerts | Partial | Configured and checked, not load-tested |
| 12 | Stolen user password or token | 12+ character password policy, tokens expire in 1 hour | Partial | test_admin_token_contents. Weak points: no MFA for app users, password login flow is for testing only |
| 13 | Nobody knows who changed what | Logging of who made each admin change | Planned | Day 19 (structured logging with the caller ID) |
| 14 | A risky AWS change goes unnoticed (open firewall, new admin) | CloudTrail, EventBridge rules, incident handler, email alert | Partial | `scripts/check-day18.ps1` (18 checks passed) and the Day 18 live tests (one HIGH security group incident and one CRITICAL `StopLogging` incident). Email alerts are planned for Day 20, and IAM admin-policy detection is still planned. |
| 15 | Products deleted by mistake or table corrupted | DynamoDB point-in-time recovery and a tested restore | Planned | Days 25-26 |
| 16 | Logs fill up and cost money | 7-day log retention | Planned | Day 20 |

## Known limits
- Log permissions come from the AWS managed logging policy, which covers all log groups. To be scoped per function on Day 20.
- The admin IAM user is powerful (edit this line to match what you found on day 12). Protected by MFA until OIDC replaces the stored key.
- Direct Lambda invocation by an IAM user with permission skips the login check. Test code uses this on purpose and supplies its own claims.
- No AWS WAF, to stay inside the budget.
- Hostile text is stored as plain text. A future web front end must escape it when displaying it.

## Re-run the checks
- `pytest -q` (unit tests, no AWS)
- `scripts/iam-check.ps1` (roles)
- `scripts/verify-controls.ps1` (live settings)
- `pytest tests/e2e -v` with RUN_E2E=1 (live API, needs the test passwords)
