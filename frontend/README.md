# Frontend authentication

Run the existing FastAPI app and then run `npm run dev` in this directory. Open
`http://localhost:5173`. The local Vite server proxies `/api` to
`http://127.0.0.1:8000`. Set the server-only `CHFS_DEV_API_TARGET` environment
variable to change that upstream address.

Serve the built frontend and FastAPI `/api` under the same HTTPS origin in
production. Configure that exact origin in `AUTH_BROWSER_ORIGINS`. Keep
`CORS_ORIGINS` limited to explicitly approved origins. The localhost HTTP
exception for browser requests requires backend debug mode, and the refresh
cookie keeps the Secure attribute even in development.

Browser authentication uses an HttpOnly refresh cookie and a memory-only
access token. Session changes are coordinated across tabs when the browser
provides Web Locks. The backend rejects reused refresh tokens and revokes
the affected session. After rollout, an access token issued before session
binding must be refreshed or replaced by signing in again.

The public landing browser tests run with `npm run test:e2e`. Set
`CHFS_AUTH_E2E=1` only when Vite proxies to a verified disposable backend
database. The tests create synthetic complainants. To run the privileged
role cases, supply synthetic account credentials through
`CHFS_E2E_ADMIN_EMAIL`, `CHFS_E2E_ADMIN_PASSWORD`,
`CHFS_E2E_INVESTIGATOR_EMAIL` and `CHFS_E2E_INVESTIGATOR_PASSWORD`.

The workspace overview is available for the account's assigned role at
`/workspace/complainant`, `/workspace/investigator`, or `/workspace/admin`.
Open `/register` to create a synthetic complainant account on a disposable
preview database. For the other roles, use accounts seeded for that same
database. Store synthetic credentials outside the repository and use a
separate browser session for each role.

The complainant workspace supports complaint submission, case details, evidence
upload and custody history, and a read-only account profile. Search, filters,
pagination and summary counts use the account's case records.

The investigator workspace lists cases with an active assignment. Investigators
can review complaint details and recent system activity, change priority, and
move cases through the permitted status transitions. For assigned cases, they
can inspect evidence metadata and custody, verify original bytes using the
server's integrity check, and download originals as attachments. Uploads are
available while a case is open. The profile is read-only, and the case API
provides a complainant account ID.

For manual review, use the seeded investigator account on the disposable
preview database and open `/workspace/investigator/cases`. Cases appear after a
synthetic administrator assigns them through the existing cases API. The
investigator browser test creates assigned cases and submits harmless sample
evidence. Use disposable PostgreSQL databases and separate evidence storage
when running these tests.

The administrator workspace provides system statistics, account management,
investigator workload, case updates, investigator assignments, evidence
oversight, and read-only audit logs. The backend prevents administrators from
changing their own role or account status. Account deactivation revokes
sessions. Role changes also revoke existing sessions, so an active account must
sign in again to use its updated role.

Assignment coverage and investigator workload load on demand and use at most
the 24 most recently submitted cases, with that limit identified in the
interface. The case list checks assignments for the visible page. Reassignment uses the
existing assignment and removal endpoints. If removal cannot be confirmed
after the replacement is assigned, review both assignments before taking
another action.

For manual review, sign in with a seeded synthetic administrator and open
`/workspace/admin`. The administrator browser test creates a synthetic case,
accounts, assignment history and sample evidence in the disposable preview.
The audit log shows the events recorded by the backend during those actions.

The investigator and administrator case details include evidence inspection,
chronological custody, local ledger checks, a paginated investigation timeline,
stored analysis and human review, and downloadable forensic reports. Open the
forensic panels to load their data. The preview has no inference service, so
requests for classification return the backend's service-unavailable response.
The local PostgreSQL ledger supports integrity checks. See the
[technical inventory](../docs/phase-10-technical-inventory.md) for capabilities,
permissions, and configuration boundaries.

### Interface and route loading

The public landing page is the initial route. Authentication, workspace
navigation, and role-specific views load in separate JavaScript chunks.
The session provider still wraps every protected route. Role-specific views
load after the workspace role check. Route loading and failure states offer a
visible status message and a reload action.

Workspace navigation moves focus to the destination content on a path change.
Overflowing tables keep readable column widths, show a scroll hint, and can
be scrolled with the keyboard.
Status labels retain their text in both themes. The password visibility control
stays within the input frame, and submission progress is announced separately.
Forensic hashes, filenames and identifiers wrap without shortening their values.
The shared reduced-motion preference disables decorative transitions and
animations, including the brief forensic disclosure reveal.

The Phase 11 production build reduced the public entry bundle from 481.00 KB
to 373.06 KB uncompressed and from 145.24 KB to 120.30 KB gzip. CSS grew from
31.32 KB to 34.35 KB uncompressed. These are build artifact sizes rather than
network timing measurements.

The final Phase 11 verification passed all 15 Playwright scenarios and all 197
backend tests. Browser checks cover 320, 375, 390, 768, 1024, 1280, 1440, and
1920 px in both themes. The tests exercise keyboard navigation, intentional
table scrolling, reduced motion, and the existing authorized workflows.
Live verification uses disposable PostgreSQL databases and separate evidence
and report storage.
