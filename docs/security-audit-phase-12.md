# Phase 12 security audit

## Executive summary

This audit covers approved baseline `65fb9957a03069f1d7ba5a21c81d45a8d151674c` and the Phase 12 local changes. The approved remediation addresses both High findings and three of the four additional Medium findings. Shared cross-worker rate limiting remains open. Verification was limited to source review and defensive regression checks with synthetic data. The frontend retains the production document CSP and referrer policy.

The reference frameworks are the [OWASP Top 10:2025](https://top10.owasp.org/2025/) and the [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/). This is targeted defensive verification and does not certify a production environment. Public hosting headers, infrastructure and container image vulnerabilities remain outside the verified runtime.

## Scope and method

The audit traced browser requests through the route guards, FastAPI dependencies, services, repositories, models, migrations, storage, audit records and Compose configuration. The review considered authorization for each API route family, request validation, SQL construction, logs, cryptographic boundaries, browser rendering and third-party service configuration. Security tests use generated identities and harmless attachments. Existing analysis tests use their explicitly mocked classification fixture. No real inference service was contacted.

The integration suite uses a fresh disposable PostgreSQL database verified on the separate loopback test cluster before fixtures run. Evidence and reports are isolated per pytest test in temporary directories. Browser verification uses a second disposable database and separate temporary evidence and report directories. Original development records and private evidence were outside the audit.

## Security architecture and trust boundaries

| Boundary | Existing control | Residual consideration |
|---|---|---|
| Browser → API | JWT access token in browser memory, Secure HttpOnly SameSite=Strict refresh cookie, exact browser origin and session-mode header, same-origin API requests and bounded request bodies | HTTPS termination, hosting headers and proxy policy must be configured outside the frontend build |
| Principal → case and evidence | Active account/session checks, database role lookup, ownership or active assignment, deliberate cross-object 404 behavior | Requests already authorized and in flight are outside the immediate revocation guarantee |
| API → database | SQLAlchemy bind parameters and parameter hiding, typed Pydantic fields, role-specific updates, row locks for session lifecycle and advisory locks for ledger append and evidence duplicate detection | No independent audit trust domain |
| API → storage | Server-generated encrypted filenames, path containment, bounded file reads, download as attachments, recorded SHA-256 | Temporary multipart spooling can precede encryption. Protect host temp directories and storage backups |
| API → AI service | Configured service destination, HTTP timeouts, validated typed response, no real inference enabled in the preview | Evidence-derived text or image bytes are sensitive. A live provider becomes a separate trust boundary |
| API → operational logs | Correlation IDs, route templates, sanitized failure types and no raw server access log | Infrastructure logging and authoritative audit records require separate access and retention controls |

Threat actors include unauthenticated callers, authenticated users outside their case scope, holders of compromised credentials, administrators with legitimate access, and operators with access to storage or logs.

## Findings and remediation status

| ID | Severity | Before remediation | After remediation or remaining action |
|---|---|---|---|
| SEC-01 | High | The original multipart route enforced a per-file limit after parsing and spooling. The existing deployment did not impose an early aggregate limit. [FastAPI upload handling](https://fastapi.tiangolo.com/tutorial/request-files/) | **Fixed at application ingress.** [ASGI body middleware](../backend/app/middleware/request_body_limit.py) applies a 1 MiB ordinary body budget and an upload budget of the configured file size plus 1 MiB overhead. The default remains 25 MiB per file and 26 MiB for its multipart envelope. It validates declared lengths, counts all streamed bytes, and forwards only a complete bounded body. A 120-second body-read timeout and four upload slots per process bound that buffer. Production gateway enforcement is still advised. |
| SEC-02 | High | Raw exception traceback logging and SQL parameters could expose private data in error cases. No real production leak was asserted or searched for. [SQLAlchemy parameter hiding](https://docs.sqlalchemy.org/en/20/core/engines.html#hiding-parameters) | **Fixed in application logging.** The [database engine](../backend/app/core/database.py) hides parameters and [error middleware](../backend/app/middleware/error_handler.py) logs the request ID and exception class. [Request logs](../backend/app/middleware/request_logging.py) use route templates without client identifiers or raw URLs. [Uvicorn raw access logging](../backend/app/core/logging.py) is disabled when the app starts. |
| SEC-03 | Medium | Role-only changes retained pre-existing sessions. The application checks the current database role, so those sessions could inherit a later promotion. | **Fixed.** [Admin update](../backend/app/services/admin_service.py) revokes sessions in the same transaction as a role change. [Sign-in](../backend/app/services/auth_service.py) and role changes serialize on the target user row. Access or refresh credentials from before the role change cannot grant the new role. Active users sign in again. |
| SEC-04 | Medium | Complainants could retrieve staff actor IDs, IP addresses and internal descriptions directly from case custody responses. | **Fixed.** The [custody route](../backend/app/api/v1/routes/evidence.py) projects complainant entries to event identifiers, action and time, with a null description. Scoped staff retain the original fields. Existing custody rows remain intact. |
| SEC-05 | Medium | The application checked for a digest match before writing the evidence record. Concurrent uploads could both pass the check. | **Fixed for application writers.** The [evidence repository](../backend/app/repositories/evidence_repository.py) serializes identical case/hash submissions with a transaction-scoped PostgreSQL advisory lock. The second transaction checks for the original record after acquiring the lock. Different cases can accept identical bytes. The change requires no migration and does not reconcile historical data or constrain direct SQL writers. [PostgreSQL advisory locks](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS) |
| SEC-06 | Medium | The [rate limiter](../backend/app/middleware/rate_limiter.py) uses an in-memory per-process counter. Login also has a persisted per-account lockout. | **Open by scope decision.** The current per-worker limiter stays active. Advisory locks can serialize work but provide no persistent shared counter state. Existing tables describe forensic or authentication events and are unsuitable as general request counters. Enforcing one aggregate limit across multiple workers requires separately approved shared storage or trusted production ingress. |
| SEC-07 | Medium | The frontend HTML had no document CSP. Backend [security headers](../backend/app/middleware/security_headers.py) apply API CSP to API responses and therefore do not protect the SPA document. | Frontend fixed through [Vite build configuration](../frontend/vite.config.ts) and [HTML](../frontend/index.html). Production also needs HTTP frame protection, since a delivered meta policy does not enforce `frame-ancestors`. [MDN frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors) |
| SEC-08 | Low | [Registration](../backend/app/services/user_service.py) returns a distinct duplicate-email response. The login service uses a dummy bcrypt hash and a generic invalid-credential response, but registration still discloses whether an email is registered. | Proposed backend change subject to approval. Consider uniform registration responses and account-enumeration monitoring with product review of registration feedback. |
| SEC-09 | Informational | [Sample settings](../backend/.env.example) contain development examples and must not be reused as production credentials. [Settings](../backend/app/core/config.py) enable debug by default, while Compose disables it unless explicitly enabled. Compose publishes the backend port and does not supply the public HTTPS edge. Deployment-specific values were not inspected. | Require deployment validation of unique secrets, explicit production mode, TLS, restricted ingress, private database networking and appropriate production origin lists. |
| SEC-10 | Informational | [Custody and audit records](../backend/app/models/) and the [local hash chain](../backend/app/blockchain/local_ledger_adapter.py) share PostgreSQL administration and backup trust. The app has no independent evidence timestamp anchor. | External trust, immutable backups and retention remain organizational or separately approved engineering controls. |

No Critical finding was confirmed in this scope. The CSP allows inline styles for supported components and restricts inline script, cross-origin API connections, embedded objects, external forms and document base overrides. The Vite development server remains compatible with local HMR.

## Changed components

- The application [entry point](../backend/app/main.py) installs the request boundary and logging startup hook. API response security headers and the existing per-worker rate rules remain active.
- The [user repository](../backend/app/repositories/user_repository.py) provides the row lock for role changes and sign-in. The [administrator workspace](../frontend/src/features/admin/AdminAccounts.tsx) explains that a role change ends existing sessions.
- The [custody schemas](../backend/app/schemas/custody.py) and [complainant API types](../frontend/src/features/complainant/cases-api.ts) represent the redacted view. The [evidence service](../backend/app/services/evidence_service.py) acquires the duplicate-detection lock before checking or writing evidence.
- No schema revisions, migration changes, or dependency additions were needed. The current backend application expects PostgreSQL's default Read Committed isolation for the case/hash duplicate lookup after locking.

## OWASP coverage matrix

| Coverage | Evidence and result |
|---|---|
| A01 / API1, API3, API5 access control | Scope checks follow case ownership and active assignment through evidence, analysis, review and reports. Role, sensitive response fields and removed-assignment behavior are covered by the authorization regression. See SEC-03 and SEC-04. |
| A07 / API2 authentication | bcrypt and length validation, signed JWT and claims, row-locked rotation, absolute expiry, replay revocation, browser origin/CSRF and logout were reviewed. Existing tests cover race and logout. See SEC-03 and SEC-08. |
| A05 injection | Typed inputs and SQLAlchemy query construction use bound values in reviewed repositories. Raw SQL in the local ledger uses a bound lock key. React displays case and forensic text as text. No user-driven SQL construction or application raw HTML renderer was found in reviewed production paths. |
| A04 / A08 cryptography and integrity | Separate application authentication and Fernet settings, SHA-256 for evidence and PDF integrity, and linked local ledger records. Existing tests exercise controlled tampering in disposable storage. |
| A02, A06 / API4, API6, API8 design and limits | Body processing order, staging storage, upload constraints, archive limits, rate limits, audit visibility and production configuration were reviewed. See SEC-01, SEC-05, SEC-06 and SEC-09. |
| A03 / API9 supply chain and inventory | npm and installed Python venv packages were audited. Route and dependency sources are recorded in the [technical inventory](phase-10-technical-inventory.md). No production image or OS scan was performed. |
| A09, A10 logging and exceptions | Authentication and forensic actions are audited with scoped access. Operational logs now omit raw inputs and exceptions. Independent retention and infrastructure access-log policies remain open. See SEC-02 and SEC-10. |
| API7 / API10 integrated services | AI requests target an operator-configured URL, use timeouts and typed responses. No user-controlled remote URL fetch was found in the reviewed flow. Destination restrictions, egress and payload policy remain required for a live provider. |

## Authorization test matrix

Endpoints below are relative to `/api/v1`. Intake authorization applies the server-side role and object rules, even if the UI presents fewer controls.

| Endpoint family | Owner complainant | Other complainant | Assigned investigator | Unassigned or removed investigator | Administrator |
|---|---|---|---|---|---|
| GET case, case evidence, evidence metadata, custody, parsed messages and entities | 200 | 404 | 200 | 404 | 200 |
| GET assignments, timeline, analysis list/detail, reviews, report list/detail/download/verify, evidence download and evidence ledger proof | 403 | 403 | 200 | 404 | 200 |
| GET admin stats and PATCH account role | 403 | Role guard | 403 | Role guard | Privileged |
| POST assignment | 403 | Role guard | 403 | Role guard | Privileged |
| PATCH case and POST evidence upload | Allowed subject to field and status rules | Denied by case scope | Permitted fields and authorized uploads | Denied by case scope | Privileged with workflow restrictions |
| POST parse, analyze, process, verify, review and report generation | Role guard | Role guard | Scoped access | Object-scope denial | Privileged with operation validation |

The [authorization regression](../backend/tests/integration/test_phase12_authorization.py) executes read cases for unauthenticated callers (401), owners, non-owners, active and removed investigators, and administrators. It also checks selected unauthorized writes, deactivated access and exclusion of password hashes, token hashes, encryption fields and storage paths. [Remediation tests](../backend/tests/integration/test_phase12_remediation.py) exercise complete legitimate multipart uploads, log redaction, staff and complainant custody projection, concurrent uploads and concurrent role changes. [ASGI tests](../backend/tests/unit/test_request_body_limit.py) exercise bounded streaming, invalid lengths, disconnects and timeout before the application handles the request.

## Evidence, encryption and integrity

The upload pipeline limits the file read, validates allowed extensions and file signatures, normalizes filenames, calculates SHA-256 on original bytes, stores Fernet ciphertext and writes custody and database metadata. It preserves original bytes for authorized intact downloads. ZIP parsing bounds file count and extracted text and avoids filesystem extraction. Stored ciphertext and downloads are tested with harmless samples. MIME checks establish a supported format, not a malware verdict. Storage and report metadata deliberately omit internal paths from API response models.

Fernet provides confidentiality and authentication at rest. SHA-256 detects differences against recorded bytes and does not encrypt them. JWT or session authentication identifies the requester and does not establish file provenance. The PostgreSQL-backed ledger verifies ordered hash linkage and recorded anchors within a shared trust domain. Keep authentication and encryption keys separate and protect backups and key material independently.

## Dependency checks and production checklist

- npm audit reported zero findings across 233 dependency entries in its local report. PyPA pip-audit reported zero findings across 49 packages in the existing virtual environment. The scanner was run via temporary uvx tooling without installing into the project venv. Results are advisory database snapshots, not a guarantee.
- The frontend npm lockfile is tracked. Backend requirements are unpinned, so a future image rebuild can resolve a different package set. Re-audit deployment artifacts and use a reviewed lock process.
- Git exclusion checks covered the project dotenv file, frontend builds and test results, and evidence/report storage. The private conversation file and local database script remain untracked and are not covered by current ignore rules. Keep them out of any staging operation.
- Require same-origin HTTPS for the browser and API, TLS termination with no alternate insecure ingress, a response CSP with frame-ancestor restrictions, and HSTS where the deployment controls the relevant hostnames.
- Enforce aggregate request limits and streaming timeouts before parsing, isolate temporary spool directories and apply disk/worker quotas. Review global rate policy before scaling out.
- Carry the same redaction policy through reverse proxies and error collectors. Lock down log access, establish security event review and alerts, and document retention, backup and restoration.
- Review database grants, network isolation, secrets rotation, container and operating system advisories, and build reproducibility. Validate release configuration separately from localhost.

## Verified regression results

| Check | Result |
|---|---|
| Complete backend pytest suite | 219 passed. The existing Starlette TestClient deprecation warning was recorded. |
| Complete Playwright suite | 16 passed against the built frontend and isolated backend. The added test observed a browser CSP violation for a harmless inline script and confirmed that it never executed. |
| Frontend checks | TypeScript, ESLint and the production build passed. The build includes document CSP and referrer metadata. |
| Runtime | The localhost built frontend preview and backend database health endpoint both returned HTTP 200. The backend preview uses the separate synthetic PostgreSQL database and storage directories. |

The full suite covers all three roles, session rotation and revocation, case ownership, assignment removal, evidence validation and integrity failure handling, and forensic report access and verification. Shared cross-worker enforcement remains a separately approved deployment or storage requirement.

## Future integration requirements

For OCR and XLM-RoBERTa, use authorized minimum-necessary data, encrypted authenticated service calls, a restricted and pinned destination, egress controls, bounded payloads/responses and concurrency, model/version provenance, and retention and deletion rules. Treat extracted text and model responses as untrusted data and keep human review distinct. Do not send real evidence to a provider as part of test verification.

For any future Ethereum adapter, keep evidence contents, personal identifiers and storage locations off-chain. Define commitment and disclosure policy, use managed keys and least-privilege signing, check chain ID and deployed contract identity, and address replay, reorg and confirmation handling with independent contract and wallet verification. No inference or Ethereum implementation changes were made.

## Central administrator setup and recovery

Previously, privileged account management could create or promote additional administrators, and an administrator could hold multiple independent sessions. The approved follow-up closes those paths. Website setup and the existing initialization script share a PostgreSQL transaction-scoped advisory lock, and account management rejects admin creation, promotion or changes to an administrator. Login serializes on the existing user row and issues an administrator session only when no unexpired, unrevoked session exists. The active-session conflict is returned after password, account and portal verification. Refresh rotates the existing row, logout revokes it, and protected endpoints enforce revocation. A pre-existing multiple-administrator database fails closed for administrator access and requires operator review. [Provisioning service](../backend/app/services/user_service.py) · [Authentication service](../backend/app/services/auth_service.py) · [PostgreSQL advisory locks](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS)

### Local website setup

1. Verify the target database and PostgreSQL instance. Confirm no administrator row exists. Any existing administrator, including a disabled one, closes initial setup. Stop and obtain approval for reconciliation if multiple administrator rows exist. Preserve account IDs, case assignments and audit history.
2. In a private PowerShell session in `backend`, generate a 32-byte random setup key. The command captures the output in the process environment. It does not print the key.

   ```powershell
   $env:ADMIN_SETUP_KEY = .\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

3. Start the backend from that session using the existing uv workflow and the verified database configuration. Transfer the key privately to the designated operator through an approved secret manager or a controlled clipboard. Avoid terminal transcripts, shell history, browser password saving for the setup key, screenshots with secrets, and shared chat. Configure production secret injection through the deployment's secret store and perform setup over HTTPS on trusted ingress. Loopback HTTP is reserved for local development. [Python secrets](https://docs.python.org/3/library/secrets.html)
4. Open `/register?portal=admin`, submit the form, and sign in separately through Admin Login. After the setup succeeds, remove `ADMIN_SETUP_KEY` from the backend environment or secret store, clear any temporary clipboard, and restart affected processes. Any subsequent setup request with the former key is rejected while the administrator exists. The setup URL and responses contain no key or administrator identity.

`ADMIN_SETUP_KEY` has no default. The browser sends it only in the POST body. Application errors and logs omit the submitted value. Setup uses the existing per-client rate limiting infrastructure in its own POST bucket and compares the configured key in constant time. Shared cross-worker counters remain outside the current scope. Configure any production proxy to avoid logging bodies.

### Operator recovery

If the original browser is available, sign out normally. An abandoned session also stops blocking login at its original absolute expiry, which defaults to seven days. For immediate recovery, an authorized host operator verifies the target database from the backend directory, uses the same application environment and records the maintenance in the operational audit trail. Run the local command below and confirm the prompt. It revokes the administrator's sessions while holding the user row lock.

```powershell
uv run --offline --no-project --python .\venv\Scripts\python.exe -m app.seeders.admin_recovery
```

For a lost password or disabled sole administrator, append `--reset-password` and enter the replacement at the private prompts. This restores the same account, revokes prior sessions and writes an audit event. The command has no public endpoint. Existing login throttling may still require waiting for the configured lockout window. If the command reports zero or multiple administrators, stop and obtain approval for a separate reconciliation plan. PostgreSQL owners and direct SQL writers are outside application-level enforcement. Deploy all API workers with the same policy and restrict database write access.

### Policy verification

Complete regression runs passed 236 backend tests and 20 browser tests using disposable PostgreSQL databases and isolated synthetic evidence and report storage. The backend tests exercised concurrent setup and sign-in, direct role enforcement, wrong or missing keys, refresh rotation, expiry and revocation. The local recovery command separately revoked an abandoned synthetic preview session and recorded an audit event. TypeScript, ESLint and the production build passed. npm audit and pip-audit reported zero known vulnerabilities in the checked environments. The existing Starlette TestClient deprecation warning remains.

## Administrator profile and credential changes

The Administrator Profile previously displayed account information without edit controls. The administrator can now edit their full name, change their email or password, and review the sign-out consequence before saving credential changes. A name-only edit preserves the current session. The self-service endpoint derives the account and session from the verified access token and checks browser origin and session-mode headers for browser requests. It accepts profile fields only and cannot alter the account ID, role, activation status or singleton policy. [Profile UI](../frontend/src/features/admin/AdminProfile.tsx) · [Admin route](../backend/app/api/v1/routes/admin.py)

Changing credentials requires the current bcrypt password. Failed checks use a dedicated, database-backed per-account limit based on the configured failed-login threshold and lockout interval. The application validates password strength and confirmation, hashes replacements with a fresh bcrypt salt, and normalizes the login email. PostgreSQL's existing unique email index rejects concurrent duplicates. The user row lock serializes application updates and login. Login rechecks the authorized email and password hash after acquiring that lock. The profile update, session revocations and audit event commit atomically. General login-failure audit events omit submitted email values. Existing administrator-scoped login-attempt records retain the email needed for the login throttle and its management view. [Profile service](../backend/app/services/admin_service.py) · [Login service](../backend/app/services/auth_service.py) · [PostgreSQL row locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS)

Successful credential changes revoke all of the account's sessions, expire the browser refresh cookie and clear in-memory sessions in the requesting tab and cooperating same-origin tabs. The administrator must sign in again using the updated credentials. Profile audit events record the actor ID, server-generated request ID and change categories. Email values, password values and hashes, and tokens are excluded from these events. The flow currently validates email syntax and uniqueness. Independent mailbox ownership verification requires additional mail infrastructure and is outside the current scope. [OWASP sensitive account changes](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#require-re-authentication-for-sensitive-features)

Verification passed 246 backend tests and 21 browser tests against isolated, disposable PostgreSQL databases and synthetic accounts. Backend regressions include concurrent profile updates and duplicate-email insertion, stale login credentials, the persisted password-verification threshold and old-token rejection. The browser test verifies confirmation, name changes, credential changes, two-tab sign-out and sign-in with the updated credentials. The production build, TypeScript, ESLint, npm audit and pip-audit completed successfully. Both dependency audits reported zero known vulnerabilities in the checked environments.
