# Task backlog

The single list of development work. Order and reasoning: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).
Where work stopped: [PROGRESS.md](PROGRESS.md).

**Rules**
- Status is `Pending`, `In Progress`, `Blocked` or `Completed`. IDs are never reused or renumbered.
- Pick the first unblocked `Pending` task of the lowest phase whose dependencies are `Completed`.
- A commit cannot contain its own hash, so the hash is filled in by the next commit. Until then the
  column says `see log`: find it with `git log --grep "CBZ-0NN"`.
- Tests for every task: the full backend suite, `npm run lint`, `npm run build` and `npm test`, plus what the
  Tests column names.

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
| CBZ-001 | **Prevent overlapping appointments.** Only an identical start time conflicts today | Critical | Booking | – | A booking holds its stylist for the whole service duration; back-to-back is allowed; cancelled bookings free the slot; two simultaneous requests cannot both succeed; reopening a cancelled booking rechecks the slot | Overlap, adjacent, cancelled, reopen, concurrent requests | Completed | 615b8f2 |
| CBZ-002 | **Save price, duration and a reference on each booking.** Old totals change when a service is edited | Critical | Data integrity | CBZ-001 | Price, duration and end time are stored at booking time; existing bookings are backfilled; every booking has a unique reference the client can read out; console totals use the stored price | Price edit leaves booking unchanged; migration up and down on data | Completed | c2b5cb1 |
| CBZ-003 | **Validate booking input.** Names, phone and email are unchecked; past times are accepted | Critical | Booking | – | Past times, times without a timezone and far-future times are refused; name, phone and email are checked; service price and duration have sane bounds | One test per rule | Completed | 9d8ac71 |
| CBZ-004 | **Link stylists to services.** The table exists but nothing fills it | High | Booking | CBZ-001 | Owners choose who performs each service; a stylist cannot be booked for a service they do not perform; existing teams keep working after migration | Tenant isolation, unlinked stylist refused, migration | Completed | 59f08dd |
| CBZ-005 | **Salon opening hours.** There is no record of when a salon is open | High | Booking | – | Owners set hours per weekday, with validation; clients see them on the salon page | CRUD, validation, isolation | Completed | 59f08dd |
| CBZ-006 | **Respect opening and working hours when booking** | Critical | Booking | CBZ-001, CBZ-004, CBZ-005 | The whole appointment must fit inside opening hours and the stylist's hours in Sri Lankan time; "anyone available" is given a free, qualified stylist or refused | Edges, closed day, no stylist free | Completed | 504914b |
| CBZ-007 | **Free-time lookup for clients** (`GET /salons/{slug}/availability`) | Critical | Booking | CBZ-006 | Returns only times that would be accepted by the booking endpoint; uses the same rules, not a copy | Every returned time can be booked | Completed | 504914b |
| CBZ-008 | **Time picker in the booking form.** Free text date and time today | Critical | Booking UI | CBZ-007 | Clients choose from real free times; clear states for loading, none free and taken meanwhile; keyboard and phone friendly; shows the reference | Browser check on desktop and phone | Completed | dec113d |
| CBZ-009 | **Enforce per-salon feature switches.** They are saved and never read | High | Platform | – | With booking off, the API refuses bookings and the page hides the form; same for gallery and contact | One test per switch | Completed | dec113d |
| CBZ-010 | **Sri Lankan day boundaries.** The bookings list filters by UTC day | High | Booking | – | "Today" and date filters mean the day in Asia/Colombo, whatever the server or browser timezone | 00:30 and 23:30 local time | Completed | c988b69 |
| CBZ-011 | **Database-level overlap constraint** as a second safety net | Medium | Data integrity | CBZ-001, CBZ-031 | A Postgres exclusion constraint rejects overlaps; needs existing overlaps cleaned first | Migration on clean and dirty data | Pending | |

## Phase 2: Notifications and customer self-service

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-012 | **Email foundation.** Shared sender, templates, escaping, logged failures, configurable sender address | High | Email | – | Failures are logged without personal data; sender comes from settings; user text is escaped | Fake sender; escaping; failure path | Completed | 7e57b9b |
| CBZ-013 | **Booking emails to client and salon** (request received, confirmed, cancelled) | High | Email | CBZ-002, CBZ-012 | Each event sends once; a mail failure never loses a booking | One per event, failure path | Completed | 7e57b9b |
| CBZ-014 | **Secure booking lookup.** Client opens a booking from a private link | High | Self-service | CBZ-002 | An unguessable token is needed; the reference alone reveals nothing | Wrong token, enumeration | Completed | da547dd |
| CBZ-015 | **Client cancellation** | High | Self-service | CBZ-014 | Cancel from the private link until the start time; salon is told; slot is freed | Late, repeated, wrong token | Completed | da547dd |
| CBZ-016 | **Client rescheduling** | High | Self-service | CBZ-007, CBZ-014 | Picks a new free time with the same rules; the old slot is freed in the same step | Taken slot keeps the old booking | Completed | da547dd |
| CBZ-017 | **Password reset for owners and operators** | High | Accounts | CBZ-012 | Single-use, expiring link; same answer whether or not the email exists; old sessions end | Expiry, reuse, unknown email | Completed | 1cd94d3 |
| CBZ-018 | **Change password, and force it after a temporary one** | High | Accounts | – | Owner changes it in the console; a temporary password only allows changing it | Wrong current password, forced change | Completed | 1cd94d3 |
| CBZ-019 | **Verified sending domain** | High | Email | CBZ-012 | Mail arrives from the salon marketplace's own domain | Real test email | Blocked: needs a domain and DNS access | |
| CBZ-020 | **Appointment reminders** | Medium | Email | CBZ-013, CBZ-019 | Sent once, a day before; skipped if cancelled | Double run sends once | Blocked: built and tested; real delivery needs the domain of CBZ-019 | |

