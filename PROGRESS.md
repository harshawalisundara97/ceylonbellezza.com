# Progress

Read this first when starting a session. Tasks: [TASK_BACKLOG.md](TASK_BACKLOG.md). Order: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).
New session or account: [HANDOVER.md](HANDOVER.md).

| | |
|---|---|
| Status | In development. The live site is a demo, not ready for real clients |
| Phase | Phases 1 to 10: everything that can be built without the owner is built. Phase 11 has started; 12 to 23 are planned |
| Current task | CBZ-128, open and close the cash drawer: built; waiting for a full pass of the browser tests (see HANDOVER.md) |
| Last completed task | CBZ-126: Sell a service without a booking |
| Completed | 70 of 187 (54 of the first 69; CBZ-070 to CBZ-187 were added on 30 December 2026) |
| Remaining | 117: 23 blocked, 20 waiting for a blocked task, 74 that can be built without the owner |
| Latest tests | For CBZ-126: 976 backend tests, 17 site tests, 22 browser tests, lint and build passed on 1 January 2027. The first 17 database updates are rehearsed on a copy (see RELEASE.md); the 18th to 26th (CBZ-078, CBZ-082, CBZ-073, CBZ-074, CBZ-084, CBZ-085, CBZ-086, CBZ-101, CBZ-126) only in the tests |
| Latest commit | `git log -1` |
| Next task | CBZ-070, the first release: needs the owner. After it: CBZ-032 and CBZ-031 with the owner, and finishing **CBZ-128** (open and close the cash drawer) |

## How to resume

1. `git pull origin main`, check `git status`, read the current task's row in the backlog.
2. If a task is `In Progress`, look at uncommitted changes first and finish it. Otherwise take the next task above.
3. Set it `In Progress`, build it with tests, run every check, mark it `Completed`, update this file, commit, push.

## Blocked: needs the owner

| Task | What is needed |
|---|---|
| CBZ-070 First release | The live database address set privately on the owner's Mac for the backup, then approval to release |
| CBZ-033 Automatic deployment | Vercel Git connection and a way to run migrations on the live database |
| CBZ-075, CBZ-076, CBZ-077 Backups, test copy, monitoring | Database provider's plan, storage, a second database, a monitoring account |
| CBZ-031 Remove demo salons | Approval to delete them from the live database |
| CBZ-032 Old demo passwords | Someone with production access to change them |
| CBZ-019, CBZ-036 Email and web domain | A domain and access to its DNS |
| CBZ-020 Reminders | The same domain, and `CRON_SECRET` set in the API project. The code is built and tested |
| CBZ-029 Privacy policy and terms | Business name, contact details and approval of the text |
| CBZ-042 Photo upload | A storage service |
| CBZ-054, CBZ-065, CBZ-067 | Merchant account, plan pricing, SMS provider |
| CBZ-120 Who receives online payments | A decision: each salon's own merchant account, or the platform's |
| CBZ-117, CBZ-118 Delivery results, WhatsApp | The SMS account; a verified WhatsApp business account |
| CBZ-130, CBZ-153 Tax and payroll | An accountant to check them |
| CBZ-064, CBZ-180 Sinhala and Tamil | Fluent reviewers |
| CBZ-052 Accessibility | Someone to try booking with VoiceOver or TalkBack. The rest is built and tested |

## Check of the first 69 tasks (30 December 2026)

All statuses agree with the repository: 54 completed, 13 blocked, 2 pending.
- Each completed task's commit is on `main` and names the task. All but two came with automated tests; those two are the release
  guide (CBZ-034, followed on a scratch copy only) and the load test (CBZ-068, a script run by hand).
- 718 backend tests passed again that day, and the newest commit passed every GitHub check.
- CBZ-020 and CBZ-052 are built but stay blocked: no real reminder was delivered and nobody has listened with a screen reader.
- CBZ-011, 019, 029, 031, 032, 036, 042, 054 and 064 to 067 have no finished work in the code. CBZ-033 has only the tested release steps.
- "Completed" means in the repository. None of it is live yet.

## Live versions (checked 29 December 2026)

- Site: commit 492be56 (Next.js 14). API: commit 291965f. Neither has any phase 1 work.
- Pushes to `main` do not appear to deploy: the newest commit had no deployment, and earlier ones went live hours later.
- **Next release: follow [docs/RELEASE.md](docs/RELEASE.md).** The database must be updated first, and everyone signs in again.

## Technical decisions

- All booking rules live in `backend/app/booking_rules.py`. Routes never check availability themselves.
- Bookings for one salon are serialised by locking the salon row, so two requests cannot take the same time.
- A booking keeps its own end time and price, so changing a service later does not alter existing bookings.
- Opening hours and stylists' hours are read in `backend/app/schedule.py`. No hours means no online booking.
- Clients reach a booking by a signed private link. An account is optional: an emailed one-time link proves the address,
  and the bookings made with that address are the history.
- The public site's text is in the code in English, inside `t()`, which is also the key in `frontend/lib/i18n/si.json` and `ta.json`.
  `npm run languages` adds new sentences to those files; tests fail on missing ones. A language is offered to visitors only when
  `reviewed` is true in `core.ts`. `DRAFT_LANGUAGES=1` (build and start) shows the drafts. Messages from the API are still English only.
