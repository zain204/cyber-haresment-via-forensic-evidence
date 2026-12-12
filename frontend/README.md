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
separate browser session for each role. The overview describes role
permissions while the corresponding case tools are still in development.