## Phase 3: Security and production launch readiness

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-021 | **Block suspended salons' owners** | Critical | Security | – | Sign-in is refused and existing sessions stop working at once | Login, live token, reactivation | Completed | b56e838 |
| CBZ-022 | **Shared rate limiting** for sign-in, bookings, partner form and chat. Today's chat limiter lives in one server's memory | Critical | Security | – | Limits hold across server instances; counted by the real client address | Limit, reset, spoofed header | Completed | d0e2837 |
| CBZ-023 | **Safer sessions.** 30-minute token in browser storage, no renewal | High | Security | CBZ-017 | Sessions can be ended by the server; renewal without re-login | Revoked, expired | Completed | 1cd94d3 |
| CBZ-024 | **Audit log** for operator and owner actions | High | Security | – | Who, what and when for sensitive changes; not editable in the app | One per action | Completed | 8347074 |
| CBZ-025 | **Validate remaining input**: partner requests, salon details, status values, content keys, image links | High | Security | – | Bad values give a clear 422, never a server error | One per field | Completed | 4762b01 |
| CBZ-026 | **Approve partner requests in one transaction** | Medium | Data integrity | – | A failure leaves neither a salon nor a changed request | Forced failure | Completed | 4762b01 |
| CBZ-027 | **Security headers** on site and API | Medium | Security | – | CSP, frame, referrer and content-type headers present; site still works | Header test, browser check | Completed | b0f2012 |
| CBZ-028 | **Dependency review in CI** | High | Security | – | Python and npm audits run on each push; known issues fixed or recorded | CI run | Completed | c92071b |
| CBZ-029 | **Privacy policy and terms** | High | Legal | – | Linked from footer and forms; consent wording at booking | Links | Blocked: needs business details and approval of the text | |
| CBZ-030 | **Error monitoring and structured logs** | High | Operations | – | Unhandled errors are recorded with a request ID and no personal data; an external service is alerted | Forced error | Completed | b0f2012 |
| CBZ-031 | **Remove demo salons from the live site** | Critical | Launch | – | No fictional salons are public | Live check | Blocked: deletes production data, needs approval | |
| CBZ-032 | **Change passwords that were once built into the seed script** | Critical | Security | – | Old demo passwords do not work on the live site | Live check by the owner | Blocked: needs the owner and production access | |
| CBZ-033 | **Automatic deployment with a safe migration step** | Critical | Operations | – | A push to `main` deploys both projects after CI passes; migrations run before new code | A real release | Blocked: needs Vercel and database access | |
| CBZ-034 | **Deployment, backup and recovery guide** | High | Operations | – | Steps for release, rollback, migration and restore | Followed once | Completed | 8969ccd |
| CBZ-035 | **End-to-end booking test in CI** | High | Quality | CBZ-008 | A browser books a time and the owner confirms it | CI run | Completed | edeaeec |
| CBZ-036 | **Own domain** | High | Launch | – | Site and API on the business domain with HTTPS | Live check | Blocked: needs a domain | |

## Phase 4: Salon owner management tools

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-037 | **Add phone and walk-in bookings** | High | Console | CBZ-006 | Owner books in the console with the same overlap rules; email is optional | Overlap, isolation | Completed | efef75d |
| CBZ-038 | **Move or reassign a booking** | High | Console | CBZ-006 | New time or stylist checked; client is told | Conflict keeps the original | Completed | efef75d |
| CBZ-039 | **No-show status and allowed status changes** | Medium | Console | – | Only sensible changes are allowed; no-shows are excluded from revenue | Each transition | Completed | efef75d |
| CBZ-040 | **Time off, breaks and holidays** | High | Console | CBZ-006 | Blocked time cannot be booked, per stylist or whole salon | Partial day, whole day | Completed | 043295e |
| CBZ-041 | **Edit salon profile**: name, address, phone, cover photo | High | Console | – | Changes appear on the public page; the web address stays stable | Isolation, validation | Completed | 043295e |
| CBZ-042 | **Photo upload** | High | Console | – | Upload from a phone; type and size checked | Bad type, too large | Blocked: needs a storage service | |
| CBZ-043 | **Week view in the calendar** | Medium | Console | – | Seven days by stylist | Browser check | Completed | 1503ccd |
| CBZ-044 | **Several sign-ins per salon with roles** | High | Accounts | CBZ-017 | Owner, manager and stylist permissions enforced by the API | Permission matrix | Completed | 1503ccd |
| CBZ-045 | **Archive services and stylists** that have bookings | Medium | Console | CBZ-002 | Hidden from clients, history kept | Archived not bookable | Completed | 043295e |