- Copies and erasing are in `app/personal_data.py`. Erased visits and payments stay in the salon's figures without a name. Nothing is
  erased while a visit is still ahead. A name typed on a sale without a booking belongs to no client record, so it is not found.
  Closing a salon covers every table with a `salon_id`, new ones included. The log keeps what was done, not by whom.
- `backend/scripts/load_test.py` holds the response time limits. The volume (300 salons, a million bookings, 5 visitors at once) is an
  assumption, not agreed with the owner. A search that looks at many calendars loads them together (`Calendars` in `app/schedule.py`).
- Promotions and packages (`app/offers.py`): the day of the visit decides, not the day of payment. Uses are counted from sales that are
  not `cancelled`, so nothing can drift. Terms never change: end one and add another. A visit paid with a package earns the stylist no
  commission. Clients see offers on the salon's page, and the salon takes them off when the client pays, not when they book.
- Totals come from `app/reports.py`; pages never download bookings to count them. A test holds the console to a second per request
  with 10,000 bookings.
- Commission is worked out when a sale is saved (`app/commission.py`) and taken back when it is refunded, on that day. Rates are never sent
  to stylists or the public.
- Each salon has its own client records (`app/client_records.py`): matched by email, or by phone when there is none. Older bookings
  are attached when the client list is first opened. The log never names a client.
- Products are sold from stock under the salon lock; `request_id` makes a repeated submit return the first receipt.
- A sale is never edited: a mistake is refunded in full and recorded again. The database refuses one that does not balance.
  Receipt numbers count per salon, under the same salon lock as bookings. No money is moved by the site.
- Two-step sign-in (`app/two_step.py`) is required for operators: without it only the account page works. The app's key is encrypted with
  a key made from `JWT_SECRET_KEY` (`TWO_STEP_PREVIOUS_SECRET` while that changes); recovery codes are hashes that do not depend on it. Only operators have the columns so far; the
  functions work on any account that has them (CBZ-079).
- Nobody types or is sent a first password. An invited account has an empty `password_hash`, so it cannot be signed in to; the link
  (`app/invitations.py`, 7 days) is used through `/auth/reset-password`. Links are never stored or logged, only shown to whoever invites.
- `/health/ready` compares the database with `DATABASE_REVISION` in `app/routers/health.py`. Every new migration changes it; a test fails otherwise.
- One phone number or email can have 3 online bookings waiting for an answer at a salon and 6 in all (`app/booking_limits.py`). The
  numbers are an assumption, not agreed with the owner. What a salon enters itself is confirmed at once, so it is never counted.
- Every email but error alerts is saved with the change it is about (`app/messages.py`) and sent after the answer. `email_sent` means "on
  its way". Six tries over about nine hours, never past 23 hours, because Resend ignores a repeated key for 24. Content is encrypted with a
  key made from `JWT_SECRET_KEY` and deleted once sent or given up, so an erased client can still get an email queued in the last day.
- Scheduled work is listed in `app/job_watch.py` and wrapped in `recorded(...)`. Ordinary requests look for late work every ten minutes, after
  their answer, and email `ALERT_EMAIL` once. Without any visitors nobody is told; the operator's System page always shows the last runs.
- Each server keeps at most 5 database connections (`app/database.py`). A query may take 15 seconds and a wait for a lock 5; after that the
  visitor gets a 503. The limits are set in every transaction (`SET LOCAL`), because a connection pooler can refuse them at the start.
  Work that needs longer lifts them itself, as `scripts/load_test.py` does. Migrations have no limits.
- The chat assistant reads at most 12 salons, chosen in `app/routers/chat.py` by the words of the question, and about 8,000 characters of them.
  It looks for the words as typed, so a question in Sinhala or Tamil rarely finds a salon and gets a general selection.
  Limits: 10 messages a minute and 100 a day for each address, 500 a day for the site (`CHAT_MESSAGES_PER_DAY`).
- Give the database connection back (`db.rollback()` or a commit) before waiting for another service: each server has only 5.
- The setup checklist (`app/setup.py`) asks `Schedule` whether a service fits an ordinary week. Nothing about it is stored.
- Public forms let anyone type any address, so an email to that address must not repeat what was typed (`app/lead_emails.py`).
- When an appointment may start is decided by `TimeLimits` in `app/booking_rules.py`: `client_limits(salon)` for clients, `salon_limits(salon)` for
  what the salon enters itself. Offered and accepted times both use it. Clients change a booking online until `change_until(...)`.
- A time a client chooses online gets its status from `set_first_status` in `app/booking_rules.py`. The limits on false bookings count bookings the
  salon hasn't looked at (`UNSEEN` in `app/models/booking.py`): waiting, or confirmed automatically.
- What the console asks by itself goes through `quietAdminFetch` in `frontend/lib/adminApi.ts`: it never renews the sign-in or leaves the page.
- A client record can exist without a booking, since CBZ-100. Nothing records agreement to marketing yet; clients from a spreadsheet must count as
  not having agreed when CBZ-114 adds it.
- Attempt limits are stored in the database, so all servers share them.
- Every request checks the account and its `session_version`, so sessions can be ended at once.
- Changes by owners and operators go through `backend/app/audit.py` in the same commit as the change.

## Known limitations

- See the open tasks in the backlog. Emails are built and tested with a stand-in sender, not with a real delivery. Until a domain is verified (CBZ-019) Resend only delivers to its own account address.
