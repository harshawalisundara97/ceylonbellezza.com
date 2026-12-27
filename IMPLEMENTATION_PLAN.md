# Implementation plan

Goal: a secure, reliable booking and salon management service that real salons in Sri Lanka can use.
Task details live only in [TASK_BACKLOG.md](TASK_BACKLOG.md); current state only in [PROGRESS.md](PROGRESS.md).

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

Critical tasks from a later phase (CBZ-021, CBZ-022) come before that phase's other work. Launch with real
salons needs phases 1 to 3 complete, including their blocked items.

## Earlier plans

`docs/superpowers/plans/` holds the older feature roadmaps. Their unbuilt ideas are covered here. Research files named
in the project brief (`COMPETITOR_RESEARCH.md`, `FEATURE_GAP_ANALYSIS.md`) are not in this repository or its
history; if they turn up, merge new items into the backlog.

## Release order

Database changes in this plan are written to be applied **before** the matching API code. Apply the migration,
deploy the API, then deploy the site. Each phase 1 migration keeps existing bookings.
