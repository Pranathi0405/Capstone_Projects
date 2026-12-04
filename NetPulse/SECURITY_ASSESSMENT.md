# NetPulse security assessment

The Hands-on 3 baseline stored devices and alerts and exposed those routes without authentication. Hands-on 9 adds authentication and authorization to the same application.

Argon2 produces a salted password hash for storage. During login, NetPulse verifies the submitted password against that hash. After authentication, HS256 signs a short-lived JWT with the server’s signing key. On protected requests, FastAPI verifies the token signature and expiry, then retrieves the account’s current role from SQLite. React keeps the token in memory, so refreshing the page requires signing in again.

| Area | Assessment and implemented control |
| --- | --- |
| Authentication | Baseline gap addressed. Argon2 hashes passwords and verifies submitted credentials. Missing users incur a dummy hash verification. Invalid credentials and tokens return a generic 401 with a Bearer challenge. A signed HS256 JWT carries only a subject and timestamps and expires after 30 minutes. |
| Authorization | Baseline gap addressed. FastAPI checks the active account and current role on every protected request. Both roles can read. Only Admin can register devices or change status. The simulated probe is a protected read. |
| Validation | Device registration validates the ID, name, IPv4 address, type and status. Pagination has bounded inputs. Validation responses drop raw input and exception context, including submitted credentials. |
| SQL queries | Database access uses SQLAlchemy statements with bound values. Search escapes LIKE wildcards and accepts combined filters. SQLite foreign keys are enabled for the application engine. |
| Browser rendering | React renders names, alerts, and errors as text. Admin controls are role-gated. The token and profile live in memory and are cleared on logout, refresh, or a protected request returning 401. A 403 keeps the session and shows a permissions error. |
| Error handling and headers | Domain errors retain 404 and 409. Unexpected failures return a generic 500 with trace and security headers. Responses set `nosniff`, `DENY`, and `strict-origin-when-cross-origin`. Successful login responses set `Cache-Control: no-store`. |
| Secrets | The signing key comes from local configuration or is generated for each process. Demo passwords are set locally and stored as hashes. `.env`, SQLite files, and backups are ignored by Git. The demo seed skips existing accounts. |
| Logging | Request IDs are validated before use. Application logs record the resulting ID, route, outcomes, durations, and safe device IDs. A processor masks sensitive top-level fields. Unexpected application failures log sanitized stack frame locations. |
| CORS | The API allows explicit frontend origins and the methods and headers the dashboard uses. Local origins are `http://localhost:5173` and `http://127.0.0.1:5173`. |

Automated tests exercise login for both roles, generic failure responses, missing and expired tokens, modified signatures, required JWT claims, authorization after role changes, inactive and deleted accounts, input redaction, security headers, CORS, and repeatable seeds. Database and authorization tests run in isolated SQLite files. The [submission evidence](evidence/README.md) records the security checks and dashboard walkthrough.

The isolated browser run verified Admin registration and status editing, Viewer read-only controls, logout, refresh back to sign-in, and the 390 × 844 mobile layout. Live API checks returned 401 for missing or invalid credentials and 403 for Viewer writes. See the [browser verification](evidence/browser/browser-verification.txt) and [API responses](evidence/api/09-role-responses.json).

The lab runs over local HTTP. An external deployment requires HTTPS and managed signing keys. MFA, refresh tokens, individual token revocation, password reset, and production login rate limiting remain outside the lab.
