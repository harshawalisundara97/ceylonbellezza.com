# Task queue

The single list of development work. Order and reasoning: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).
Where work stopped: [PROGRESS.md](PROGRESS.md).

**Rules**
- How tasks are chosen, started and finished: [CLAUDE.md](CLAUDE.md#2-tasks). Statuses: `BACKLOG` (waits for a task it depends on), `READY`
  (can start), `IN_PROGRESS` (one at most), `BLOCKED: reason` (needs the owner or an outside service), `DONE`.
- The order is the build order in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md#build-order-after-the-release), not the order of the rows.
  `python3 scripts/tasks.py next` names the next task. New ideas come in through `/idea`.
- The Task column holds the title, then the description and reason.
- A commit cannot contain its own hash, so the hash is filled in by the next commit. Until then the
  column says `see log`: find it with `git log --grep "CBZ-0NN"`.
- Tests for every task: the full backend suite, `npm run lint`, `npm run build` and `npm test`, plus what the
  Tests column names.
- Every task also needs, where it applies: a test that other salons can't see or change it; its endpoints in the permission
  matrix; an activity log entry for changes; personal data in the copy and erase tools; public text in the language files;
  new pages in the accessibility and smoke tests; a migration tested up and down on data.
- A feature that needs an outside service stays off, and is not shown to salons or clients, until it was tested with the real one.
- A task for an issue also says in its Task column: what happens, what should happen, the evidence, the files, the severity and its audit
  (`AUD-NNN` in [AUDIT_LOG.md](AUDIT_LOG.md)). One that is only suspected starts with "Find out whether".
- One task is one or a few commits that leave `main` ready to release. If it turns out larger, split it and give the rest new IDs.

## Finished before this backlog existed

| ID | Task | Commit |
|---|---|---|
| CBZ-SEC-001 | Remove built-in seed passwords, refuse non-local databases | 4abe421 |
| CBZ-OPS-001 | Tests refuse anything but a marked test database | c9f2f34 |
| CBZ-SEC-002 | Replace python-jose and passlib with PyJWT and bcrypt | 9d68f4d |
| CBZ-SEC-009 | Raw database panel off by default | 291965f |
| CBZ-OPS-002 | Next.js 16 and React 19 | 2450d5e |

The gaps in that older numbering (such as CBZ-SEC-003 to 008) come from a list that is not in this repository.

## Phase 1: Booking reliability and data integrity

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-001 | **Prevent overlapping appointments.** Only an identical start time conflicts today | Critical | Booking | – | A booking holds its stylist for the whole service duration; back-to-back is allowed; cancelled bookings free the slot; two simultaneous requests cannot both succeed; reopening a cancelled booking rechecks the slot | Overlap, adjacent, cancelled, reopen, concurrent requests | DONE | 615b8f2 |
| CBZ-002 | **Save price, duration and a reference on each booking.** Old totals change when a service is edited | Critical | Data integrity | CBZ-001 | Price, duration and end time are stored at booking time; existing bookings are backfilled; every booking has a unique reference the client can read out; console totals use the stored price | Price edit leaves booking unchanged; migration up and down on data | DONE | c2b5cb1 |
| CBZ-003 | **Validate booking input.** Names, phone and email are unchecked; past times are accepted | Critical | Booking | – | Past times, times without a timezone and far-future times are refused; name, phone and email are checked; service price and duration have sane bounds | One test per rule | DONE | 9d8ac71 |
| CBZ-004 | **Link stylists to services.** The table exists but nothing fills it | High | Booking | CBZ-001 | Owners choose who performs each service; a stylist cannot be booked for a service they do not perform; existing teams keep working after migration | Tenant isolation, unlinked stylist refused, migration | DONE | 59f08dd |
| CBZ-005 | **Salon opening hours.** There is no record of when a salon is open | High | Booking | – | Owners set hours per weekday, with validation; clients see them on the salon page | CRUD, validation, isolation | DONE | 59f08dd |
| CBZ-006 | **Respect opening and working hours when booking** | Critical | Booking | CBZ-001, CBZ-004, CBZ-005 | The whole appointment must fit inside opening hours and the stylist's hours in Sri Lankan time; "anyone available" is given a free, qualified stylist or refused | Edges, closed day, no stylist free | DONE | 504914b |
| CBZ-007 | **Free-time lookup for clients** (`GET /salons/{slug}/availability`) | Critical | Booking | CBZ-006 | Returns only times that would be accepted by the booking endpoint; uses the same rules, not a copy | Every returned time can be booked | DONE | 504914b |
| CBZ-008 | **Time picker in the booking form.** Free text date and time today | Critical | Booking UI | CBZ-007 | Clients choose from real free times; clear states for loading, none free and taken meanwhile; keyboard and phone friendly; shows the reference | Browser check on desktop and phone | DONE | dec113d |
| CBZ-009 | **Enforce per-salon feature switches.** They are saved and never read | High | Platform | – | With booking off, the API refuses bookings and the page hides the form; same for gallery and contact | One test per switch | DONE | dec113d |
| CBZ-010 | **Sri Lankan day boundaries.** The bookings list filters by UTC day | High | Booking | – | "Today" and date filters mean the day in Asia/Colombo, whatever the server or browser timezone | 00:30 and 23:30 local time | DONE | c988b69 |
| CBZ-011 | **Database-level overlap constraint** as a second safety net | Medium | Data integrity | CBZ-001, CBZ-031 | A Postgres exclusion constraint rejects overlaps; needs existing overlaps cleaned first | Migration on clean and dirty data | BACKLOG | |

## Phase 2: Notifications and customer self-service

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-012 | **Email foundation.** Shared sender, templates, escaping, logged failures, configurable sender address | High | Email | – | Failures are logged without personal data; sender comes from settings; user text is escaped | Fake sender; escaping; failure path | DONE | 7e57b9b |
| CBZ-013 | **Booking emails to client and salon** (request received, confirmed, cancelled) | High | Email | CBZ-002, CBZ-012 | Each event sends once; a mail failure never loses a booking | One per event, failure path | DONE | 7e57b9b |
| CBZ-014 | **Secure booking lookup.** Client opens a booking from a private link | High | Self-service | CBZ-002 | An unguessable token is needed; the reference alone reveals nothing | Wrong token, enumeration | DONE | da547dd |
| CBZ-015 | **Client cancellation** | High | Self-service | CBZ-014 | Cancel from the private link until the start time; salon is told; slot is freed | Late, repeated, wrong token | DONE | da547dd |
| CBZ-016 | **Client rescheduling** | High | Self-service | CBZ-007, CBZ-014 | Picks a new free time with the same rules; the old slot is freed in the same step | Taken slot keeps the old booking | DONE | da547dd |
| CBZ-017 | **Password reset for owners and operators** | High | Accounts | CBZ-012 | Single-use, expiring link; same answer whether or not the email exists; old sessions end | Expiry, reuse, unknown email | DONE | 1cd94d3 |
| CBZ-018 | **Change password, and force it after a temporary one** | High | Accounts | – | Owner changes it in the console; a temporary password only allows changing it | Wrong current password, forced change | DONE | 1cd94d3 |
| CBZ-019 | **Verified sending domain** | High | Email | CBZ-012 | Mail arrives from the salon marketplace's own domain | Real test email | BLOCKED: needs a domain and DNS access | |
| CBZ-020 | **Appointment reminders** | Medium | Email | CBZ-013, CBZ-019, CBZ-070 | Sent once, a day before; skipped if cancelled | Double run sends once | BLOCKED: built and tested; real delivery needs the domain of CBZ-019 | |

## Phase 3: Security and production launch readiness

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-021 | **Block suspended salons' owners** | Critical | Security | – | Sign-in is refused and existing sessions stop working at once | Login, live token, reactivation | DONE | b56e838 |
| CBZ-022 | **Shared rate limiting** for sign-in, bookings, partner form and chat. Today's chat limiter lives in one server's memory | Critical | Security | – | Limits hold across server instances; counted by the real client address | Limit, reset, spoofed header | DONE | d0e2837 |
| CBZ-023 | **Safer sessions.** 30-minute token in browser storage, no renewal | High | Security | CBZ-017 | Sessions can be ended by the server; renewal without re-login | Revoked, expired | DONE | 1cd94d3 |
| CBZ-024 | **Audit log** for operator and owner actions | High | Security | – | Who, what and when for sensitive changes; not editable in the app | One per action | DONE | 8347074 |
| CBZ-025 | **Validate remaining input**: partner requests, salon details, status values, content keys, image links | High | Security | – | Bad values give a clear 422, never a server error | One per field | DONE | 4762b01 |
| CBZ-026 | **Approve partner requests in one transaction** | Medium | Data integrity | – | A failure leaves neither a salon nor a changed request | Forced failure | DONE | 4762b01 |
| CBZ-027 | **Security headers** on site and API | Medium | Security | – | CSP, frame, referrer and content-type headers present; site still works | Header test, browser check | DONE | b0f2012 |
| CBZ-028 | **Dependency review in CI** | High | Security | – | Python and npm audits run on each push; known issues fixed or recorded | CI run | DONE | c92071b |
| CBZ-029 | **Privacy policy and terms** | High | Legal | – | Linked from footer and forms; consent wording at booking | Links | BLOCKED: needs business details and approval of the text | |
| CBZ-030 | **Error monitoring and structured logs** | High | Operations | – | Unhandled errors are recorded with a request ID and no personal data; an external service is alerted | Forced error | DONE | b0f2012 |
| CBZ-031 | **Remove demo salons from the live site** | Critical | Launch | CBZ-070 | No fictional salons are public | Live check | BLOCKED: deletes production data, needs approval | |
| CBZ-032 | **Change passwords that were once built into the seed script** | Critical | Security | – | Old demo passwords do not work on the live site | Live check by the owner | BLOCKED: needs the owner and production access | |
| CBZ-033 | **Automatic deployment with a safe migration step** | Critical | Operations | CBZ-070 | A push to `main` deploys both projects after CI passes; migrations run before new code | A real release | BLOCKED: needs Vercel and database access | |
| CBZ-034 | **Deployment, backup and recovery guide** | High | Operations | – | Steps for release, rollback, migration and restore | Followed once | DONE | 8969ccd |
| CBZ-035 | **End-to-end booking test in CI** | High | Quality | CBZ-008 | A browser books a time and the owner confirms it | CI run | DONE | edeaeec |
| CBZ-036 | **Own domain** | High | Launch | – | Site and API on the business domain with HTTPS | Live check | BLOCKED: needs a domain | |

## Phase 4: Salon owner management tools

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-037 | **Add phone and walk-in bookings** | High | Console | CBZ-006 | Owner books in the console with the same overlap rules; email is optional | Overlap, isolation | DONE | efef75d |
| CBZ-038 | **Move or reassign a booking** | High | Console | CBZ-006 | New time or stylist checked; client is told | Conflict keeps the original | DONE | efef75d |
| CBZ-039 | **No-show status and allowed status changes** | Medium | Console | – | Only sensible changes are allowed; no-shows are excluded from revenue | Each transition | DONE | efef75d |
| CBZ-040 | **Time off, breaks and holidays** | High | Console | CBZ-006 | Blocked time cannot be booked, per stylist or whole salon | Partial day, whole day | DONE | 043295e |
| CBZ-041 | **Edit salon profile**: name, address, phone, cover photo | High | Console | – | Changes appear on the public page; the web address stays stable | Isolation, validation | DONE | 043295e |
| CBZ-042 | **Photo upload** | High | Console | – | Upload from a phone; type and size checked | Bad type, too large | BLOCKED: needs a storage service | |
| CBZ-043 | **Week view in the calendar** | Medium | Console | – | Seven days by stylist | Browser check | DONE | 1503ccd |
| CBZ-044 | **Several sign-ins per salon with roles** | High | Accounts | CBZ-017 | Owner, manager and stylist permissions enforced by the API | Permission matrix | DONE | 1503ccd |
| CBZ-045 | **Archive services and stylists** that have bookings | Medium | Console | CBZ-002 | Hidden from clients, history kept | Archived not bookable | DONE | 043295e |

## Phase 5: Customer discovery and marketplace

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-046 | **Search by service.** Only salon names match today | High | Search | – | "Haircut" finds salons offering it; server-side with paging | Match, no match, paging | DONE | 6cef2fe |
| CBZ-047 | **Nearby search** by distance | Medium | Search | CBZ-046 | Sorted by distance when the visitor shares a location | Distance order | DONE | 6cef2fe |
| CBZ-048 | **Search by free date** | Medium | Search | CBZ-007, CBZ-046 | Shows salons with a free time that day | Fully booked excluded | DONE | 6cef2fe |
| CBZ-049 | **Reviews from completed visits** | High | Trust | CBZ-014 | Only a client with a completed booking can review, once; operator can hide abuse | Eligibility, duplicate | DONE | 0a1c805 |
| CBZ-050 | **Search engine basics**: sitemap, robots, social images, salon structured data | High | SEO | – | Every active salon is listed; suspended ones are not | Output tests | DONE | 0a1c805 |
| CBZ-051 | **Client accounts, history and favourites** | Medium | Accounts | CBZ-023 | Sign-in by email link; past guest bookings appear only for a proven email | Ownership | DONE | 9b3eca5 |
| CBZ-052 | **Accessibility pass** | High | Quality | CBZ-008 | Main journeys work by keyboard and screen reader; contrast meets AA | Automated and manual | BLOCKED: built and checked automatically; a person must listen with a screen reader | |

## Phase 6: Payments and POS

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-053 | **Record payment at the salon** and issue receipts | High | POS | CBZ-002 | Amount, method, discount and refund are stored; totals always balance | Rounding, refund | DONE | d21a458 |
| CBZ-054 | **Online deposits**. Kept as the first real online payment. Rules, holding a time and settling are now separate tasks in phase 16 | High | Payments | CBZ-053, CBZ-120 | Signed provider callbacks, no double charge, refunds | Provider sandbox | BLOCKED: needs a merchant account (e.g. PayHere) | |
| CBZ-055 | **Product sales and stock** | Low | POS | CBZ-053 | Sales lower stock; low-stock list | Concurrent sale | DONE | 076e419 |

## Phase 7: Salon business management

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-056 | **Client records**: notes, history, merge duplicates | Medium | CRM | CBZ-002 | One record per client per salon; no sharing between salons | Isolation, merge | DONE | fc4d1e3 |
| CBZ-057 | **Expenses and cash flow** | Medium | Finance | CBZ-053 | Income less expenses per period | Totals | DONE | 466e3a9 |
| CBZ-058 | **Stylist commission** | Medium | Finance | CBZ-053 | Rates per stylist or service; past periods stay fixed | Rate change | DONE | 466e3a9 |
| CBZ-059 | **Promotions and packages** | Low | Marketing | CBZ-053 | Limits and dates enforced on the server | Expired, overused | DONE | 4a4a7ff |

## Phase 8: Reporting and analytics

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-060 | **Owner reports**: revenue, services, stylists, no-shows, with export | High | Reports | CBZ-002, CBZ-039 | Calculated by the API in Sri Lankan days | Known data set | DONE | b91c483 |
| CBZ-061 | **Operator reports**: active salons, bookings, growth | Medium | Reports | CBZ-060 | Totals only, no client details | Known data set | DONE | f46d25e |
| CBZ-062 | **Server-side paging** for bookings and clients. The console loads whole ranges and calculates in the browser | Medium | Performance | CBZ-056 | Stays quick with 10,000 bookings | Timed test | DONE | b91c483 |

## Phase 9: Sinhala, Tamil and English

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-063 | **Language support in the site** and a language switch | High | Languages | CBZ-008 | Text comes from language files; missing keys fail the tests | Key parity | DONE | b02b4ef |
| CBZ-064 | **Sinhala and Tamil text** for public pages and emails | High | Languages | CBZ-013, CBZ-063 | Reviewed by fluent speakers | Reviewer sign-off | BLOCKED: needs reviewers | |

## Phase 10: SaaS subscriptions and scaling

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-065 | **Plans and limits** per salon. The rules are CBZ-107, which needs no prices. This task is the real plans and prices | High | Billing | CBZ-009 | Limits enforced by the API | Over the limit | BLOCKED: needs pricing decisions | |
| CBZ-066 | **Subscription billing**. Card billing only. Invoices by bank transfer come first in CBZ-109 | Medium | Billing | CBZ-054, CBZ-065, CBZ-109 | Invoices, failed payment handling, grace period | Provider sandbox | BACKLOG | |
| CBZ-067 | **SMS messages** through a real provider. WhatsApp, once part of this task, is CBZ-118; consent, limits and choice of channel are in phase 15 | High | Messaging | CBZ-013, CBZ-115, CBZ-116 | Consent and cost limits per salon | Provider sandbox | BLOCKED: needs a provider account | |
| CBZ-068 | **Load test and indexes** | Medium | Performance | CBZ-046 | Target response times met at agreed volume | Load script | DONE | aa13a9e |
| CBZ-069 | **Data export and deletion** for clients and salons | High | Privacy | CBZ-056 | Export and erase on request, with an audit record | Nothing personal left | DONE | 50868ae |

## Phase 11: Release and reliability after launch

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-070 | **First release of phases 1 to 10.** The live site still runs 291965f and 492be56 | Critical | Launch | – | Backup taken and read back; database, API and site updated in that order; live commits recorded in PROGRESS.md; a rollback was not needed or worked | Steps and checks in docs/RELEASE.md | BLOCKED: needs the live database address, Vercel access and the owner's go-ahead | |
| CBZ-071 | **Readiness check.** `/health` answers ok even when the database is down or behind the code | High | Operations | – | `/health/ready` answers 200 only when the database answers and is at the revision the code expects, otherwise 503; it shows the commit but no addresses or secrets; a read-only script checks it with the public pages after a release | Database down, older revision, no secrets in the answer; script against a local server | DONE | 2f020c0 |
| CBZ-072 | **Database connections on short-lived servers.** The engine uses default settings | High | Reliability | – | Dropped connections are replaced without an error; connections per server are limited; a query and a wait for a lock have a time limit that gives a clear 503 | Closed connection, slow query, lock held by another request | DONE | see log |
| CBZ-073 | **Message queue with retries.** An email is tried once, during the request, and lost if it fails | High | Reliability | – | Messages are saved in the same commit as the change; each is sent once; failures are retried with growing waits, then marked failed; visitors no longer wait for the email service; content is deleted after sending | Failure then success, two workers at once, crash after sending, nothing personal in logs | DONE | see log |
| CBZ-074 | **Notice when scheduled work stops** | High | Operations | – | Each job records its last good run; the operator is emailed once when one is overdue; the platform console shows the last runs | Late, failed and recovered job | DONE | see log |
| CBZ-075 | **Daily backups with a monthly restore test** | Critical | Operations | CBZ-070 | Backups are made daily, kept encrypted outside the main provider for an agreed time, and one is restored and counted each month | Restore into an empty database | BLOCKED: needs the database provider's plan and a storage account | |
| CBZ-076 | **Test copy of the live setup** with made-up data | High | Operations | CBZ-070 | A separate site, API and database; no real client data; a release goes there first | Release steps followed there | BLOCKED: needs a second database and Vercel settings | |
| CBZ-077 | **Outside monitoring** of site and API | High | Operations | CBZ-071 | An outside service checks every few minutes and tells the owner within ten | Forced failure on the test copy | BLOCKED: needs a monitoring account | |
| CBZ-078 | **Two-step sign-in for operators.** One password opens every salon | Critical | Security | – | An authenticator code is needed after the password; single-use recovery codes; a code works once; attempts are limited; turning it on or off is logged | Wrong, reused and expired code, recovery code, no way around it with an older session | DONE | see log |
| CBZ-079 | **Two-step sign-in for salon staff** (optional; an owner can require it) | Medium | Security | CBZ-078 | Same rules as for operators; an owner can require it for owners and managers; an operator can reset it with a logged reason | Required but not set up, reset, permission matrix | READY | |
| CBZ-080 | **Invitation links instead of emailed passwords.** New owners get a working password by email | High | Security | – | Owners, managers and stylists choose their password from a single-use link that expires; it can be sent again; no password is sent by email | Reuse, expiry, sent again, unknown link | DONE | see log |
| CBZ-081 | **Limit what the chat assistant reads and costs.** Every message sends all salons and services | High | Reliability | – | Only salons matching the question are sent, up to a fixed size; a daily limit for the whole site; past it the assistant says so and search still works | 300 salons stay under the size, daily limit, nothing from suspended salons | DONE | see log |
| CBZ-082 | **Stop false bookings.** Only 20 an hour per network address are limited today | High | Security | – | A phone number or email can hold a limited number of unconfirmed bookings per salon and overall; the salon's own entries are not limited; the message says what to do | At the limit, freed after an answer, other formats of the same phone number | DONE | see log |
| CBZ-083 | **Delete personal data that is no longer needed** | Medium | Privacy | CBZ-029, CBZ-074 | Old partner requests, sent messages and contact details of long-past visits are erased after the periods in the privacy policy; totals do not change | Just before and after each period, totals equal | BACKLOG | |

## Phase 12: Booking for real salon days

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-084 | **Booking rules per salon.** Notice, how far ahead, and late cancelling are fixed for everyone | High | Booking | – | Owners set the shortest notice, how far ahead and the last time to cancel or move online; free times and booking use the same rules; clients see them before booking; today's behaviour is the default | Each edge, every offered time can be booked, existing salons unchanged | DONE | see log |
| CBZ-085 | **Automatic confirmation** as a choice per salon | High | Booking | – | When on, an online booking is confirmed at once with one email to each side; a moved booking follows the same choice | On, off, moved booking, no double emails | DONE | see log |
| CBZ-086 | **New booking requests show in the console** without reloading | High | Console | – | A count and a notice appear within a minute on any console page; a stylist only sees their own | Count after a new booking, roles, browser test | DONE | see log |
| CBZ-087 | **Time to clean up after a service** | Medium | Booking | – | Optional minutes per service block the stylist but are not shown as service time; old bookings keep their length | Next free time, changed setting, walk-in | READY | |
| CBZ-088 | **Several services in one visit: rules and storage** | High | Booking | – | A visit holds ordered services, each with its own price, length and stylist, that fit together or are refused; every old booking becomes a visit with one service; totals and commission do not change | Partly taken time, two at once, migration up and down on data, reports equal before and after | DONE | see log |
| CBZ-089 | **Several services in one visit: booking page** | High | Booking UI | CBZ-088 | A client picks up to five services and sees the total time and price; private link, emails, calendar and the copy of personal data show them all | Browser test on phone size and by keyboard. Review: AUD-008 | DONE | see log |
| CBZ-090 | **Several services in one visit: console and payment** | High | Console | CBZ-088 | The salon adds or removes a service on the day; the receipt has a line for each; commission goes to each stylist; promotions and packages look at every service; bookings file, client history and a stylist's client totals count each part | Service removed, two stylists, refund | DONE | see log |
| CBZ-091 | **Price options for a service**, such as hair length | High | Booking | – | A service can have named options with their own price and length; clients see "from"; the booking keeps what was chosen | Free times by option, archived option, old bookings | DONE | see log |
| CBZ-092 | **Waiting list: joining** | Medium | Booking | – | A client asks for a service and days when none is free; the salon sees and removes entries; entries end by themselves | Duplicate, expiry, isolation, erased with the client | READY | |
| CBZ-093 | **Waiting list: offering a freed time** | Medium | Booking | CBZ-073, CBZ-092 | When a time becomes free, waiting clients are told in order; the first to book gets it; nobody is told twice | Two clients at once, cancelled again, past day | BACKLOG | |
| CBZ-094 | **Repeat visits** every few weeks, entered by the salon | Medium | Console | – | Up to 12 visits are made in one step; taken times are listed and skipped; one or all later visits can be cancelled | Conflict in the middle, holiday, cancel the rest | READY | |
| CBZ-095 | **Add a visit to the phone's calendar** | Low | Self-service | – | The private link and email give a calendar file with time, place and reference, and no phone number or email | File read by a calendar parser, time zone | READY | |
| CBZ-096 | **Rooms and equipment**, such as one facial bed | Low | Booking | CBZ-088 | A service can need a room type; visits never use more rooms than there are | Last room, two at once | READY | |

## Phase 13: Getting salons started and found

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-097 | **Tell the operator about a new partner request.** Nobody is told today | High | Growth | – | The operator gets one email for each request and the applicant gets an acknowledgement; a mail failure never loses the request | Sent once, failure, text escaped | DONE | see log |
| CBZ-098 | **Setup checklist.** A salon without hours silently takes no bookings | High | Growth | – | The console lists what is missing for online booking (profile, hours, services, team) with a link to each, worked out from real data; the operator sees which salons are stuck | Each missing step, finished salon, roles | DONE | see log |
| CBZ-099 | **Starting list of services** by salon type | Medium | Growth | – | An owner picks from common services and enters their own prices; nothing is published without a price | Nothing added twice, isolation | READY | |
| CBZ-100 | **Bring clients and services from a spreadsheet** | High | Growth | – | A CSV is checked first, showing each problem by row; saving is all or nothing; the same file twice adds nothing; imported clients have no marketing consent | Bad rows, Sinhala and Tamil names, repeat, 5,000 rows | DONE | see log |
| CBZ-101 | **Booking link kit**: QR code, poster and short link for Facebook, Instagram and WhatsApp | High | Growth | – | The code opens the salon's page; the poster prints on A4; opening it is counted by source without personal data | Code decodes to the right address, print view | DONE | see log |
| CBZ-102 | **Where bookings come from** | Medium | Growth | – | Each online booking keeps a source (search, direct link, QR, social); owners and operators see totals | Each source, unknown source, no personal data | READY | |
| CBZ-103 | **Salon replies to a review, and can report it** | Medium | Trust | – | One public reply, which the salon can edit; a report goes to the operator; the salon still cannot remove a review | Permission matrix, hidden review hides its reply | READY | |
| CBZ-104 | **City and service pages** for search engines, such as "bridal in Kandy" | Medium | SEO | – | Pages list real salons only; none exist without a match; they are in the sitemap | Empty combination is 404, suspended salons | READY | |
| CBZ-105 | **Support view for operators** | Medium | Platform | CBZ-078 | An operator opens a salon's console read-only with a reason and for a limited time; the owner can see it in the salon's log; nothing can be changed | Every write is refused, expiry, log entry | READY | |
| CBZ-106 | **Help pages for owners** covering a first day | Medium | Growth | CBZ-098 | Short pages for setup, a day's work, payments and offers, linked from the matching console page | Links work, accessibility check | READY | |

## Phase 14: Salon subscriptions

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-107 | **Plan and limit rules in the API** | High | Billing | CBZ-009 | A plan has features and limits (team, sign-ins, messages) stored as data; the API enforces them; going over never hides or deletes existing data; every current salon keeps everything | At and over each limit, downgrade, two requests at once | READY | |
| CBZ-108 | **Trials and the state of a subscription** | High | Billing | CBZ-074, CBZ-107 | Trial, active, overdue and ended follow set rules by date; owners are warned before each change; only an operator can extend, with a log entry | Each change of state on its day, repeated job | BACKLOG | |
| CBZ-109 | **Subscription invoices paid by bank transfer**, so billing can start without a card provider | High | Billing | CBZ-065, CBZ-073, CBZ-108 | Numbered invoices never change; the operator records a payment; the owner sees and prints invoices; a mistake is fixed with a credit note | Numbers without gaps, part payment, credit note, isolation | BACKLOG | |
| CBZ-110 | **What happens when a salon does not pay** | High | Billing | CBZ-109 | After the grace period new online bookings stop, but the salon can still see, export and finish existing ones; paying brings everything back at once | Before, during and after grace; coming visits kept | BACKLOG | |
| CBZ-111 | **Salons sign up by themselves** | Medium | Growth | CBZ-029, CBZ-080, CBZ-082, CBZ-098, CBZ-108 | An owner proves the email, creates the salon and starts a trial; it is public only after an operator's check | Unproven email, taken address, limits, not public before approval | BACKLOG | |
| CBZ-112 | **Plan page in the console** | Medium | Billing | CBZ-109 | The owner sees plan, use, limits and invoices, and asks for another plan; managers and stylists do not | Permission matrix, browser test | BACKLOG | |

## Phase 15: SMS, WhatsApp and message choices

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-113 | **One form for phone numbers** | High | Messaging | – | Sri Lankan and foreign numbers are saved in one international form next to what was typed; old bookings and clients are converted; numbers that cannot be read are listed, not guessed | Common formats, migration on data, client matching unchanged | READY | |
| CBZ-114 | **Message choices and stop** | High | Messaging | – | Visit messages and marketing are separate; marketing is off until chosen, with date and wording kept; one link or reply stops it for that salon | Default off, stop, merge of clients, erased with the client | READY | |
| CBZ-115 | **Choose the channel for each message** | High | Messaging | CBZ-073, CBZ-113, CBZ-114 | One message goes by SMS or email as the salon and client chose, with one fallback; texts exist for each event; the site offers SMS only when a provider is set up | Fallback, no number, no provider, sent once | BACKLOG | |
| CBZ-116 | **Message limits and cost per salon** | High | Messaging | CBZ-107, CBZ-115 | Parts are counted correctly for Sinhala and Tamil; a salon cannot pass its monthly limit; the owner sees use and is warned at 80%; reminders go before marketing | Part lengths, last message taken twice at once, new month | BACKLOG | |
| CBZ-117 | **Delivery results** | Medium | Messaging | CBZ-067 | Signed provider reports mark messages delivered or failed; a number that keeps failing is shown to the salon | False signature, repeated and late report | BLOCKED: needs the provider account of CBZ-067 | |
| CBZ-118 | **WhatsApp messages** | Medium | Messaging | CBZ-115, CBZ-116 | Approved templates for booking events; only to clients who chose WhatsApp; replies point to the salon's phone | Provider sandbox, template refused, falls back | BLOCKED: needs a verified WhatsApp business account and approved templates | |
| CBZ-119 | **Book online without an email address** | High | Booking | CBZ-067, CBZ-115 | A client can give only a phone number, proved by a code; the private link arrives by SMS | Wrong, expired and too many codes; no message costs from abuse | BACKLOG | |

## Phase 16: Online payments

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-120 | **Decide who receives online payments**: each salon's own merchant account or the platform's | High | Payments | – | A written decision with fees, refunds, payouts and what a lawyer or the provider says is allowed | Owner sign-off | BLOCKED: needs the owner's decision and advice from a payment provider | |
| CBZ-121 | **Deposit rules** | High | Payments | CBZ-054, CBZ-084 | An owner sets an amount or share per service, and what happens on late cancelling and no-shows; clients agree before paying; each booking keeps its rules | Rounding, rule changed later, free service | BACKLOG | |
| CBZ-122 | **Hold a time while the client pays** | High | Payments | CBZ-054 | An unpaid time is held for a few minutes, then freed; a payment arriving late is refunded or gets the time if still free, never lost | Late and repeated callback, two clients at once | BACKLOG | |
| CBZ-123 | **Deposits on the receipt** | High | Payments | CBZ-121, CBZ-122 | A deposit is taken off the final payment; cancelling refunds or keeps it by the rules; cash flow counts it on the day it moved | Kept, refunded, more than the final price | BACKLOG | |
| CBZ-124 | **Payment link** for a balance | Low | Payments | CBZ-054, CBZ-127 | The salon sends a link for an exact amount; it works once and marks the receipt | Paid twice, changed amount, expired | BACKLOG | |
| CBZ-125 | **Match provider payouts with receipts** | Medium | Payments | CBZ-054 | A provider report is matched to payments with fees shown; differences are listed | Missing, extra and refunded payment | BACKLOG | |

## Phase 17: Selling at the counter and gift cards

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-126 | **Sell a service without a booking**, with a stylist for each line | High | POS | – | A walk-in is paid in one step; each service line has its stylist and commission; reports count the visit once | Two stylists, refund, report totals | DONE | see log |
| CBZ-127 | **Part payment and money owed** | High | POS | – | A sale can be left partly paid for a known client; later payments are added; owed amounts are listed by age; commission rules are stated and tested | Overpaid, refund of a part-paid sale, two payments at once | DONE | see log |
| CBZ-128 | **Open and close the cash drawer** | High | POS | – | Opening cash, money in and out, expected and counted cash, and the difference with a reason; a closed day does not change | Refund in cash, second close, sale after closing | DONE | see log |
| CBZ-129 | **Tax on receipts** for registered salons | High | POS | – | Off by default; an owner enters registration number and rate; prices include tax; receipts and an export show it; old receipts never change | Rounding, rate change, discount, refund | DONE | see log |
| CBZ-130 | **Accountant checks the tax receipts and export** | High | POS | CBZ-129 | An accountant confirms wording, rounding and export meet current Sri Lankan rules; corrections made | Written sign-off | BLOCKED: needs an accountant | |
| CBZ-131 | **Tips** per stylist | Medium | POS | – | Tips are kept apart from sales and commission and shown per stylist and method | Tip on card, refund leaves the tip, totals | READY | |
| CBZ-132 | **Refund single items** | Medium | POS | – | Chosen lines are refunded with their share of the discount and commission; products can go back into stock | Rounding over several refunds, never more than paid | READY | |
| CBZ-133 | **Receipts for small printers and sharing** | Medium | POS | – | Prints on 58 and 80 mm paper; a private link can be shared by WhatsApp from the salon's phone; the link shows no contact details | Print layout, wrong link | READY | |
| CBZ-134 | **Gift cards: selling and balance** | High | Gift cards | – | A card has an unguessable code, value and last day; every change of balance is a line that cannot be edited; selling counts as money owed, not as earned | Refunded sale, guessed codes are limited, isolation | READY | |
| CBZ-135 | **Gift cards: paying** | High | Gift cards | CBZ-134 | Pays all or part of a sale with other methods; the balance never goes below zero; a refund goes back to the card | Two uses at once, expired, refund | BACKLOG | |
| CBZ-136 | **Gift cards: what is still owed** | Medium | Gift cards | CBZ-135 | Unused value on any day, and expired cards, match the lines | Known data set | BACKLOG | |
| CBZ-137 | **Gift cards: buying online** | Low | Gift cards | CBZ-122, CBZ-135 | Paid online and emailed to the receiver on a chosen day; made once for one payment | Repeated callback, refund, wrong email | BACKLOG | |

## Phase 18: Stock

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-138 | **History of stock changes.** Reasons are only in the operator's log today | High | Stock | – | Every sale, refund and correction is a line with reason and person; stock always equals the sum; today's stock becomes the first line | Migration on data, sale and correction at once | READY | |
| CBZ-139 | **Cost price and stock value** | High | Stock | CBZ-138 | Owners enter cost; average cost follows deliveries; each sale keeps its cost; stylists never see it | Average after two deliveries, old sales unchanged | BACKLOG | |
| CBZ-140 | **Suppliers and orders** | Medium | Stock | CBZ-139 | An order is sent, received in parts and closed; receiving adds stock once and can add the expense | Part delivery, received twice, cancelled | BACKLOG | |
| CBZ-141 | **Stock count** | Medium | Stock | CBZ-138 | A count can be saved and finished; differences become lines with a reason; sales during the count are handled | Sale during a count, finished twice | BACKLOG | |
| CBZ-142 | **Barcodes and product codes** | Medium | Stock | – | Codes are unique within a salon; a scanner or phone camera finds the product when selling and counting | Duplicate, unknown code, browser test with typed scan | READY | |
| CBZ-143 | **Low-stock email** with a suggested order | Low | Stock | CBZ-073, CBZ-074 | At most one a day, only when something newly ran low | Repeat run, nothing low, archived product | READY | |
| CBZ-144 | **Products used in services**, such as colour | Medium | Stock | CBZ-138 | A service lists what it uses, in units such as ml; completing a visit takes it once; the salon can correct it | Reopened visit, too little stock, unit change | BACKLOG | |

## Phase 19: Team, commission and payroll

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-145 | **Private team details**: phone, start day, job, emergency contact | Medium | Team | – | Only owners and managers see them; a stylist sees their own; never public; erased on request | Permission matrix, public pages, export and erase | READY | |
| CBZ-146 | **Leave requests** | High | Team | – | A stylist asks; a manager answers; approved leave blocks booking through time off; visits in the way are listed first; days left are counted | Overlap, half day, taken back, isolation | READY | |
| CBZ-147 | **Shifts for certain dates.** Only one weekly pattern exists | High | Team | – | A week can differ from the usual pattern and be copied; free times follow it at once | Different week, no shift, existing booking outside | READY | |
| CBZ-148 | **Attendance** | Medium | Team | CBZ-145 | Clock in and out; a manager corrects with a reason; late and missing entries are listed | Clocked twice, forgotten, past midnight | BACKLOG | |
| CBZ-149 | **More commission rules**: products, steps by target, shared services | High | Commission | – | Rates for products, higher rates after a monthly target, and a share for an assistant; the past never changes | At the target, refund below the target, shares add up | READY | |
| CBZ-150 | **Commission statements and payment** | High | Commission | – | An owner closes a period into a statement that never changes; later refunds go to the next one; paying it can add the expense; each stylist sees only their own | Refund after closing, closed twice, permission matrix | READY | |
| CBZ-151 | **Payroll: how each person is paid** | Medium | Payroll | CBZ-145 | Monthly, daily or hourly pay, allowances and advances with start days; owners only | Change in mid-month, permission matrix | BACKLOG | |
| CBZ-152 | **Payroll: monthly calculation** | Medium | Payroll | CBZ-146, CBZ-148, CBZ-150, CBZ-151 | Pay, commission, leave without pay, advances and EPF/ETF with rates kept as dated settings; a draft shows each step; approved runs never change | Worked examples, rounding, rate change, joined mid-month | BACKLOG | |
| CBZ-153 | **Accountant checks the payroll calculation** | Medium | Payroll | CBZ-152 | Worked examples match an accountant's; rates and rules are current; payroll stays off for salons until then | Written sign-off | BLOCKED: needs an accountant | |
| CBZ-154 | **Payroll: payslips and export** | Medium | Payroll | CBZ-153 | A payslip for each person and a bank and EPF/ETF list; paying adds one wages expense | Totals equal the run, own payslip only | BACKLOG | |

## Phase 20: Clients, loyalty and memberships

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-155 | **More about a client**: birthday, tags, preferred stylist, allergies | High | CRM | – | Allergies show clearly before a visit; health notes need the client's agreement; everything is in the copy and erase tools | Merge, erase, roles, isolation | READY | |
| CBZ-156 | **Notes for each visit**, such as the colour formula | High | CRM | – | The stylist writes notes on their visit; the next stylist sees them; clients never do | Permission matrix, copy and erase | READY | |
| CBZ-157 | **Before and after photos** | Low | CRM | CBZ-042, CBZ-156 | Private unless the client agrees to show one; deleted with the client | Direct link refused, erase | BACKLOG | |
| CBZ-158 | **Deal with repeated no-shows** | High | CRM | – | The salon sees no-shows when confirming; it can stop online booking for a client with a reason; the client gets a neutral message | Merged client, other salons unaffected, undone | READY | |
| CBZ-159 | **Client groups**: new, regular, not seen lately, birthday | Medium | CRM | CBZ-155 | Groups come from real visits with set rules; counts match the list; stays quick with 10,000 clients | Known data set, timed test | BACKLOG | |
| CBZ-160 | **Email to a client group** | Medium | Marketing | CBZ-019, CBZ-073, CBZ-114, CBZ-159 | Goes only to those who agreed; preview and count first; a stop link in each; one per client a day; results are counted | No consent, stopped midway, sent twice, limit | BACKLOG | |
| CBZ-161 | **Automatic messages**: thanks, review request, birthday, time to come back | Medium | Marketing | CBZ-074, CBZ-160 | Each can be switched on; never twice for one reason; never when a visit is already booked | Repeat run, new booking, no consent | BACKLOG | |
| CBZ-162 | **Loyalty: earning points** | High | Loyalty | – | An owner sets the rule; points come from paid sales as lines that cannot be edited; refunds take them back; rule changes affect only new sales | Refund, merge, migration, isolation | READY | |
| CBZ-163 | **Loyalty: using points** | High | Loyalty | CBZ-162 | Points pay part of a sale by a set value; never below zero; expiry is told before it happens | Two uses at once, refund, expired | BACKLOG | |
| CBZ-164 | **Loyalty: clients see their points and packages** | Medium | Loyalty | CBZ-162 | Shown in the client's account, only for a proven address | Ownership, erased salon | BACKLOG | |
| CBZ-165 | **Memberships: plans and members** | Medium | Memberships | – | Monthly price with included visits or a discount; the terms sold never change; join, pause and end by date | Pause, end, changed plan, isolation | READY | |
| CBZ-166 | **Memberships: using them when paying** | Medium | Memberships | CBZ-165 | Included visits and discount apply by the server; not used visits follow the stated rule; commission rule stated and tested | Last visit used at once, paused, with other offers | BACKLOG | |
| CBZ-167 | **Memberships: renewal** | Medium | Memberships | CBZ-073, CBZ-074, CBZ-165 | Renewal is due on the right day, with a reminder; the salon records payment; unpaid ones stop after the grace days | 31 January, late payment, repeat run | BACKLOG | |
| CBZ-168 | **Memberships: automatic card renewal** | Low | Memberships | CBZ-066, CBZ-167 | A card saved at the provider is charged once each period after the client agreed; failure falls back to paying at the salon | Provider sandbox, repeated callback, cancelled | BACKLOG | |

## Phase 21: Analytics

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-169 | **How full the salon is**: booked against working hours, by stylist, day and hour | High | Reports | – | Uses the same working hours as booking; time off is not counted as free | Known data set, split shift, holiday | READY | |
| CBZ-170 | **Clients who return** | High | Reports | – | Share of new and regular clients back within 30, 60 and 90 days, by stylist and service | Known data set, merged clients, too recent to tell | READY | |
| CBZ-171 | **Profit by month** | Medium | Reports | CBZ-129, CBZ-139 | Sales less product cost, commission and expenses; gift cards and packages counted when used; matches cash flow with a shown difference | Known data set, refund in a later month | BACKLOG | |
| CBZ-172 | **Product sales report** | Low | Reports | CBZ-139 | Best and slowest products, margin and days of stock left | Known data set, archived product | BACKLOG | |
| CBZ-173 | **Weekly summary by email** for owners | Medium | Reports | CBZ-073, CBZ-074 | Same figures as the console; can be switched off; no client names | Equal to the report, empty week, repeat run | READY | |
| CBZ-174 | **From visit to booking on the public site** | Medium | Reports | – | Counts steps (salon page, time shown, form, booked) without cookies or personal data | Each step once, robots left out | READY | |
| CBZ-175 | **Business figures for the operator**: monthly income, trials won, salons lost | Medium | Reports | CBZ-109 | Calculated from invoices and subscription states | Known data set, credit note | BACKLOG | |

## Phase 22: Full Sinhala and Tamil support

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-176 | **Messages from the API in the visitor's language.** They are English only | High | Languages | CBZ-063 | Errors shown to clients come from the language files; an unknown one falls back to English; missing sentences fail the tests | Every client-facing error has a key | READY | |
| CBZ-177 | **Emails and SMS in the client's language** | High | Languages | CBZ-063 | The booking keeps the language it was made in; later messages use it; only reviewed languages are used | Each message in each language, moved booking | READY | |
| CBZ-178 | **Salon text in three languages** | Medium | Languages | CBZ-063 | Owners can add Sinhala and Tamil names for services and page text; search finds all of them | Fallback, search in each script | READY | |
| CBZ-179 | **Salon console in Sinhala and Tamil** | Medium | Languages | CBZ-063 | Daily pages (calendar, booking, payment, clients) come from language files; the switch is kept per person | Missing keys fail, long text on a phone | READY | |
| CBZ-180 | **Fluent review of the console, API messages and SMS** | Medium | Languages | CBZ-176, CBZ-177, CBZ-179 | Read in the running console by fluent speakers | Reviewer sign-off | BLOCKED: needs reviewers, as CBZ-064 | |

## Phase 23: Several branches

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-181 | **A business above its salons** | High | Branches | – | Every salon belongs to one business; each existing salon gets its own; nothing changes for them; the public pages stay the same | Migration up and down on data, full suite unchanged | READY | |
| CBZ-182 | **One sign-in for several branches** | High | Branches | CBZ-181 | A person has a role in each branch and switches between them; the API checks the branch on every request | Permission matrix for each branch, removed from one, old session | BACKLOG | |
| CBZ-183 | **Add a branch**, copying services and settings | Medium | Branches | CBZ-107, CBZ-182 | Within the plan's limit; the copy is separate afterwards; not public until its setup is finished | Over the limit, nothing shared by mistake | BACKLOG | |
| CBZ-184 | **Reports over all branches** | Medium | Branches | CBZ-182 | Sums equal the branches added up; only for people with access to each | Known data set, partial access | BACKLOG | |
| CBZ-185 | **A stylist who works in several branches** | Medium | Branches | CBZ-147, CBZ-182 | Never booked in two places at once; commission stays with the branch | Two branches at the same moment, travel time | BACKLOG | |
| CBZ-186 | **Move stock between branches** | Low | Branches | CBZ-138, CBZ-182 | Leaves one branch and arrives in the other as one step; the total never changes | Too little stock, two at once | BACKLOG | |
| CBZ-187 | **Share clients, gift cards and points between branches** | Low | Branches | CBZ-114, CBZ-135, CBZ-163, CBZ-182 | Off by default; the owner chooses; clients are told; never outside the business | Off, switched on and off again, other business | BACKLOG | |
| CBZ-188 | **"Download everything" can leave out rows.** Found in AUD-004. Actual: `_salon_tables` in `backend/app/personal_data.py` picks a linked table from an unordered set; in six runs receipt lines were found through the receipt twice, the stylist three times and the product once, and lines without a stylist or product are then missing. Expected: every row, every time. Severity: High, a salon's copy of its data is silently incomplete | High | Salon data | – | The link that every row has is always used; a salon is still erased completely | A receipt with a service, a product and a line without a stylist is complete in the file; fails without the fix | READY | |
| CBZ-189 | **Tests that measure time fail on a busy computer.** Found in AUD-004. Actual: `test_quick_with_ten_thousand_bookings` allows a second for one request and failed in three full runs with other programs running, yet passed alone at under 0.3 seconds; two sign-in tests with 30-second codes failed once the same way, and so did the accessibility test of the home page, which measured text in the middle of a fade (colour `#737b76` instead of `#5E6863`) and then ran out of its 30 seconds. Expected: a failure means the code is wrong. Files: `backend/tests/test_reports.py`, `backend/tests/test_admin_panel.py`, `frontend/e2e/accessibility.spec.mjs`. Severity: Low, no effect on users | Low | Quality | – | The speed test still catches a real slowdown, for example by the best of several tries; sign-in codes use a fixed time; pages are measured only when nothing moves | All pass while the computer is kept busy; the speed test fails when a query is made slow on purpose | READY | |
| CBZ-190 | **A dialog can take the cursor away while someone types.** Found in AUD-007. Actual: `frontend/components/ui/Modal.tsx` moves the cursor to its first field 50 ms after it opens, also when someone is already in another field; on a busy computer the price of a package was typed into its name. Expected: the cursor only moves when nothing in the dialog has it yet. Severity: Low, it needs a slow device | Low | Console | – | A field that was chosen first keeps the cursor; otherwise the first field still gets it, and it goes back when the dialog closes | A browser test that fills a later field at once; fails without the fix | READY | |
