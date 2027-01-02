# Audit log

What was inspected, what was found and how it was checked, so nothing is audited, tested or reported twice without a reason.
Rules: [CLAUDE.md](CLAUDE.md#7-audits-tests-and-issues). Issues are fixed through [TASK.md](TASK.md). Never delete an entry: add to it.

## Areas

`PASSED`: the named checks were done and passed. `PARTIAL`: only some of it was inspected. `ISSUES`: an open finding. `NOT_INSPECTED`: no audit yet, whatever its
tests say. No area counts as audited beyond the scope written here. `python3 scripts/tasks.py audit` lists the files changed since the commit of each row.

| Area | State | Commit | Files | Scope checked | Audit |
|---|---|---|---|---|---|
| Who may call each API route | PASSED | 6ab9da8 | `backend/app/routers` `backend/app/auth` `backend/app/main.py` | All 147 routes listed: each without a staff sign-in is public on purpose or checks its own token. Not checked: what each route then lets a role see, beyond its tests | AUD-004 |
| Secrets in the repository | PASSED | 6ab9da8 | `.` | Every line ever added, searched for eight kinds of key and for database addresses. Old demo passwords are known: CBZ-032 | AUD-004 |
| Unsafe SQL, code and HTML | PASSED | 6ab9da8 | `backend/app` `backend/scripts` `frontend/app` `frontend/components` `frontend/lib` | Searched for SQL built from text, `eval`, `exec`, `pickle` and shells: none. The one raw HTML place escapes its text | AUD-004 |
| Known problems in dependencies | PASSED | 28f6123 | `backend/requirements.txt` `frontend/package-lock.json` | `pip-audit` and `npm audit` in CI on 1 January 2027: none. CI repeats it on every push and every Monday | AUD-003 |
| Copies and erasing of data | ISSUES | 6ab9da8 | `backend/app/personal_data.py` | Only how the tables of a salon are found | AUD-004 |
| Booking rules and free times | PASSED | 6ab9da8 | `backend/app/schedule.py` `backend/app/booking_rules.py` `backend/app/models/booking.py` | The change of CBZ-088 read line by line, with every route that books, moves or reopens | AUD-006 |
| Tax on receipts | PASSED | 6ab9da8 | `backend/app/tax.py` `backend/app/routers/tax.py` | The change of CBZ-129 read line by line. Not checked: whether the rules suit an accountant (CBZ-130) | AUD-005 |
| Migrations, backup and undo | PARTIAL | 291965f | `backend/alembic` | The first 17 rehearsed on a copy; the later ones only by the tests | AUD-002 |
| Pipeline and workflow | PASSED | 28f6123 | `.github` `scripts` `.claude` | Every CI job ran on GitHub; the queue check refused five broken queues | AUD-003 |
| Payments, refunds, cash, commission | NOT_INSPECTED | – | `backend/app/routers/sales.py` `backend/app/cash.py` `backend/app/commission.py` | Tests only | – |
| Sign-in, sessions, two-step, invitations | NOT_INSPECTED | – | `backend/app/auth` `backend/app/two_step.py` `backend/app/invitations.py` | Tests only | – |
| Separation between salons | NOT_INSPECTED | – | `backend/app/routers` | Tests only | – |
| Emails, queue, scheduled work, chat | NOT_INSPECTED | – | `backend/app/messages.py` `backend/app/job_watch.py` `backend/app/routers/chat.py` | Tests only | – |
| Site: pages, forms, phone sizes | NOT_INSPECTED | – | `frontend/app` `frontend/components` | Tests only, accessibility rules included. Nobody has used a screen reader (CBZ-052) | – |
| Speed with many salons | NOT_INSPECTED | – | `backend/scripts/load_test.py` | Measured for CBZ-068 on 29 December 2026, not since the later features | – |
| Live site and hosting | NOT_INSPECTED | – | – | Versions looked up on 29 December 2026. Needs the owner | – |

**Next audits, in this order:** separation between salons; payments, refunds and commission; sign-in and sessions; then the load test. Do them before the first
release (CBZ-070), or when `audit` shows that one of the passed areas changed.

## Findings

`OPEN`, `FIXED_UNVERIFIED` or `VERIFIED` (fixed, and the original case tried again). Details of an open one are in its task.

| ID | Finding | Task | State | How it was verified |
|---|---|---|---|---|
| AUD-004-F1 | A salon's "Download everything" file can leave out receipt lines, by chance | CBZ-188 | OPEN | |
| AUD-004-F2 | Tests that measure time fail on a busy computer, so a failure says little | CBZ-189 | OPEN | |
| AUD-005-F1 | Giving back all that was paid on a partly owed sale reversed only the cash in the tax file | CBZ-129 | VERIFIED | A test of that refund in `backend/tests/test_tax.py` failed before the fix and passes |
| AUD-006-F1 | A stylist chosen for a move could be swapped for another without saying so, if they stopped doing the service at that moment | CBZ-088 | VERIFIED | `test_a_chosen_stylist_is_never_swapped_quietly` |
| AUD-006-F2 | The test with 10,000 bookings did not cover the new table of services | CBZ-088 | VERIFIED | It now fills that table; old and new code were timed on the same data |
| AUD-007-F1 | Taking the first service off a visit that had just started gave it a later start, so it counted as not started: it could not be completed and the client was emailed | CBZ-090 | VERIFIED | `test_a_visit_that_has_started_stays_started`, and the same steps in the browser |
| AUD-007-F2 | A dialog moves the cursor to its first field shortly after it opens, also when someone is already typing in another | CBZ-190 | OPEN | |
| AUD-008-F1 | On the booking page, nothing showed which choice of "The appointment is for" the keyboard was on | CBZ-089 | VERIFIED | The keyboard test in `frontend/e2e/visit-online.spec.mjs` checks the outline |
| AUD-008-F2 | Unused and undefined names in three Python files were pushed: CI's `ruff` check was missing from the checks in CLAUDE.md, so nobody ran it first. Nothing was broken in use | CBZ-089 | VERIFIED | CI's own command failed on f53dcf1 and passes after the fix. It is now in the list |
| AUD-009-F1 | The log of a changed service rounded an option's price to six digits, so Rs. 12,345.67 became 12345.7 | CBZ-091 | VERIFIED | Found before it was committed. `test_who_may_change_options_and_the_log` uses that price |

## Audits

Statuses: `COMPLETED`, `PARTIALLY_COMPLETED`, `BLOCKED`, `NEEDS_REVIEW`. Each covers only the scope written here.

| ID | Date | Kind | Scope and checks | Result | Status |
|---|---|---|---|---|---|
| AUD-001 | 30 December 2026 | Task statuses | The first 69 tasks against the code and commits | All agree. [Details](PROGRESS.md#check-of-the-first-69-tasks-30-december-2026) | COMPLETED |
| AUD-002 | 29 December 2026 | Release rehearsal | Backup, 17 migrations, restore, undo, on copies | Passed; one fault in undo fixed. [Details](docs/RELEASE.md#rehearsals) | PARTIALLY_COMPLETED: not on the live database |
| AUD-003 | 1 January 2027 | Workflow, pipeline, dependencies | Queue rules, both commands, CI, dependency problems | Passed at 28f6123 | COMPLETED |
| AUD-004 | 2 January 2027 | Security and data, baseline | Access to routes, secrets in history, unsafe code, tables in the data copy, leftover notes in the code. At 6ab9da8 | Two findings. `npm audit` could not reach its service from the Mac, so CI's result of 1 January stands | PARTIALLY_COMPLETED: see the areas not inspected |
| AUD-005 | 1 January 2027 | Code review | The change of CBZ-129 | One finding, fixed | COMPLETED |
| AUD-006 | 2 January 2027 | Code review | The change of CBZ-088 (6ab9da8) | Two findings, fixed | COMPLETED |
| AUD-007 | 2 January 2027 | Code review | The change of CBZ-090 (not committed yet, on 4ba1610): routes that book, change and charge, offers, commission, and who may see or do it. Not the rest of the payment code | Two findings, one fixed | COMPLETED |
| AUD-008 | 2 January 2027 | Code review | The change of CBZ-089 (not committed yet, on 4ba1610): free times and booking for several services, what the client is shown and sent, the booking form. Not the rest of the site | Two findings, fixed; the second came from CI | COMPLETED |
| AUD-009 | 2 January 2027 | Code review | The change of CBZ-091 (not committed yet, on c712670): saving options, booking, moving and selling them, what is shown and logged, the database update. Not the rest of the payment code or the site | One finding, fixed | COMPLETED |

## Test runs

Newest first. Full runs and runs that closed a task or finding; a result proves only the code it ran on.

| Date | Code | Suite and command | Passed | Failed | Skipped | Notes |
|---|---|---|---|---|---|---|
| 2 January 2027 | CBZ-091 (a1fdf65) | [CI 53272517144](https://github.com/harshawalisundara97/ceylonbellezza.com/actions/runs/53272517144), all jobs | 1140, 17 and 27 | 0 | 0 | |
| 2 January 2027 | CBZ-091, not committed, on c712670 | Backend, `ruff` and `pytest` in four parts at once | 1140 | 0 | 0 | The run before it was stopped: the computer was overloaded and many tests gave errors, whose text was not seen |
| 2 January 2027 | CBZ-091, not committed, on c712670 | Site: `npm run lint`, `build`, `npm test`, `test:e2e` | 17 and 27 | 0 | 0 | Lint: 0 errors, 44 warnings. In the full browser run the new test failed once: it measured a colour that was still changing (34 ms at most). It now waits, and passed alone. Repeated four times, the last was refused by the limit of three bookings for one person |
| 2 January 2027 | c712670 | [CI 53267123085](https://github.com/harshawalisundara97/ceylonbellezza.com/actions/runs/53267123085), all jobs | 1117, 17 and 26 | 0 | 0 | |
| 2 January 2027 | f53dcf1 with AUD-008-F2 fixed | Backend, `ruff` and `pytest` in four parts at once | 1117 | 0 | 0 | The 7 migration tests first failed because of how the parts were given their database, and passed with the normal address |
| 2 January 2027 | f53dcf1 | [CI 53263666057](https://github.com/harshawalisundara97/ceylonbellezza.com/actions/runs/53263666057) | 17 and 26 | Backend job | – | Stopped at `ruff`, before the backend tests: AUD-008-F2. The other four jobs passed |
| 2 January 2027 | CBZ-090 and CBZ-089, not committed, on 4ba1610 | Backend, `pytest` | 1117 | 0 | 0 | In one run of nine minutes |
| 2 January 2027 | CBZ-090 and CBZ-089, not committed, on 4ba1610 | Site: `npm run lint`, `build`, `npm test`, `test:e2e` | 17 and 26 | 0 | 0 | Lint: 0 errors, 44 warnings. A first browser run failed six operator tests, because the key made for it was empty (no `base32` on a Mac). Afterwards the check of AUD-008-F1 was added, and its file passed again |
| 2 January 2027 | CBZ-090, not committed, on 4ba1610 | Backend, `pytest` in four parts | 1112 | 0 | 0 | Afterwards one unused value was removed, and the 250 tests it touches passed again |
| 2 January 2027 | CBZ-090, not committed, on 4ba1610 | Site: `npm run lint`, `build`, `npm test`, `test:e2e` | 17 and 24 | 0 | 0 | Lint: 0 errors, 44 warnings. An earlier run of the offers journey failed once: AUD-007-F2 |
| 2 January 2027 | CBZ-090, not committed, on 4ba1610 | Old and new code on the same 10,000 bookings | – | – | – | Same answers. Overview, a week and clients under 0.05 seconds; a year of bookings about a second, up to three times slower than before |
| 2 January 2027 | CBZ-088 (6ab9da8) | Backend, `pytest` in four parts | 1077 | 0 | 0 | In the full run the speed test failed on a busy computer (AUD-004-F2). It passed alone, and everything the later changes touch was run again |
| 2 January 2027 | CBZ-088 (6ab9da8) | Site, `npm run test:e2e` | 23 | 0 | 0 | The accessibility test of public pages failed in the full run, for the same reason, and then passed three times of three. The site's code did not change, so its lint, build and own tests were not repeated |
| 1 January 2027 | CBZ-129 (c2c3527) | Backend, `pytest` | 1050 | 0 | 0 | The speed test failed in the full run and passed alone (AUD-004-F2) |
| 1 January 2027 | CBZ-129 (c2c3527) | Site: `npm run lint`, `build`, `npm test`, `test:e2e` | 17 and 23 | 0 | 0 | Lint: 0 errors, 44 warnings |
| 1 January 2027 | 28f6123 | [CI 53174524828](https://github.com/harshawalisundara97/ceylonbellezza.com/actions/runs/53174524828), all jobs | 1012, 17 and 22 | 0 | 0 | Both dependency checks clean |
