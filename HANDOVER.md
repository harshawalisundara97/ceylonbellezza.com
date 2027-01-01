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
| Latest code commit | CBZ-127: find it with `git log --grep CBZ-127`, and check its CI run with `gh run list` |
| Status | 72 of 187 tasks completed. None of the work since 291965f (API) and 492be56 (site) is live, as last checked on 29 December 2026 |
| In progress | Nothing. No half-finished code |
| Next task | **CBZ-129**, tax on receipts (below) |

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

**CBZ-080**, invitation links instead of emailed passwords:
- Adding a salon, approving a partner request and adding a sign-in answer with `invitation_link` and `email_sent`. `admin_password`,
  `temporary_password` and `PUT /dashboard/sign-ins/{id}/password` are gone, so release the API and the site together.
- The link works once, for 7 days. `POST /dashboard/sign-ins/{id}/invitation` (owners) and `POST /admin/salons/{id}/invitation`
  (operators, only until the owner has chosen a password) make a new one and end the earlier one.
- Whoever invites can see the link, so an owner could open it and choose the password themself. The activity log then says the
  invited person chose it. This stays so until emails reach real people (CBZ-019) and the link no longer has to be shown.
- Also fixed: a wrong password took longer to refuse than an unknown email, which told who has an account (`verify_password`).
- New files: `backend/app/invitations.py`, `backend/tests/test_invitations.py`, `frontend/components/admin/InvitationModal.tsx`.

**CBZ-082**, stop false bookings: 3 unanswered online bookings at a salon and 6 in all for one phone number or email, however the
number is written. New: `backend/app/booking_limits.py`, migration `a1c4e7b20019`, `backend/tests/test_false_bookings.py`. Someone who uses
a new number and email each time is only held back by the 20 an hour for each network address. CBZ-067 (SMS) would allow checking numbers.

**CBZ-073**, message queue with retries: emails are saved in the same commit as the change, sent after the answer and tried again.
Use `app.messages.queue` before the commit. New: `backend/app/messages.py`, `backend/app/account_emails.py`, `backend/app/models/message.py`,
migration `a1c4e7b20020`, `backend/tests/test_messages.py`. Not checked: a real delivery, and whether Vercel lets the work after the answer finish
(see [docs/RELEASE.md](docs/RELEASE.md)).

**CBZ-074**, notice when scheduled work stops: one email when a job is late, and the operator's System page with the last runs and the
emails waiting or given up. New: `backend/app/job_watch.py`, `backend/app/models/job_run.py`, `backend/app/routers/system.py`, migration
`a1c4e7b20021`, `backend/tests/test_job_watch.py`, `frontend/app/platform/system/page.tsx`.

**CBZ-072**, database connections: dropped ones are replaced, each server keeps at most 5, and slow queries and lock waits end with a 503.
Changed: `backend/app/database.py`, `backend/app/observability.py`. New: `backend/tests/test_database_limits.py`. Not checked against the live database.

**CBZ-081**, chat assistant: reads only the salons that fit the question, up to a fixed size, and has daily limits. Changed:
`backend/app/routers/chat.py`, `backend/app/rate_limit.py`, `backend/app/config.py`. New: `backend/tests/test_chat_limits.py`.
Tested with a stand-in for the model: no real answer has been asked for.

**CBZ-098**, setup checklist: the owner's first page lists what online booking still needs, and the operator's list shows which salons can't be
booked and why. New: `backend/app/setup.py`, `backend/app/routers/setup.py`, `backend/app/schemas/setup.py`, `backend/tests/test_setup.py`,
`frontend/components/admin/SetupChecklist.tsx`.

**CBZ-097**, partner requests: one email to the operator for each, and an acknowledgement to the applicant, once a day at most for an address.
New: `backend/app/lead_emails.py`, `backend/tests/test_lead_emails.py`.

**CBZ-084**, booking rules per salon: owners and managers set the shortest notice, how far ahead and the last time to change a booking, on the
profile page. The defaults are what was fixed before. New: `backend/app/routers/booking_rules.py`, `backend/app/schemas/booking_rules.py`, migration
`a1c4e7b20022`, `backend/tests/test_booking_rules.py`, `frontend/components/admin/BookingRulesForm.tsx`. The site needs the new API, so the API is
released first.

**CBZ-085**, automatic confirmation: a choice under the booking rules, off by default. An online booking, or a new time the client chooses, is
confirmed at once with one email to each side. Bookings already waiting still need an answer. The limits on false bookings count these too, until the
salon changes their status. New: migration `a1c4e7b20023`, `backend/tests/test_automatic_confirmation.py`.

