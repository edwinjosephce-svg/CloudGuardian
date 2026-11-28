
## Tampered token returned 403, not 401
- Cause: my test pinned one status code, but API Gateway chose another for an invalid signature.
- Fix: assert the token is rejected (401 or 403) and that no data is returned.
- Lesson: test the security property, not an implementation detail.

## Logs were text, not searchable (day 19)
- Cause: free-text log lines could not be filtered or counted in Logs Insights.
- Fix: one JSON line per event with a fixed "event" name, written through common/logs.py, plus seven saved queries in the template.
- Lesson: decide the log format before you need it. Never log tokens, emails or request bodies; log the Cognito user ID instead.
