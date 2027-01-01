# Ceylon Bellezza

A salon booking marketplace for Sri Lanka. Clients find hair, beauty and grooming
salons, compare services and prices, and request an appointment. Each salon gets a
public booking page and a console to run its day. A platform console lets the
marketplace operator onboard and manage salons.

## What's in it

| Area | Who uses it | Highlights |
| --- | --- | --- |
| Public site (`/`, `/search`, `/salons/[slug]`, `/join`) | Clients, prospective salon owners | Search by name, city, salon type and starting price; salon pages with services, team, gallery, about and a booking form; a "list your salon" form |
| Salon console (`/admin`) | Salon owners | Dashboard built from live booking data, day calendar by stylist, week list, clients derived from bookings, services, team and working hours, gallery, page content |
| Platform console (`/platform`) | Marketplace operator | Salon list with status and per-salon features, suspend and reactivate, add salons, review and approve partner requests |
| Chat assistant | Clients | Answers questions about listed salons (needs an Anthropic API key) |

Payment is taken at the salon; the app does not process payments.

## Stack

- **Backend:** FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Pydantic 2, JWT auth
  (salon admin and platform admin roles), Resend for owner invite emails,
  Google Maps geocoding, Anthropic API for the chat assistant
- **Frontend:** Next.js 16 (App Router), React 19, Tailwind CSS 3, framer-motion,
  lucide-react icons; Cormorant Garamond, DM Sans and DM Mono via `next/font`