**CBZ-086**, new bookings show in the console: while it is on screen, every page asks each 30 seconds. The menu shows how many requests need an
answer, a notice says when a client booked or moved something, and the bookings page loads it. Bookings now remember when they were made online
(`requested_at`). New: `GET /dashboard/bookings/new`, migration `a1c4e7b20024`, `backend/tests/test_new_bookings.py`,
`frontend/components/admin/NewBookings.tsx`.

**CBZ-100**, clients and services from a spreadsheet: a CSV file is checked first and each problem is shown by row; nothing is saved unless every row
is right. Who and what is there already stays as it is. At most 5,000 rows. New: `backend/app/spreadsheet.py`,
`backend/app/routers/spreadsheet_import.py`, `backend/tests/test_spreadsheet_import.py`, `frontend/components/admin/ImportModal.tsx`,
`frontend/e2e/import.spec.mjs`. No database change. The client list now also shows clients without a booking, except to stylists.

**CBZ-101**, booking link kit: a page with a short link for the poster, Facebook, Instagram and WhatsApp, a QR code to download and an A4 poster to
print. Openings are counted by day and source, and nothing about the visitor is kept. The printed code holds the site's address (`FRONTEND_URL`), so
**salons should not print posters before the final domain is set (CBZ-036)**. New: `backend/app/routers/booking_link.py`, migration `a1c4e7b20025`,
`backend/tests/test_booking_link.py`, `frontend/app/admin/booking-link/`, `frontend/components/admin/Poster.tsx`,
`frontend/components/CountOpening.tsx`, `frontend/e2e/booking-link.spec.mjs`; the short addresses are in `frontend/next.config.mjs`.

**CBZ-126**, sell a service without a booking: "New sale" on the sales page takes services, each with its stylist and extras, and products.
- Reports count a walk-in as one completed visit at the price before discounts, like a booking; a full refund removes it. It is left out of the no-show rate
  and of the client counts, because a walk-in has no client record.
- A refund now takes commission back from each stylist by their own share (`refund_commissions`). Migration `a1c4e7b20026` moves earlier refunds there.
- A service or stylist with sales can't be deleted any more, only archived.
- New: `backend/tests/test_walk_in_sales.py`. Changed most: `backend/app/commission.py`, `backend/app/reports.py`, `backend/app/routers/sales.py`,
  `frontend/components/admin/TakePaymentModal.tsx`.

**CBZ-128**, cash drawer: open it, put money in or take it out, count and close it. Each cash payment or refund names the drawer that was open
(`payments.drawer_id`) and the expected amount is stored at closing, so a closed day never changes. Salons can take cash without opening it; once a
salon has used the drawer, such cash is shown apart. Files: `backend/app/cash.py`, `backend/app/routers/cash.py`, `backend/app/models/cash.py`,
migration `a1c4e7b20027`, `backend/tests/test_cash_drawer.py`, `frontend/app/admin/cash/`.

**CBZ-127**, part payment and money owed:
- Only a known client can owe. Anything else that doesn't add up is still refused as a mistake.
- Commission is earned in full on the day of the sale, also when part is owed. A refund takes back its share; the rule is stated in
  `backend/app/commission.py` and on the commission page.
- A refund can't be more than was paid, and what is given back is not owed again. Giving back everything that was paid ends the sale and the debt.
- A sale nobody paid for can be undone; a debt that won't be paid can be written off, which keeps the commission.
- Packages are still paid in full. A walk-in's receipt can't be emailed, only printed.
- Files: migration `a1c4e7b20028`, `backend/tests/test_money_owed.py`, `frontend/components/admin/MoneyOwed.tsx`,
  `frontend/components/admin/ClientPicker.tsx`; changed most: `backend/app/routers/sales.py`, `TakePaymentModal.tsx`, `ReceiptModal.tsx`.

Tests run on 1 January 2027: 1012 backend tests, 17 site tests and 22 browser tests passed; lint had 0 errors and 44 warnings; the build passed.
Not checked: scanning the picture with a real phone. The codes match the examples of the standard (RFC 6238).

## Next task: CBZ-129, tax on receipts

The requirement is its row in the backlog. Nothing has been built. The order after it is in IMPLEMENTATION_PLAN.md. A receipt is a `Sale` and is never
changed afterwards, so the rate and the registration number have to be copied onto it when it is made. Read `backend/app/models/sale.py`,
`backend/app/routers/sales.py`, `frontend/components/admin/Receipt.tsx` and the emailed receipt in `backend/app/booking_emails.py` first.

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
