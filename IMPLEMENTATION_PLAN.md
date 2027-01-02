# Implementation plan

Goal: a secure, reliable booking and salon management service that real salons in Sri Lanka can use.
Task details live only in [TASK.md](TASK.md); current state only in [PROGRESS.md](PROGRESS.md).

| Phase | Tasks | Done when |
|---|---|---|
| 1. Booking reliability and data integrity | CBZ-001 to CBZ-011 | Every time offered to a client is really free, and history never changes |
| 2. Notifications and customer self-service | CBZ-012 to CBZ-020 | Both sides hear about every change and clients can manage their own booking |
| 3. Security and launch readiness | CBZ-021 to CBZ-036 | Safe to hold real client data, with a repeatable release |
| 4. Salon owner tools | CBZ-037 to CBZ-045 | A salon can run its whole day in the console |
| 5. Discovery and marketplace | CBZ-046 to CBZ-052 | Clients find salons by service, place, day and reputation |
| 6. Payments and POS | CBZ-053 to CBZ-055 | Money taken is recorded and balances |
| 7. Salon business management | CBZ-056 to CBZ-059 | Clients, costs and commission in one place |
| 8. Reporting and analytics | CBZ-060 to CBZ-062 | Owners trust the numbers |
| 9. Sinhala, Tamil and English | CBZ-063, CBZ-064 | Public site and emails in three languages |
| 10. Subscriptions and scaling | CBZ-065 to CBZ-069 | Salons pay for plans and the service grows safely |
| 11. Release and reliability after launch | CBZ-070 to CBZ-083 | The first release is live, watched and can be restored; operator accounts are safe |
| 12. Booking for real salon days | CBZ-084 to CBZ-096 | Rules, several services and price options fit how salons work |
| 13. Getting salons started and found | CBZ-097 to CBZ-106 | A new salon takes its first online booking without help |
| 14. Salon subscriptions | CBZ-107 to CBZ-112 | Salons can be charged, first by bank transfer |
| 15. SMS, WhatsApp and message choices | CBZ-113 to CBZ-119 | Clients without email are served, with consent and cost under control |
| 16. Online payments | CBZ-120 to CBZ-125 | Deposits are taken, refunded and matched with payouts |
| 17. Counter and gift cards | CBZ-126 to CBZ-137 | Every kind of sale is recorded and the cash drawer balances |
| 18. Stock | CBZ-138 to CBZ-144 | Stock and its cost can be traced |
| 19. Team, commission and payroll | CBZ-145 to CBZ-154 | Leave, shifts, commission and pay come from one record |
| 20. Clients, loyalty and memberships | CBZ-155 to CBZ-168 | Salons know their clients and give them reasons to return |
| 21. Analytics | CBZ-169 to CBZ-175 | Owners and the operator see what to improve |
| 22. Full Sinhala and Tamil | CBZ-176 to CBZ-180 | Messages and the console, not only public pages, in three languages |
| 23. Several branches | CBZ-181 to CBZ-187 | One owner runs several salons |

Critical tasks from a later phase (CBZ-021, CBZ-022) come before that phase's other work. Launch with real
salons needs phases 1 to 3 complete, including their blocked items.

## Build order after the release

Phases group related work; this list gives the order. Reasons, in turn: keep data and accounts safe, let the first salons
work without help, record a whole salon day, then charge for it. After the list, take the lowest phase, highest priority first.

| Step | Goal | Tasks in order |
|---|---|---|
| 0 | Live and clean (needs the owner) | CBZ-070, CBZ-032, CBZ-031 |
| 1 | Safe to run | CBZ-071, CBZ-078, CBZ-080, CBZ-082, CBZ-073, CBZ-074, CBZ-072, CBZ-081, CBZ-011 |
| 2 | First real salons | CBZ-098, CBZ-097, CBZ-084, CBZ-085, CBZ-086, CBZ-100, CBZ-101 |
| 3 | A whole day at the counter | CBZ-126, CBZ-128, CBZ-127, CBZ-129, CBZ-088, CBZ-090, CBZ-089, CBZ-091 |
| 4 | Income for the platform | CBZ-107, CBZ-108, CBZ-065, CBZ-109, CBZ-110, CBZ-112 |
| 5 | Reaching every client | CBZ-113, CBZ-114, CBZ-115, CBZ-116, CBZ-067, CBZ-119, CBZ-176, CBZ-177 |
| 6 | Clients who come back | CBZ-155, CBZ-156, CBZ-158, CBZ-134, CBZ-135, CBZ-162, CBZ-163 |
| 7 | Team and stock | CBZ-146, CBZ-147, CBZ-150, CBZ-149, CBZ-138, CBZ-139 |
| 8 | Deposits | CBZ-120, CBZ-054, CBZ-122, CBZ-121, CBZ-123 |
| 9 | Insight and growth | CBZ-169, CBZ-170, CBZ-181, CBZ-182 |

- Now: step 0 waits for the owner. Step 1 is done except CBZ-011, which waits for the owner (CBZ-031). Step 2 is done. In step 3, CBZ-126, CBZ-128, CBZ-127, CBZ-129, CBZ-088, CBZ-090 and CBZ-089 are done and CBZ-091 is next; how to start it is in [PROGRESS.md](PROGRESS.md#resume-here).
- A task waiting for the owner is skipped, with those that depend on it, and taken as soon as it is unblocked. So are blocked tasks not listed here (CBZ-042, CBZ-052, CBZ-064 and others).
- Before real clients are invited, CBZ-029 (privacy and terms), CBZ-019 and CBZ-036 (domain), and CBZ-075 (backups) must be done.
- Tax, payroll and message rules in Sri Lanka change. Rates are dated settings, never fixed in the code, and an accountant or
  provider confirms them before salons use the feature.
- The order is a proposal. What the first salons ask for should change it.

## Earlier plans

`docs/superpowers/plans/` holds the older feature roadmaps. Their unbuilt ideas are covered here. Research files named
in the project brief (`COMPETITOR_RESEARCH.md`, `FEATURE_GAP_ANALYSIS.md`) are not in this repository or its
history; if they turn up, merge new items into TASK.md.

## Release order

Database, then API, then site. Steps: [docs/RELEASE.md](docs/RELEASE.md).