- **CI:** GitHub Actions, described in [docs/RELEASE.md](docs/RELEASE.md#the-pipeline)

## Running locally

Requirements: Python 3.12 (3.11 also works), Node 20.9 or newer, PostgreSQL.

```bash
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env   # then set DATABASE_URL and JWT_SECRET_KEY (32 random characters or more)
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Open http://localhost:3000. CORS in `backend/app/main.py` only allows
`http://localhost:3000`, so use that address (not `127.0.0.1`) in the browser.

Optional keys in `backend/.env`: `GOOGLE_MAPS_API_KEY` (geocoding salon addresses;
salons are still created without it), `RESEND_API_KEY` (booking emails and new
owners' invitations; without it nothing is emailed, and whoever invites passes on
the link shown in the console), `EMAIL_FROM` (the sender; the default only delivers to the
Resend account's own address, so set one on a verified domain for real use),
`ALERT_EMAIL` (where to report server errors, at most hourly for each kind, and
scheduled work that stopped and new partner requests; without it the requests go to
every operator account),
`CRON_SECRET` (lets the schedule send reminders the day before a visit),
`ANTHROPIC_API_KEY` (chat assistant), `CHAT_MESSAGES_PER_DAY` (how many answers it
gives a day for the whole site, 500 by default, because each one costs money).

### API docs and the raw database panel

Both are off unless you turn them on with these settings:

| Setting | Effect |
|---|---|
| `ENABLE_API_DOCS=true` | Shows `/docs`, `/redoc` and `/openapi.json` |
| `ENABLE_SQLADMIN=true` | Turns on the raw database panel at `/admin` on the API address. View-only |
| `SQLADMIN_SESSION_SECRET` | Required by the panel: 32 random characters or more, different from `JWT_SECRET_KEY`. Without it the panel stays off and an error is logged |
| `SQLADMIN_ALLOW_EDITS=true` | Also allows editing and deleting in the panel |

Sign in to the panel with an operator's email, and in the password field the password followed
directly by the six digits of the authenticator app. Recovery codes do not work there.

The panel shows every salon's records, and changes made in it are not logged. On the
live site keep it off, and turn it off again after any use. This panel is separate from
the salon console, which is at `/admin` on the website.

### Demo data

```bash
cd backend
export ALLOW_DEMO_SEED=true
PYTHONPATH=. .venv/bin/python scripts/seed_demo_data.py      # salons, services, team, gallery, content
PYTHONPATH=. .venv/bin/python scripts/seed_demo_activity.py  # cover photos, working hours, ~2 months of bookings
```

`scripts/load_test.py` measures how quickly the API answers with 300 salons and a million bookings.
It needs an empty local database of its own; how to run it is at the top of the file.

All demo salons, people and contact details are fictional. Demo clients use
`@example.com` addresses; `seed_demo_activity.py --remove` deletes their bookings.

Both scripts refuse to run without `ALLOW_DEMO_SEED=true`, and always refuse a
database that is not on your own computer. The scripts contain no passwords.
Random passwords are generated and shown once when the accounts are created. To
choose your own (12 characters or more), set `DEMO_PLATFORM_ADMIN_PASSWORD` and
`DEMO_OWNER_PASSWORD` in the shell before running the script. The operator also needs a
code: type the key that is shown into an authenticator app, or set your own (Base32) in
`DEMO_PLATFORM_ADMIN_TWO_STEP_KEY`. Do not put these four
variables in `backend/.env`: the app rejects settings it does not know.

### Changing an admin password

```bash
cd backend
PYTHONPATH=. .venv/bin/python scripts/rotate_admin_password.py platform someone@example.com
PYTHONPATH=. .venv/bin/python scripts/rotate_admin_password.py salon someone@example.com
```

This changes the database in `DATABASE_URL` and asks for the new password at a hidden
prompt. Without Python, run this in your database's SQL editor instead. The editor may
keep a history, so clear the statement from it afterwards.

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
UPDATE platform_admins
SET password_hash = crypt('NEW-PASSWORD-HERE', gen_salt('bf', 12)),
    session_version = session_version + 1  -- signs out everyone using the old password
WHERE email = 'someone@example.com';
```

Use `salon_admins` for a salon owner. Both ways sign the account out everywhere.

Changing `JWT_SECRET_KEY` signs everyone out and also ends every private booking link
and password link already sent.

### Two-step sign-in for operators

Operators need their password and a code from an authenticator app. Until it is set up, the platform
console only opens its account page. Each operator also gets ten recovery codes, each good for one sign-in.

If someone lost both the phone and the codes, first be sure who is asking, then:

```bash
cd backend
PYTHONPATH=. .venv/bin/python scripts/reset_two_step.py someone@example.com --reason "Lost phone, checked by video call"
```

It changes the database in `DATABASE_URL` and ends their sessions. Whoever has that address can run it; the
activity log shows their computer's user name and the reason. They
should set it up again at once, because until then the password alone is enough to do so.

The apps' keys are encrypted with `JWT_SECRET_KEY`. Before changing it, read
[If a secret leaks](docs/RELEASE.md#if-a-secret-leaks): without the old value, only recovery codes work.

A code can be tried 10 times in 15 minutes and 30 times a day. A new password starts the count again.

## Releasing, backups and recovery

See [docs/RELEASE.md](docs/RELEASE.md).

## Tests

```bash
cd backend && pytest
cd frontend && npm run lint && npm run build && npm test
```

`npm run test:e2e` books and confirms in a real browser. It needs its own freshly filled database: follow the
steps of the `browser` job in `.github/workflows/ci.yml`.

The backend tests need their own PostgreSQL database, because they **delete every
table** in it after each test. Create one and set `TEST_DATABASE_URL` in `backend/.env`:

```bash
createdb ceylon_bellezza_test
# TEST_DATABASE_URL=postgresql://user:password@localhost:5432/ceylon_bellezza_test
```

`pytest` stops before connecting if `TEST_DATABASE_URL` is empty, if the database name
does not have `test` as a separate word (`ceylon_bellezza_test` works, `latest` does
not), or if it is the same database as `DATABASE_URL`.

## Images

Photos used by the site are stored in `frontend/public/images/stock/`, with licence
and source for each in `CREDITS.md` there. Any image that is missing or fails to
load is replaced by a designed placeholder (`SmartImage`), and people without a
photo are shown with their initials (`Avatar`).

## Project layout

```
backend/
  app/routers/    API routes (public, auth, dashboard, platform admin, chat)
  app/models/     SQLAlchemy models
  alembic/        migrations
  scripts/        demo data seeders
  tests/          pytest suite
frontend/
  app/            Next.js routes (public site, /admin, /platform)
  components/     public components, admin/ and platform/ consoles, ui/ design system
  lib/            API clients, data helpers, motion presets
portfolio-showcase/  screenshots and project overview
```

## Working on the project

Development happens on `main` only. The rules are in [CLAUDE.md](CLAUDE.md), the tasks in [TASK.md](TASK.md).
In Claude Code, `/continue` picks up the work and `/idea` adds an idea to the queue.
