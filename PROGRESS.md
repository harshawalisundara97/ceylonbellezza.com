# Progress

Read this first when starting a session. Tasks: [TASK_BACKLOG.md](TASK_BACKLOG.md). Order: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

| | |
|---|---|
| Status | In development. The live site is a demo, not ready for real clients |
| Phase | 1. Booking reliability and data integrity |
| Current task | None in progress |
| Last completed task | CBZ-026: Approve partner requests in one transaction |
| Completed | 22 of 69 |
| Remaining | 47 (11 of them blocked) |
| Latest tests | 360 backend tests, site lint, types, build and smoke tests pass (28 December 2026) |
| Latest commit | `git log -1` |
| Next task | CBZ-024 |

## How to resume

1. `git pull origin main`, check `git status`, read the current task's row in the backlog.
2. If a task is `In Progress`, look at uncommitted changes first and finish it. Otherwise take the next task above.
3. Set it `In Progress`, build it with tests, run every check, mark it `Completed`, update this file, commit, push.

## Blocked: needs the owner

| Task | What is needed |
|---|---|
| CBZ-033 Automatic deployment | Vercel Git connection and a way to run migrations on the live database |
| CBZ-031 Remove demo salons | Approval to delete them from the live database |
| CBZ-032 Old demo passwords | Someone with production access to change them |
| CBZ-019, CBZ-036 Email and web domain | A domain and access to its DNS |
| CBZ-029 Privacy policy and terms | Business name, contact details and approval of the text |
| CBZ-042 Photo upload | A storage service |
| CBZ-054, CBZ-065, CBZ-067 | Merchant account, plan pricing, SMS provider |
| CBZ-064 Sinhala and Tamil | Fluent reviewers |

## Live versions (checked 27 December 2026)

- Site: commit 492be56 (Next.js 14). API: commit 291965f. Neither has any phase 1 work.
- Pushes to `main` do not appear to deploy: the newest commit had no deployment, and earlier ones went live hours later.
- **Before the next API deployment, run `alembic upgrade head` on the live database, then deploy straight after.** The
  running version cannot save bookings once the new columns exist.

## Technical decisions

- All booking rules live in `backend/app/booking_rules.py`. Routes never check availability themselves.
- Bookings for one salon are serialised by locking the salon row, so two requests cannot take the same time.
- A booking keeps its own end time, so changing a service later does not move existing bookings.

## Known limitations

- See the open tasks in the backlog. Emails are built and tested with a stand-in sender, not with a real delivery. Until a domain is verified (CBZ-019) Resend only delivers to its own account address.
