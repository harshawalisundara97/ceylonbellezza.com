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
| Latest code commit | CBZ-078: find it with `git log --grep CBZ-078`, and check its CI run with `gh run list` |
| Status | 56 of 187 tasks completed. None of the work since 291965f (API) and 492be56 (site) is live, as last checked on 29 December 2026 |
| In progress | Nothing. No half-finished code |
| Next task | **CBZ-080**, invitation links instead of emailed passwords (below) |

## Done in the last session

**CBZ-071**, the readiness check (`2f020c0`): `GET /health/ready`, and `backend/scripts/check_release.py` to look at the API and the site after a release.
Not checked: whether Vercel shares the commit with the API. If not, `/health/ready` shows `unknown`.

**CBZ-078**, two-step sign-in for operators:
- It is required. Without it an operator only reaches the account page. Codes work once, attempts are limited, and turning it on ends older sessions.
- `POST /auth/platform-admin/login` now answers with a `code_token` instead of a session; `/auth/platform-admin/code` gives the session.
- The raw database panel asks for the code too, typed straight after the password.
- Lost phone and recovery codes: `backend/scripts/reset_two_step.py`, run by the owner. How: [README.md](README.md#two-step-sign-in-for-operators).
- Before changing `JWT_SECRET_KEY`, read [docs/RELEASE.md](docs/RELEASE.md#if-a-secret-leaks): the apps' keys are encrypted with it, and `TWO_STEP_PREVIOUS_SECRET` moves them.
- New packages: `cryptography` and `segno`. Run `pip install -r requirements.txt` again in an existing environment.
- New files: `backend/app/two_step.py`, `backend/app/routers/two_step.py`, `backend/alembic/versions/a1c4e7b20018_two_step_sign_in.py`,
  `backend/scripts/reset_two_step.py`, `backend/tests/test_two_step.py`, `frontend/components/platform/TwoStepPanel.tsx`, `frontend/e2e/two-step.spec.mjs`.

Tests run on 1 January 2027: 776 backend tests, 17 site tests and 18 browser tests passed; lint had 0 errors and 40 warnings; the build passed.
Not checked: scanning the picture with a real phone. The codes match the examples of the standard (RFC 6238).

## Next task: CBZ-080, invitation links instead of emailed passwords

The requirement is its row in the backlog. Nothing has been built. How it works today:

| Where | What |
|---|---|
| `backend/app/routers/leads.py` | `approve_lead` makes a temporary password, emails it, and returns it as `temporary_password` |
| `backend/app/routers/sign_ins.py` | An owner types a first password for managers and stylists, or a new temporary one (`give_temporary_password`) |
| `backend/app/routers/salons.py`, `backend/app/onboarding.py` | An operator adding a salon types the owner's first password; `add_salon` creates the account |
| `backend/app/email.py` | `send_owner_invite` holds the password; `send_password_reset` shows how a link is sent |
| `backend/app/routers/auth.py` | `reset_password`: a signed link that works once, because a new password raises `session_version`. Invitations can follow it |
| `frontend/app/platform/leads/page.tsx`, `frontend/app/admin/sign-ins/page.tsx`, `frontend/components/ResetPasswordForm.tsx` | The pages involved |

Keep in mind:
- Until the domain is verified (CBZ-019), emails do not reach real people. The operator or owner must still be able to copy the link and pass it on.
- An account whose invitation was not used yet must not be able to sign in, and sending it again must end the earlier link.

After it: CBZ-082, CBZ-073, CBZ-074, CBZ-072, CBZ-081 (step 1 in the plan).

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
