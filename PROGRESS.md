# Progress

The project's memory between sessions. Rules: [CLAUDE.md](CLAUDE.md). Tasks: [TASK.md](TASK.md). Order: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

| | |
|---|---|
| Status | In development. The live site is a demo, not ready for real clients |
| Phase | Phases 1 to 10: everything that can be built without the owner is built. Phases 11 to 13 and 17 are partly built; the rest is planned |
| Current task | None |
| Last completed task | CBZ-091: Price options for a service |
| Tasks | 190: 77 DONE, 44 READY, 0 IN_PROGRESS, 46 BACKLOG, 23 BLOCKED. 70 of the open ones can be built without the owner |
| Last verified checkpoint | 2 January 2027, CBZ-091. Results: [AUDIT_LOG.md](AUDIT_LOG.md#test-runs) |
| Database updates | The first 17 are rehearsed on a copy (see [RELEASE.md](docs/RELEASE.md#rehearsals)); the 18th to 31st only in the tests |
| Uncommitted work | None. Commits that are not pushed: `git log origin/main..main` |
| Next task | **CBZ-107**, the first of step 4 in the plan |

## Resume here

CURRENT TASK: none. CBZ-091 is finished and tested.

NEXT ACTION: run `/continue`, which starts CBZ-107. Every GitHub check passed on the commit of CBZ-091 (a1fdf65). The first release (CBZ-070) comes before it in the plan but needs the owner.

While a task is in progress, this section holds: objective, done, remaining, files changed, decisions, tests run with results, next action.

## Blocked: needs the owner

Most urgent: CBZ-070, CBZ-032, and the domain, privacy text and backups, which real clients depend on.

| Task | What is needed |
|---|---|
| CBZ-070 First release | The live database address set privately on the owner's Mac for the backup, then approval to release |
| CBZ-033 Automatic deployment | Vercel access and a way to run migrations on the live database: [the list](docs/RELEASE.md#what-automatic-deployment-still-needs-cbz-033) |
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
- A booking is a visit: `booking_services` holds its services in order, each with its stylist, times and agreed price, without gaps between them. The booking's own
  end and price are the whole visit's, and its service and stylist are the first ones. Only `place` in `booking_rules.py` changes them. Who is
  busy is read from `booking_services`, so rows put into `bookings` by hand need theirs too.
- A service can have 2 to 10 price options (`service_options`). Its own price and length are then the lowest price and the shortest length among them, set by the API, so
  searches, the setup checklist and "From" prices need not look at options. Booking or selling it needs an option. The booking copies the option's name,
  price and length, so options are changed or removed freely instead of archived. A package for a service counts for every option of it.
- Until a visit starts, a change must fit the calendar. After that its services are a record of what was done: never refused, but the salon is told when
  a stylist now has two bookings at once. Kept services keep their agreed price. A paid visit keeps its services until the receipt is refunded.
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
  not `cancelled`, so nothing can drift. Terms never change: end one and add another. A service paid with a package earns the stylist no
  commission. With several services, a percentage counts for every service it is for, an amount comes off once, and one visit of a package pays for one service. Clients see offers on the salon's page, and the salon takes them off when the client pays, not when they book.
- Totals come from `app/reports.py`; pages never download bookings to count them. A test holds the console to a second per request
  with 10,000 bookings.
- Commission is worked out when a sale is saved (`app/commission.py`) and taken back when it is refunded, on that day. Rates are never sent
  to stylists or the public.
- Each salon has its own client records (`app/client_records.py`): matched by email, or by phone when there is none. Older bookings
  are attached when the client list is first opened. The log never names a client.
- Products are sold from stock under the salon lock; `request_id` makes a repeated submit return the first receipt.
- A sale is never edited: a mistake is refunded in full and recorded again. The database refuses one that does not balance.
  Receipt numbers count per salon, under the same salon lock as bookings. No money is moved by the site.
- Tax (`app/tax.py`) is part of the price and never changes what a client pays. Rates are entries with a first day; each sale copies the rate, the
  number and the amount when it is made. All of it counts on the day of the sale, also when part is owed. Refunds and undone sales count on
  their own day, so a month already handed to the accountant never changes. Commission and reports still use prices with tax in them.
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

- See the open tasks in TASK.md. Emails are built and tested with a stand-in sender, not with a real delivery. Until a domain is verified (CBZ-019) Resend only delivers to its own account address.

## Session history

Newest first. Older work: `git log --grep "CBZ-NNN"`.

### 2 January 2027: CBZ-091, price options for a service

- An owner gives a service options such as "Short hair" and "Long hair", each with its own price and length. Clients see "From", choose one, and only then see
  the times that fit it. The salon chooses one for a booking or a walk-in sale.
- Emails, the calendar, history, receipts and files show the option, as in "Cut (Long hair)". Bookings already made keep what was agreed.
- Spreadsheets with services have no options yet: they are added afterwards on the services page.
- For the owner to decide: a package for a service pays for its most expensive option too.
- Release order: database, API, then the site. The new site needs the `options` that the new API sends. Undoing the database update keeps bookings, their prices
  and lengths, and loses the options and their names in bookings.
- New: `ServiceOption` in `backend/app/models/service.py`, migration `a1c4e7b20031`, `backend/tests/test_service_options.py`,
  `frontend/components/admin/OptionsEditor.tsx`, `frontend/e2e/service-options.spec.mjs`. Changed most: `backend/app/booking_choice.py` (`choose`),
  `backend/app/routers/services.py`, `frontend/components/BookingForm.tsx`, `frontend/lib/adminData.ts` (`menuItems`).

### 2 January 2027: CBZ-089, several services in one visit: booking page

- A client picks up to five services, in the order they are done, each with its own stylist or anyone, and sees the total time and price. "Book" beside a
  service adds it to what was chosen.
- The confirmation, private link, emails and the copy of personal data show each service with its time and stylist, and its price except in emails.
- No database update. The API goes live before the site: the page needs `POST /salons/{slug}/availability`. The old address and a booking with one service
  still work. A calendar file is CBZ-095 and was not built.
- New: `backend/tests/test_visit_online.py`, `frontend/components/VisitServiceList.tsx`, `frontend/e2e/visit-online.spec.mjs`. Changed most:
  `frontend/components/BookingForm.tsx`, `backend/app/routers/public.py`.
- To run the browser tests on a Mac: it has no `base32`, so make the demo authenticator key another way, or every operator test fails.

### 2 January 2027: CBZ-090, several services in one visit: console and payment

- The salon books up to five services at once, and adds, removes or hands over services before or during the visit. Each stylist has their own part in the calendar.
- The receipt has a line for each service, an extra goes with one of them, and commission, offers and refunds follow each line.
- The bookings file has a line for each service, with what was paid on the first. A stylist's client totals count only what they did.
- No database update. The API goes live before the site: the new dialogs need `POST /dashboard/bookings/availability`. Old answers only gained fields.
- New: `backend/tests/test_visit_changes.py`, `frontend/app/admin/bookings/VisitServices.tsx`, `ChangeBookingModal.tsx` beside it (was `MoveBookingModal.tsx`),
  `frontend/e2e/visit.spec.mjs`. Changed most: `backend/app/routers/bookings_dashboard.py`, `backend/app/routers/sales.py`, `backend/app/offers.py`, `frontend/lib/adminData.ts`.

### 2 January 2027: audit log

`AUDIT_LOG.md` now records audits, findings and test runs; the rules are in section 7 of CLAUDE.md. `scripts/tasks.py check` also checks the findings, and
`scripts/tasks.py audit` lists what changed since each area was checked. The first checks found CBZ-188 and CBZ-189.

### 2 January 2027: CBZ-088, several services in one visit: rules and storage

- A visit fits only if every service fits its stylist's hours, time off and bookings. "Anyone" prefers the person who can do most of the visit.
- Moving keeps what was agreed for each service, and its stylist while they still do it. Reopening checks every stylist. Every stylist of a visit sees it.
- Reports give each service and stylist their own part. They were identical before the database update, after it and after undoing it, on 745 demo bookings.
- New: `BookingService` in `backend/app/models/booking.py`, migration `a1c4e7b20030`, `backend/tests/test_visits.py`. Changed most:
  `backend/app/schedule.py`, `backend/app/booking_rules.py`, `backend/app/routers/bookings_dashboard.py`, `backend/app/reports.py`.

### 1 January 2027: CBZ-129, tax on receipts

- Off by default. Only the owner sets the rate and registration number, on the profile page, from today or a later day. Managers can download the file.
- Printed and emailed receipts show the rate, the amount and the number. The sales page has a spreadsheet of taxed receipts for the chosen days:
  sales, refunds and undone sales are separate rows, without client names.
- Found while testing: refunding all that was paid on a partly owed sale also ends the debt, so that row takes back the rest of the sale.
- New: `backend/app/tax.py`, `backend/app/models/tax.py`, `backend/app/schemas/tax.py`, `backend/app/routers/tax.py`, migration `a1c4e7b20029`,
  `backend/tests/test_tax.py`, `frontend/components/admin/TaxForm.tsx`, `frontend/lib/tax.ts`, `frontend/e2e/tax.spec.mjs`.
- The speed test for 10,000 bookings failed once while the computer was busy, and passed alone.
- For the accountant (CBZ-130): the wording ("Tax", not "VAT" or "Tax invoice"), rounding per receipt, tax on money still owed or written off,
  and packages, which are taxed when sold and not when used.

### 1 January 2027: workflow setup

No product code changed. `TASK_BACKLOG.md` became `TASK.md` with the new statuses; every ID and text stayed. Added `/idea`, `/continue` and
`scripts/tasks.py`. The history below moved here from HANDOVER.md. CI checks the queue and Python code, installs exactly the locked site
packages, uses the Python version in `backend/.python-version` and Node.js 22, and looks for known problems in dependencies weekly too.
Results: on a clean copy with Python 3.12 and Node.js 22, all backend, site and browser tests passed. Three backend tests first failed while
the computer was overloaded (a speed limit and two sign-in codes) and passed when run again. Both commands were tried in throwaway copies.
Commit 28f6123: all five CI jobs passed on GitHub, both dependency checks included.

### 30 December 2026 to 1 January 2027: CBZ-071 to CBZ-127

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
