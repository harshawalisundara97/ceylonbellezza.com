# Releasing, backing up and recovering

Hosting: two Vercel projects, `ceylon-bellezza-api` (folder `backend/`) and `ceylon-bellezza` (folder `frontend/`).
Pushing to `main` does not deploy them (CBZ-033). What is live now is in [PROGRESS.md](../PROGRESS.md).

You need the live `DATABASE_URL` (the direct address, not a pooled one, if the provider offers both) in your
shell. Never write it to a file in the repository. The PostgreSQL tools must be at least the server's version.

## The pipeline

`.github/workflows/ci.yml` runs on every push to `main`. It can also be started by hand in the Actions tab. A newer push stops an older run.

| Job | Checks |
|---|---|
| Task queue | `TASK.md`: unique IDs, statuses, dependencies, one task in progress |
| Backend | Mistakes found by reading the code (ruff), then all tests on PostgreSQL |
| Frontend | The lockfile matches, lint, build with type checks, tests |
| Known problems in dependencies | `pip-audit` and `npm audit`. Also every Monday, because problems are published without a push |
| Booking in a real browser | Migrations, demo data, build, Playwright. When it fails, its traces are kept for 7 days |

CI has read access only and uses no stored secrets. Actions are pinned to exact commits: to update one, change the commit and the version beside it.

### What automatic deployment still needs (CBZ-033)

There is no deployment workflow yet, because it could not be tested. It needs, from the owner:

- The first release done by hand (CBZ-070), and a backup that can be restored (CBZ-075).
- A GitHub environment `production` with the owner as required reviewer, holding the secrets `VERCEL_TOKEN`, `VERCEL_ORG_ID`,
  `VERCEL_API_PROJECT_ID`, `VERCEL_SITE_PROJECT_ID` and `PRODUCTION_DATABASE_URL` (the direct address). Never as plain variables or in files.
- Vercel's own Git deployment left off, so nothing goes live before CI passes and the database is updated.

Then the workflow follows the steps below after a green run on `main`: approval, backup, migration, API, site, `scripts/check_release.py`.

## Release

Choose a quiet hour. Bookings cannot be saved between steps 3 and 4.

1. **Check the code.** The newest commit on `main` has a green CI run. `git status` is clean.
2. **Back up** (see below) and check the backup opens.
3. **Update the database.** From `backend/`: `alembic current`, then `alembic upgrade head`, then `alembic current`
   again. It must show the newest revision. The steps run as one: if any fails, the database stays exactly as it was. Stop and fix it first.
4. **Deploy the API** straight after: `vercel --prod` for the API project. New settings are listed below.
5. **Check the API:** `/health/ready` answers `"status":"ready"` and the new commit, `/salons` lists salons. Any other status
   names the problem: the database did not answer, or it is not at the revision this code expects (step 3). The commit is
   `unknown` if the Vercel project does not share its system variables with the code.
6. **Deploy the site:** `vercel --prod` for the site project. `NEXT_PUBLIC_API_URL` is fixed at build time.
7. **Check the site:** run the script below; it only reads. Then open the home page, a salon and its free times, and both sign-in pages. Do not create
   bookings on real salons to test.
8. Write the live commits in `PROGRESS.md`.

```bash
cd backend && PYTHONPATH=. .venv/bin/python scripts/check_release.py https://API-ADDRESS https://SITE-ADDRESS
```

### First release after commit 291965f

- Every migration after `7e0680c5dc8b` runs (`a1c4e7b20001` onwards).
- Between steps 3 and 4 the old API shows salons as usual, but answers every new booking with "already booked at that time".
- Everyone must sign in again.
- **Operators: sign in and set up two-step sign-in straight after the release**, and keep the recovery codes away from the phone.
  Until then whoever knows the password could set it up first, so change the old demo passwords (CBZ-032) between steps 3 and 4.
- Salons without opening hours or stylists' working hours stop taking online bookings until they add them.
- Set in the API project: `EMAIL_FROM` and `ALERT_EMAIL` (both optional), and check `FRONTEND_URL` is the live site's
  address, because links in emails and browser access depend on it.
- For reminders, set `CRON_SECRET` in the API project (a random text of at least 16 characters). `backend/vercel.json` asks for them at
  09:00 and 11:00 Sri Lankan time; each run also retries emails that failed. Without the secret none are sent.
