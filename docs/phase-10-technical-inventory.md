# Technical inventory after Phase 10

This inventory describes the current checkout and the verified local preview. The university report and a production deployment are separate deliverables.

## Architecture and dependencies

| Layer | Actual stack and responsibility | Source |
|---|---|---|
| Browser | React 19, TypeScript, Vite 8, React Router 7, Radix UI for accessible primitives, Lucide icons, and shared CSS tokens. Public landing, browser authentication, complainant, investigator, and administrator workspaces. | [Frontend manifest](../frontend/package.json), [entry point](../frontend/src/main.tsx), [role router](../frontend/src/features/workspace/WorkspaceAccess.tsx), [styles](../frontend/src/styles/) |
| Application API | FastAPI/Uvicorn, Pydantic, SQLAlchemy, psycopg2, Alembic, PyJWT, bcrypt, cryptography, HTTPX, Pillow and ReportLab. Routes call services, services enforce authorization and use repositories, and repositories perform SQL operations. | [Requirements](../backend/requirements.txt), [app](../backend/app/main.py), [routes](../backend/app/api/v1/routes/), [services](../backend/app/services/), [repositories](../backend/app/repositories/) |
| Persistence | PostgreSQL for accounts, transactions, case records, forensic metadata, custody, authentication and audit. Fernet-encrypted evidence and PDFs reside in filesystem storage, with file references and integrity hashes in PostgreSQL. | [Database setup](../backend/app/core/database.py), [storage](../backend/app/core/storage.py), [encryption](../backend/app/services/encryption_service.py) |
| AI boundary | The API validates responses from separately configured HTTP endpoints for OCR and text classification. The repository AI entry point, OCR/classification implementations and model loader have no executable implementation. | [HTTP client](../backend/app/services/ai_client.py), [AI scaffold](../ai-service/app/), [model directory](../ai-service/trained-models/) |
| Ledger boundary | A PostgreSQL-backed SHA-256 chain is selected by the backend and supports append and verification. Core evidence and report operations record anchors locally. The Ethereum adapter is empty. | [Ledger service](../backend/app/services/blockchain_service.py), [local adapter](../backend/app/blockchain/local_ledger_adapter.py), [Ethereum adapter](../backend/app/blockchain/ethereum_adapter.py) |

The local browser proxy forwards `/api` to FastAPI. [Vite configuration](../frontend/vite.config.ts)
The Compose file defines PostgreSQL 16 and the backend, with separate persistent database and application storage volumes. Container startup runs Alembic before Uvicorn. Compose expects an external AI service and does not provision a frontend container. The localhost preview uses the existing development processes and disposable PostgreSQL databases. Production HTTPS, the shared browser/API origin, secrets, persistence and environment-specific service configuration require separate deployment verification. [Compose](../docker-compose.yml) · [Backend Dockerfile](../backend/Dockerfile) · [Frontend operations](../frontend/README.md)

## PostgreSQL schema

Application IDs are UUIDs. `created_at` and `updated_at` below are timezone-aware timestamps. Structured optional attributes use JSONB where specified in the models. Arrow notation indicates a foreign key to the referenced table.

| Table | Actual columns and relationships |
|---|---|
| [users](../backend/app/models/user.py) | id, full_name, unique email, password_hash, phone, role, is_active, last_login_at, created_at, updated_at |
| [cases](../backend/app/models/case.py) | id, unique case_number, title, description, status, priority, complainant_id → users, accused_identifier, incident_date, closed_at, created_at, updated_at |
| [case_assignments](../backend/app/models/case_assignment.py) | id, case_id → cases, investigator_id → users, assigned_by → users, assigned_at, is_active. Unique case/investigator pair. |
| [evidence](../backend/app/models/evidence.py) | id, unique evidence_number, case_id → cases, uploaded_by → users, original_filename, unique stored_filename, storage_path, file_size, mime_type, evidence_type, source_platform, sender_identifier, original_timestamp, description, sha256_hash, is_encrypted, status, integrity_status, last_verified_at, parsed_metadata (JSONB), created_at, updated_at |
| [custody_entries](../backend/app/models/custody_entry.py) | id, evidence_id → evidence, performed_by → users, action, description, ip_address, created_at |
| [extracted_messages](../backend/app/models/extracted_message.py) | id, evidence_id → evidence, sequence_no, sender, message_text, sent_at, extraction_method, created_at. Unique evidence/sequence pair. |
| [extracted_entities](../backend/app/models/extracted_entity.py) | id, evidence_id → evidence, message_id → extracted_messages, entity_type, value, created_at |
| [analysis_results](../backend/app/models/analysis_result.py) | id, evidence_id → evidence, language, category, severity, confidence, ocr_text, model_version, details (JSONB), created_at |
| [analysis_reviews](../backend/app/models/analysis_review.py) | id, analysis_result_id → analysis_results, reviewer_id → users, decision, final_category, final_severity, comments, created_at |
| [reports](../backend/app/models/report.py) | id, unique report_number, case_id → cases, generated_by → users, title, summary, status, file_path, file_sha256, created_at, updated_at |
| [blockchain_records](../backend/app/models/blockchain_record.py) | id, evidence_id → evidence, report_id → reports, unique custody_entry_id → custody_entries, event_type, ledger_type, anonymized_case_id, data_hash, previous_hash, unique record_hash, tx_hash, block_number, created_at |
| [refresh_tokens](../backend/app/models/refresh_token.py) | id, user_id → users, unique token_hash, expires_at, revoked, created_at |
| [login_attempts](../backend/app/models/login_attempt.py) | id, email, user_id → users, ip_address, user_agent, success, created_at |
| [audit_logs](../backend/app/models/audit_log.py) | id, user_id → users, action, resource_type, resource_id, ip_address, user_agent, details (JSONB), created_at. Resource IDs are polymorphic references. |

