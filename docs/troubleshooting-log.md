
## Tampered token returned 403, not 401
- Cause: my test pinned one status code, but API Gateway chose another for an invalid signature.
- Fix: assert the token is rejected (401 or 403) and that no data is returned.
- Lesson: test the security property, not an implementation detail.