## Phase 5: Customer discovery and marketplace

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-046 | **Search by service.** Only salon names match today | High | Search | – | "Haircut" finds salons offering it; server-side with paging | Match, no match, paging | Completed | 6cef2fe |
| CBZ-047 | **Nearby search** by distance | Medium | Search | CBZ-046 | Sorted by distance when the visitor shares a location | Distance order | Completed | 6cef2fe |
| CBZ-048 | **Search by free date** | Medium | Search | CBZ-007, CBZ-046 | Shows salons with a free time that day | Fully booked excluded | Completed | 6cef2fe |
| CBZ-049 | **Reviews from completed visits** | High | Trust | CBZ-014 | Only a client with a completed booking can review, once; operator can hide abuse | Eligibility, duplicate | Completed | 0a1c805 |
| CBZ-050 | **Search engine basics**: sitemap, robots, social images, salon structured data | High | SEO | – | Every active salon is listed; suspended ones are not | Output tests | Completed | 0a1c805 |
| CBZ-051 | **Client accounts, history and favourites** | Medium | Accounts | CBZ-023 | Sign-in by email link; past guest bookings appear only for a proven email | Ownership | Completed | 9b3eca5 |
| CBZ-052 | **Accessibility pass** | High | Quality | CBZ-008 | Main journeys work by keyboard and screen reader; contrast meets AA | Automated and manual | Blocked: built and checked automatically; a person must listen with a screen reader | |

## Phase 6: Payments and POS

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-053 | **Record payment at the salon** and issue receipts | High | POS | CBZ-002 | Amount, method, discount and refund are stored; totals always balance | Rounding, refund | Completed | d21a458 |
| CBZ-054 | **Online deposits** | Medium | Payments | CBZ-053 | Signed provider callbacks, no double charge, refunds | Provider sandbox | Blocked: needs a merchant account (e.g. PayHere) | |
| CBZ-055 | **Product sales and stock** | Low | POS | CBZ-053 | Sales lower stock; low-stock list | Concurrent sale | Completed | 076e419 |

## Phase 7: Salon business management

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-056 | **Client records**: notes, history, merge duplicates | Medium | CRM | CBZ-002 | One record per client per salon; no sharing between salons | Isolation, merge | Completed | fc4d1e3 |
| CBZ-057 | **Expenses and cash flow** | Medium | Finance | CBZ-053 | Income less expenses per period | Totals | Completed | 466e3a9 |
| CBZ-058 | **Stylist commission** | Medium | Finance | CBZ-053 | Rates per stylist or service; past periods stay fixed | Rate change | Completed | 466e3a9 |
| CBZ-059 | **Promotions and packages** | Low | Marketing | CBZ-053 | Limits and dates enforced on the server | Expired, overused | Completed | 4a4a7ff |

## Phase 8: Reporting and analytics

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-060 | **Owner reports**: revenue, services, stylists, no-shows, with export | High | Reports | CBZ-002, CBZ-039 | Calculated by the API in Sri Lankan days | Known data set | Completed | b91c483 |
| CBZ-061 | **Operator reports**: active salons, bookings, growth | Medium | Reports | CBZ-060 | Totals only, no client details | Known data set | Completed | f46d25e |
| CBZ-062 | **Server-side paging** for bookings and clients. The console loads whole ranges and calculates in the browser | Medium | Performance | CBZ-056 | Stays quick with 10,000 bookings | Timed test | Completed | b91c483 |

## Phase 9: Sinhala, Tamil and English

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-063 | **Language support in the site** and a language switch | High | Languages | CBZ-008 | Text comes from language files; missing keys fail the tests | Key parity | Completed | b02b4ef |
| CBZ-064 | **Sinhala and Tamil text** for public pages and emails | High | Languages | CBZ-013, CBZ-063 | Reviewed by fluent speakers | Reviewer sign-off | Blocked: needs reviewers | |

## Phase 10: SaaS subscriptions and scaling

| ID | Task | Priority | Category | Depends on | Acceptance criteria | Tests | Status | Commit |
|---|---|---|---|---|---|---|---|---|
| CBZ-065 | **Plans and limits** per salon | Medium | Billing | CBZ-009 | Limits enforced by the API | Over the limit | Blocked: needs pricing decisions | |
| CBZ-066 | **Subscription billing** | Medium | Billing | CBZ-054, CBZ-065 | Invoices, failed payment handling, grace period | Provider sandbox | Pending | |
| CBZ-067 | **SMS and WhatsApp messages** | Medium | Messaging | CBZ-013 | Consent and cost limits per salon | Provider sandbox | Blocked: needs a provider account | |
| CBZ-068 | **Load test and indexes** | Medium | Performance | CBZ-046 | Target response times met at agreed volume | Load script | Completed | aa13a9e |
| CBZ-069 | **Data export and deletion** for clients and salons | High | Privacy | CBZ-056 | Export and erase on request, with an audit record | Nothing personal left | Completed | 50868ae |
