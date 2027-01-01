# Handover

For continuing in a new Claude session or account without the earlier conversation. Written 1 January 2027.
This repository is public: never put secrets, live addresses of the database, or personal data in it.

**Read in this order:** [CLAUDE.md](CLAUDE.md) (Git rules), this file, [PROGRESS.md](PROGRESS.md) (state, blockers, technical
decisions), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) (order). Look up single rows in [TASK_BACKLOG.md](TASK_BACKLOG.md); it is long.
There is no `PROJECT_MAP.md`: the layout is in [README.md](README.md#project-layout).

## Where things stand

| | |
|---|---|
| Project | Ceylon Bellezza: a salon booking marketplace for Sri Lanka, with a console for salons and one for the operator |
| Repository | https://github.com/harshawalisundara97/ceylonbellezza.com |
| Branch | `main`, the only one allowed |
| Latest code commit | `2f020c0` (CBZ-071). Later commits up to this handover only change documents: see `git log` |
| CI on `2f020c0` | All four jobs passed: backend, site, dependencies, booking in a real browser |
| Status | 55 of 187 tasks completed. None of the work since 291965f (API) and 492be56 (site) is live, as last checked on 29 December 2026 |
| In progress | Nothing. No half-finished code |
| Next task | **CBZ-078**, two-step sign-in for operators (below) |

## Done in the last session

CBZ-071, the readiness check:
- `GET /health/ready` answers 200 only when the database answers and is at the revision the code expects, otherwise 503 with the reason.
- `backend/scripts/check_release.py` checks the API and the site after a release. It only reads.
- New: `backend/app/routers/health.py`, `backend/scripts/check_release.py`, `backend/tests/test_check_release.py`, `HANDOVER.md`.
  Changed: `backend/app/main.py`, `backend/app/config.py`, `backend/tests/test_health.py`, `docs/RELEASE.md` and the planning files. Deleted: none.

Tests run on 1 January 2027: 731 backend tests and 17 site tests passed; lint had 0 errors and 40 warnings; the build passed.
The release script was also tried against the real API and site on local servers, with a current and an older database.
Not checked: whether Vercel shares the commit with the API. If not, `/health/ready` shows `unknown`.

## Next task: CBZ-078, two-step sign-in for operators

The requirement is its row in the backlog. Nothing has been built. How sign-in works today:

| Where | What |
|---|---|
| `backend/app/routers/auth.py` | `platform_admin_login` checks the password and returns a session at once. `_limit_attempts` holds the limits |
| `backend/app/auth/dependencies.py` | `session_token` makes sessions; `signed_in` checks `session_version` on every request; `_with_role` refuses with 428 while `must_change_password` is set |
| `backend/app/models/admin.py` | `PlatformAdmin`, and `_Account`, which it shares with `SalonAdmin` |
| `backend/app/admin.py` | The raw database panel has **its own** password sign-in (`PlatformAdminAuth`). Off by default, but it would be a way around the code |
| `frontend/app/platform/login/page.tsx`, `frontend/components/admin/ConsoleLogin.tsx` | The form. `ConsoleLogin` is shared with the salon console |
| `frontend/app/platform/account/page.tsx`, `frontend/components/admin/AccountPanel.tsx` | Where setting it up would fit |
| `frontend/e2e/helpers.mjs` | `signInOperator` signs in with only a password, so the browser tests need a code too |

Suggested steps (a proposal, not decided), tests first:
1. Migration `a1c4e7b20018`: the authenticator secret, the last used time step, and hashed recovery codes. Change `DATABASE_REVISION` in
   `backend/app/routers/health.py` with it, or a test fails.
2. After a right password, return a short-lived token that is only good for the second step, not a session. Follow the reset link's
   `use` claim, which already keeps such tokens from working as sessions.
3. Check the code under a row lock and remember its time step, so it works once. Limit attempts with `app/rate_limit.py`.
4. Operators without it set up may only reach the setup, as `must_change_password` does today. Turning it on ends older sessions
   (`end_sessions`), so none gets around it.
5. Ask for it in the raw panel too. Record turning it on and off with `audit.record`, never the secret or a code.
6. The site: the code step, setup and recovery codes, and the browser tests.

Settle before building:
- **Ask the owner:** how an operator who lost both phone and recovery codes gets back in. A command run on the owner's computer, like
  `scripts/rotate_admin_password.py`, would fit.
- How the secret is protected in the database: it cannot be hashed, so encrypt it with a key from the settings.
- CBZ-079 uses the same rules for salon staff, so keep the code usable for both kinds of account, without building that now.

After it: CBZ-080, CBZ-082, CBZ-073, CBZ-074, CBZ-072, CBZ-081 (step 1 in the plan).

## Blocked

Everything that waits for the owner is in [PROGRESS.md](PROGRESS.md#blocked-needs-the-owner). Most urgent: the first release (CBZ-070), the old demo
passwords (CBZ-032), and the domain, privacy text and backups, which real clients depend on.

## Setting up

Installing, settings and demo data: [README.md](README.md#running-locally). Names only: `DATABASE_URL`, `TEST_DATABASE_URL` and `JWT_SECRET_KEY` are needed to
work and test; the rest are optional. `.env` files are not in the repository, so a new computer needs its own.

```bash
git pull origin main && git status
createdb ceylon_bellezza_test   # once
cd backend && TEST_DATABASE_URL=postgresql://localhost/ceylon_bellezza_test DATABASE_URL=postgresql://localhost/ceylon_bellezza .venv/bin/pytest -q
cd frontend && npm run lint && npm run build && npm test
```

- The tests delete every table in the test database. To run parts at the same time, give each its own, with `test` as a separate word in its name.
- Build the site **without** `NEXT_PUBLIC_API_URL` before `npm test`, or the home page test fails.
- Ask the owner before committing, pushing or deploying, unless they already said so. After a push, check the CI run.