- Emails go out right after the answer. Not yet checked on Vercel: that a server there keeps running that long. After the release ask for
  a password reset for your own account: if the email only comes after the next scheduled run, it does not.
- A failed email is retried when another one is sent, and by the schedule. For faster retries, have something call `/jobs/messages` every
  few minutes with `Authorization: Bearer` and the `CRON_SECRET`. It is not in `vercel.json`, because that needs a plan that allows it.
- Set in the site project, once there is an own domain: `SITE_URL` (for example `https://example.lk`). Without it the
  sitemap and shared links use the project's Vercel address.
- Leave `ENABLE_SQLADMIN`, `SQLADMIN_ALLOW_EDITS` and `ENABLE_API_DOCS` unset.

## Back up

```bash
pg_dump --format=custom --no-owner --file="ceylon-$(date +%Y%m%d-%H%M).dump" "$DATABASE_URL"
pg_restore --list ceylon-*.dump | grep "TABLE DATA"   # should name every table
```

The file holds clients' names, phone numbers and emails. Keep it encrypted, outside the repository, and delete it
when it is no longer needed. Also switch on the database provider's own daily backups. Whether they are on today is
not known.

## Undo a bad release

**Only the site or API code is bad:** in Vercel, promote the previous deployment. The API from commit 291965f or
earlier cannot save bookings on the new database, so for that first release go forward with a fix, or do both steps:

1. From `backend/` with the new code: `alembic downgrade 7e0680c5dc8b`. Bookings stay. What the new columns and tables
   held is lost: end times, agreed prices, references, opening hours, which stylist does what, the activity log, sales,
   client records, reviews, two-step sign-in, and manager and stylist sign-ins. A cancelled booking whose time was booked again loses its stylist.
2. Promote the previous API deployment.

## Restore the database

Use this when data was lost or damaged. Everything saved after the backup is lost, so ask the owner first.

1. Create a **new, empty** database. Never restore over the live one.
2. `pg_restore --no-owner --exit-on-error --single-transaction --dbname="$NEW_DATABASE_URL" ceylon-….dump`
3. Compare counts of `salons`, `bookings` and `salon_admins`, and run `alembic current`.
4. If it is behind the live code, run `alembic upgrade head` on it.
5. Point the API project's `DATABASE_URL` at it and deploy the API again. Keep the old database until all is well.

## If a secret leaks

- Database password: change it at the provider, update `DATABASE_URL`, deploy the API.
- `JWT_SECRET_KEY`: replace it and deploy. Everyone is signed out, and private booking links, unused invitations and emails still waiting stop working.
  Put the old value in `TWO_STEP_PREVIOUS_SECRET` in the same step, or operators' authenticator codes stop working. Each operator's key
  moves to the new secret at their next sign-in with the app. When all have signed in that way, remove the setting and deploy again. Anyone who did not
  needs a recovery code or the [reset command](../README.md#two-step-sign-in-for-operators). Whoever has both the old secret and a copy
  of the database can read the keys: in that case every operator should also set up two-step sign-in again.
- An admin's password: see [Changing an admin password](../README.md#changing-an-admin-password).
- Resend, Google or Anthropic keys: make a new one, update the setting, deploy, then delete the old one.

## Find the cause of an error

Error answers and every API response carry a request ID (`X-Request-ID`). Search the API project's logs in Vercel
for it. Logs name the route and the place in the code, never what a person typed.

## Rehearsals

| Date | What | Result |
|---|---|---|
| 29 December 2026 | On a local copy of the live structure with made-up bookings: backup, all six migrations, restore into a new database, downgrade | Every booking kept in each step. Not yet done on the live database or on Vercel |
| 29 December 2026 | On a scratch copy built by the live API version (commit 291965f): its demo salons and 20,847 made-up bookings, with overlaps, mixed-case emails, Sinhala and Tamil names, a suspended and an empty salon. Backup, all 17 migrations, restore, upgrade of the restored copy, undo, and a failure on purpose part-way | Passed. Every original value was identical after each step, and the upgrade took under 3 seconds on a Mac. Both API versions gave the same answers to what the live site reads. Undo first failed where a cancelled time was booked again: fixed and tested. Not yet done on the live database or on Vercel |