Revision [8a71449bfb9e](../backend/migrations/versions/8a71449bfb9e_create_initial_tables.py) creates the 14 application tables and their constraints. Revision [a4b5c1d2f458](../backend/migrations/versions/a4b5c1d2f458_add_parsed_metadata_to_evidence.py) adds evidence parsing metadata. Alembic tracks the active revision in `alembic_version`. Refresh security reuses the existing table. Timeline rows are assembled from existing tables and have no separate persistence table.

The standalone [schema.sql](../database/schema.sql) is empty. Alembic and the SQLAlchemy models are the maintained schema sources. All 14 table column lists above were cross-checked on the isolated migrated PostgreSQL preview.

## API inventory

Routes below are relative to `/api/v1`, except the two health checks. Braced identifiers are UUIDs unless the route schema states otherwise.

| Methods and paths | Purpose | Route source |
|---|---|---|
| POST `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Public complainant registration, sign-in, credential rotation and session revocation | [auth](../backend/app/api/v1/routes/auth.py) |
| GET `/users/me`; GET/POST `/users` | Own account and admin-only account list or creation | [users](../backend/app/api/v1/routes/users.py) |
| GET/POST `/cases`; GET/PATCH `/cases/{case_id}`; GET/POST `/cases/{case_id}/assignments`; DELETE `/cases/{case_id}/assignments/{investigator_id}` | Case submission, scoped listing/details, permitted field updates and assignment records | [cases](../backend/app/api/v1/routes/cases.py) |
| GET/POST `/cases/{case_id}/evidence`; GET `/evidence/{evidence_id}`, `/evidence/{evidence_id}/custody`, `/evidence/{evidence_id}/download`; POST `/evidence/{evidence_id}/verify` | Evidence upload, metadata, recorded custody, integrity-gated download and recorded hash check | [evidence](../backend/app/api/v1/routes/evidence.py) |
| POST `/evidence/{evidence_id}/parse`; GET `/evidence/{evidence_id}/messages`, `/evidence/{evidence_id}/entities` | Deterministic extraction and authorized paged access to stored text and entities | [evidence](../backend/app/api/v1/routes/evidence.py) |
| POST `/evidence/{evidence_id}/analyze`, `/evidence/{evidence_id}/process`; GET `/evidence/{evidence_id}/analysis`, `/analysis/{analysis_id}`; GET/POST `/analysis/{analysis_id}/reviews` | External analysis request, parse-and-analyze, stored results, and human reviews | [analysis](../backend/app/api/v1/routes/analysis.py) · [reviews](../backend/app/api/v1/routes/reviews.py) |
| GET `/cases/{case_id}/timeline` | Ordered, paged activity assembled from recorded system and optional evidence-content timestamps | [timeline](../backend/app/api/v1/routes/timeline.py) |
| GET/POST `/cases/{case_id}/reports`; GET `/reports/{report_id}`, `/reports/{report_id}/download`, `/reports/{report_id}/verify` | List and render case reports, read metadata, download encrypted-at-rest PDF and verify the PDF/ledger | [reports](../backend/app/api/v1/routes/reports.py) |
| GET `/verification/ledger`, `/verification/evidence/{evidence_id}` | Verify the local hash chain and check evidence against its database hash and local anchor | [verification](../backend/app/api/v1/routes/verification.py) |
| GET `/admin/stats`, `/admin/audit-logs`, `/admin/audit-logs/actions`, `/admin/login-attempts`; PATCH `/admin/users/{user_id}` | Administrator aggregates, filtered audit/login records and account access changes | [admin](../backend/app/api/v1/routes/admin.py) |
| GET `/health`, `/health/db` | Application liveness and database connectivity | [application](../backend/app/main.py) |

## Roles and investigation workflow

| Capability | Complainant | Investigator | Administrator |
|---|---|---|---|
| Case visibility | Own cases | Active assignment required | All cases |
| Case creation and updates | Creates own case. Backend permits complaint field edits while submitted. | Status transitions and priority on assigned cases | Can create on behalf of an active complainant and update supported case fields |
| Assignment | No assignment actions | Reads assignments on accessible cases | Adds eligible investigators, removes or reactivates assignments |
| Evidence | Upload on an open owned case, read scoped metadata and custody. Backend also permits scoped parsed message/entity reads. | Authorized upload, metadata, extraction, integrity, local proof, and original download | Same forensic actions across authorized cases |
| Timeline, analysis, review, reports | No privileged timeline, analysis review, or internal report actions | Assigned cases only | Authorized cases system-wide |
| Users and audit | Own profile | Own profile | Account list/create and changes to another account's role/status, stats and audit |

The role guard in the browser controls navigation. The backend independently validates the session, active account, current role, case ownership and active assignment. Out-of-scope object lookups generally return 404 to avoid confirming that an ID exists. [Dependencies](../backend/app/api/dependencies.py) · [Case access](../backend/app/services/case_service.py) · [Evidence access](../backend/app/services/evidence_service.py)

1. Registration creates a complainant account. Browser sign-in sends the browser-session header and validates the exact origin. Refresh state uses a Secure, HttpOnly, SameSite=Strict host cookie. Browser access tokens remain in memory. Backend checks active session state, rotates refresh credentials transactionally, and revokes sessions on logout or replay. Admin deactivation revokes sessions. [Browser session](../backend/app/api/browser_session.py) · [Auth service](../backend/app/services/auth_service.py) · [Auth repository](../backend/app/repositories/auth_repository.py) · [Session provider](../frontend/src/features/auth/SessionProvider.tsx)
2. Complaint creation assigns a case number, submitted status and medium priority. Admin assignment validates an active investigator, records the assignment and advances a submitted case. Investigators move through permitted statuses and can change priority. Admin reassignment composes add and remove operations. The case records its closure timestamp. [Case service](../backend/app/services/case_service.py)
3. Evidence upload verifies case access and status, validates extension and content signature, enforces the upload limit, computes SHA-256 from original bytes, checks case-level duplicates, and stores encrypted bytes under a server-generated name. Archive processing separately enforces extraction limits. The database stores metadata and records upload custody, local anchoring and an audit event. Downloads require an integrity match before releasing the original bytes. [Evidence service](../backend/app/services/evidence_service.py) · [Validation](../backend/app/utils/validators.py) · [Integrity](../backend/app/services/integrity_service.py) · [Chat parser](../backend/app/services/chat_parser_service.py)
4. Custody and audit events are emitted by explicit backend operations. Reading metadata alone does not write a custody recipient or view event. Phase 10 shows chronological custody without revealing actor identifiers in the complainant UI. Local proof checks the database hash, related ledger anchor and ledger chain. The timeline merges creation, assignment, uploads, custody, automated results, reviews, reports and optional dated messages. The administrator case audit identifies recorded changes to status or priority, but these audit entries do not contain previous and next values. Generic case status/priority history, transfer of responsibility and actor identities beyond account IDs do not have dedicated timeline events. [Custody](../backend/app/services/custody_service.py) · [Timeline assembly](../backend/app/services/timeline_service.py) · [Local proof](../backend/app/services/verification_service.py)
5. Existing parsers extract supported chat/email data or image metadata after integrity checks. The classifier adapter sends image/OCR or parsed text inputs to the configured service and persists returned results only after a successful response. Human reviews can confirm, modify, or reject a stored result. The backend derives effective values from the latest review. [Parsing](../backend/app/services/parsing_service.py) · [Analysis](../backend/app/services/analysis_service.py) · [Review](../backend/app/services/review_service.py)
6. ReportLab generates a case-specific PDF snapshot for cases with 1–50 evidence items. The backend preserves the PDF hash, encrypts the file, persists report metadata, and anchors the hash in the local ledger. Retrieval, verification, and download enforce case access. The web UI uses attachment downloads. Existing records have a status and identifier, with no version lineage or court certification field. [Report generation and access](../backend/app/services/report_service.py) · [PDF formatting](../backend/app/services/pdf_service.py)

## Implementation and verification status

| Category | Findings |
|---|---|
| Fully implemented and tested | Local authentication and role workspaces, complaints and assignment, evidence upload/extraction/download, integrity checks, custody, the supported timeline, local ledger verification, and forensic PDF generation/verification/download. |
| Implemented but not fully verified | The human review UI connects to the persisted-results API. Existing backend integration tests cover its rules with a controlled classifier fixture. The local preview cannot exercise a real classifier result. Docker deployment configuration exists; this phase verified the localhost preview. |
| Partially implemented | AI orchestration, output validation and persistence are implemented in FastAPI. The service-side inference required for real results is absent. Timeline and administrator workload describe only records their underlying APIs supply. |
| Placeholder or scaffold only | Bundled AI application modules, trained-model directory, the [analysis task module](../backend/app/tasks/analysis_tasks.py), and Ethereum adapter. Ledger enum/transaction fields provide an extension point. |
| Not implemented | Production AI model/OCR service, asynchronous analysis job progress, Ethereum on-chain anchoring or independent timestamping, report version history, legal certification, forensic results for unsupported formats, standalone case notes, and a complete case-status or assignment transition feed. |

Pytest covers Python units and PostgreSQL API integration. Playwright covers real localhost browser workflows, Chrome, device widths, themes, keyboard behavior, session handling and role boundaries. Browser tests use synthetic accounts and harmless attachments. Backend integration fixtures reset disposable test tables and isolate encrypted storage per test. [Backend tests](../backend/tests/) · [Browser tests](../frontend/e2e/) · [Playwright configuration](../frontend/playwright.config.ts)

The Phase 10 backend run passed all 197 tests with the existing Starlette TestClient deprecation warning. The final combined Playwright run passed all 15 tests, including the three role workflows and the real forensic journey with unmodified evidence and generated PDF byte checks. TypeScript, ESLint, and the production build passed. The npm audit reported zero vulnerabilities on the checked dependency tree. The repository's [GitHub Actions workflow file](../.github/workflows/ci.yml) is empty.

Security controls include bcrypt password hashing, JWT and session checks, refresh replay handling, strict configured browser origins, rate limits, audit records, upload validation and a separate at-rest encryption key. These controls do not make the local ledger independently tamper-proof. The local ledger shares the database trust boundary. A production handoff needs approved AI data handling, dependency review, backups and restoration tests, deployment-specific security testing, monitoring, and any authorized independent anchoring requirements. [Security settings](../backend/app/core/config.py) · [Security middleware](../backend/app/middleware/)

## Phase 11 frontend refinement

Phase 11 split the public entry, authentication and protected role views into
separate JavaScript chunks. Vite's public entry fell from 481.00 KB to 373.06 KB
uncompressed and from 145.24 KB to 120.30 KB gzip. Shared CSS expanded from
31.32 KB to 34.35 KB uncompressed. Roles, authentication APIs and forensic
data paths use the existing implementation. [Route composition](../frontend/src/app/App.tsx)
· [Workspace access](../frontend/src/features/workspace/WorkspaceAccess.tsx)

The interface now provides keyboard focus on workspace route changes,
scroll cues for overflowing tables, text and tone for status labels,
resilient long forensic identifiers, and clearer custody and timeline
grouping. Authentication retains the existing session protections and
announces submission status independently. Both themes retain the existing
reduced-motion preferences. These checks are targeted accessibility
verification, without a formal WCAG conformance claim. [UI controls](../frontend/src/components/ui/)
· [Workspace styles](../frontend/src/styles/) · [Browser tests](../frontend/e2e/)

Phase 11 adds no database migration or backend feature. The existing local
PostgreSQL ledger continues to serve verification. Real OCR, classification
inference, Ethereum anchoring, and production deployment verification remain
open.

The final Phase 11 Playwright run passed all 15 scenarios. The complete backend
suite passed 197 tests with the existing Starlette TestClient warning.
TypeScript, ESLint and the production build passed. The npm audit reported
zero vulnerabilities for the checked dependency tree.

A separate Chrome pass inspected 18 screen configurations across eight
viewport widths and both themes. Before-and-after screenshots use synthetic
records and are stored outside the repository. The final mobile table was
also checked visually for readable headers and intentional scrolling.

## Phase 12 security review

The [security audit](security-audit-phase-12.md) records the endpoint authorization
matrix, evidence and cryptographic trust boundaries, dependency checks and
production requirements. The frontend build now serves a document CSP and
the HTML delivers a no-referrer policy. The existing backend headers continue
to protect API responses. Production still requires a verified HTTPS edge and
document framing headers.

The approved backend changes enforce complete aggregate body limits before
request parsing and redact operational errors and request targets. Role
changes revoke existing sessions, complainant custody is projected to a
limited view, and duplicate evidence submissions are serialized within a
transaction. These changes reuse PostgreSQL without schema or migration
changes. The per-worker limiter remains active by scope decision. Cross-worker
enforcement is pending and requires separately approved shared storage or
trusted ingress. AI inference and Ethereum anchoring remain outside scope.

Phase 12 verification passed 219 backend tests and 16 Playwright tests,
including the authorization matrix, security remediation regressions, and
built-document CSP check.
TypeScript, ESLint and the production build passed. npm and PyPA advisory
scans reported zero findings in the checked frontend tree and installed
Python environment.

## Unified authentication portals

The landing page retains the existing Login and Register links. Both account
pages use one keyboard-accessible role selector with User as the default label
for `complainant`. The Investigator and Admin selections show role-specific
sign-in forms and registration guidance. Only User has a public registration
form. Public registration continues to assign the `complainant` role, including
when an API client supplies extra privileged role fields. [Authentication page](../frontend/src/features/auth/AuthPage.tsx)

The browser sends an optional `portal` form field to the existing login
endpoint. The service compares it with the database role after password
verification and while holding the user row lock. A mismatch shares the
invalid-credentials response and creates no access token, refresh cookie, or
session record. Existing API clients can omit the field and authenticate only
as the account's stored role. The browser also checks the role returned by
`/users/me` before it publishes the in-memory session. Workspace routes and
backend resource checks continue to enforce the authenticated account's
permissions. [Login endpoint](../backend/app/api/v1/routes/auth.py) · [Session API](../frontend/src/features/auth/auth-api.ts) · [OWASP authentication responses](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-responses)

The original portal work introduced no new role, tenant, dependency, endpoint,
or schema change. A subsequent scoped policy update enforces one central
administrator in the application and initialization script, and one live
session for that account.

Verification passed 226 backend pytest tests and 19 Playwright tests against
disposable PostgreSQL databases and isolated synthetic storage. The tests
cover all three role matches, wrong-portal responses with no session record,
public registration role enforcement, direct workspace access, keyboard
selection, and both themes at mobile, tablet, and desktop widths. TypeScript,
ESLint, and the production build passed. npm audit reported zero known
vulnerabilities for the checked dependency tree. The preview screenshot set
contains all 24 combinations of account page, role, desktop or mobile layout,
and light or dark theme.

## Central administrator policy

`GET /api/v1/auth/admin-setup` returns only setup availability. Its companion
`POST` accepts a validated identity, password confirmation and the configured
one-time setup key. The website redirects successful setup to Admin Login and
issues no session. Once the administrator exists, normal account management
cannot create, promote, demote, deactivate or delete an administrator.

PostgreSQL transaction-scoped advisory locking serializes initial provisioning
with the initialization script. Existing user row locks serialize administrator
login and recovery. The existing `refresh_tokens` row is the logical session,
including after rotation. A second correctly authenticated administrator login
receives a conflict while any unexpired session is active. Logout, absolute
expiry and the local operator recovery command free the session for a later
login. Investigators and complainants retain multi-session access.

The policy uses the existing schema. Follow the audit's setup and recovery
instructions before operating the policy on a persistent database. [Central administrator audit and runbook](security-audit-phase-12.md#central-administrator-setup-and-recovery)

The backend integration suite passed 236 tests, including concurrent
provisioning and login, role boundaries, cookie-backed session rotation,
expiry, revocation and recovery. The existing Starlette TestClient
deprecation warning remains. The local recovery command also revoked a real
abandoned synthetic preview session and recorded its audit event. TypeScript,
ESLint and the production frontend build passed. npm audit and pip-audit
reported zero known vulnerabilities for the checked environments.

All 20 Playwright tests passed on a fresh synthetic preview database. The
browser run verified initial setup, registration closure, the rejected
second device, shared-session tabs, logout and successful sign-in from the
second device after logout. The forensic browser test honors `Retry-After`
and releases its administrator session in cleanup. Eight screenshots cover
the available and closed registration states on desktop and mobile in both
themes.

### Files changed for the policy

- Backend configuration, routes, and session enforcement: `backend/.env.example`, `backend/app/core/config.py`, `backend/app/api/dependencies.py`, `backend/app/api/v1/routes/auth.py`, `backend/app/middleware/rate_limiter.py`, and `backend/app/schemas/auth.py`.
- Backend provisioning and recovery: `backend/app/repositories/auth_repository.py`, `backend/app/repositories/user_repository.py`, `backend/app/services/admin_service.py`, `backend/app/services/auth_service.py`, `backend/app/services/user_service.py`, `backend/app/seeders/admin_seeder.py`, and `backend/app/seeders/admin_recovery.py`.
- Frontend: `frontend/src/features/admin/AdminAccounts.tsx`, `frontend/src/features/auth/AdminSetup.tsx`, `frontend/src/features/auth/AuthPage.tsx`, and `frontend/src/features/auth/auth-api.ts`.
- Backend regression coverage: `backend/tests/integration/conftest.py`, `backend/tests/integration/test_admin_policy.py`, `backend/tests/integration/test_auth_portals.py`, and `backend/tests/integration/test_phase12_remediation.py`.
- Browser regression coverage: `frontend/playwright.config.ts`, `frontend/e2e/00-admin-setup.spec.js`, `frontend/e2e/auth-portals.spec.ts`, `frontend/e2e/forensics.spec.js`, and `frontend/e2e/investigator.spec.js`.
- Documentation: `docs/phase-10-technical-inventory.md` and `docs/security-audit-phase-12.md`.

## Administrator profile self-service

The Administrator Profile presents the account details, full-name editor and
credential fields using the existing theme and form components. Credential
changes show an explicit confirmation and return to Admin Login after the
server revokes the previous sessions. Name-only edits refresh the displayed
profile in the current session.

`PATCH /api/v1/admin/profile` uses the authenticated administrator's identity,
the existing PostgreSQL user and refresh-token tables, and the existing unique
email index. It applies current-password verification, a database-backed
verification rate limit, atomic updates and session revocation, and a
sanitized audit event. Login checks the submitted email and the verified
password hash again under the account lock. The existing initial setup and
local recovery paths remain available under the singleton policy.
[Security audit](security-audit-phase-12.md#administrator-profile-and-credential-changes)

The implementation changes the backend admin route, admin schema and service,
authentication dependency, audit and user repositories, and login service.
Frontend changes cover the admin profile and page, shared auth API and session
state, workspace access, and auth styles. Regression coverage lives in
`backend/tests/integration/test_admin_profile.py` and
`frontend/e2e/zz-admin-profile.spec.js`.

The final verification passed 246 backend pytest tests and 21 Playwright
tests. It covered email-only, password-only and combined updates, name-only
session preservation, incorrect and rate-limited password verification,
duplicate-email races, simultaneous credential mutations, outdated login
requests, unauthorized requests, and session revocation across two tabs.
TypeScript, ESLint, and the frontend production build passed. npm audit and
pip-audit reported zero known vulnerabilities in the checked environments.
The existing Starlette TestClient deprecation warning remains.

### Files changed for profile self-service

- Backend: `backend/app/api/dependencies.py`, `backend/app/api/v1/routes/admin.py`, `backend/app/repositories/audit_repository.py`, `backend/app/repositories/user_repository.py`, `backend/app/schemas/admin.py`, `backend/app/services/admin_service.py`, and `backend/app/services/auth_service.py`.
- Frontend: `frontend/src/features/admin/AdminPage.tsx`, `frontend/src/features/admin/AdminProfile.tsx`, `frontend/src/features/auth/AuthPage.tsx`, `frontend/src/features/auth/SessionProvider.tsx`, `frontend/src/features/auth/auth-api.ts`, `frontend/src/features/auth/session-context.ts`, `frontend/src/features/workspace/WorkspaceAccess.tsx`, and `frontend/src/styles/auth.css`.
- Tests: `backend/tests/integration/test_admin_profile.py`, `frontend/e2e/zz-admin-profile.spec.js`, `frontend/e2e/00-admin-setup.spec.js`, and `frontend/playwright.config.ts`. The administrator setup test retains its prior coverage as JavaScript, avoiding a Node type dependency in the frontend TypeScript check.
- Documentation: `docs/phase-10-technical-inventory.md` and `docs/security-audit-phase-12.md`.
