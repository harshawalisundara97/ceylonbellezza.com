# Ceylon Bellezza: project overview

## What the system does

Ceylon Bellezza is a booking marketplace for hair, beauty and grooming salons in
Sri Lanka. It has three parts:

1. **Public site.** Clients browse salons by city and type (women's, men's, unisex),
   compare services and starting prices, look at a salon's team and gallery, and
   send a booking request for a service, stylist, date and time. Salon owners who
   aren't listed yet can apply through the "For business" page.
2. **Salon console.** Each salon signs in to its own console to confirm and manage
   bookings, see the day by stylist, look up a client's history, and keep its
   service menu, team, working hours, gallery and page text up to date.
3. **Platform console.** The marketplace operator lists every salon, switches
   features (online booking, gallery, contact form) on or off per salon, suspends
   or reactivates listings, adds salons, and reviews partner requests. Approving a
   request creates the salon and its owner's sign-in.

A chat assistant on the public site answers questions about listed salons when an
Anthropic API key is configured.

## The problem it solves

Many neighbourhood salons take bookings by phone and keep the day in a paper
diary. Clients can't compare prices or see who will look after them before they
call. Ceylon Bellezza gives each salon a page that shows its real menu and team
and takes booking requests around the clock, plus a simple console so staff can
see who's in the chair and confirm requests without a separate booking system.
Payment stays at the salon, so nothing changes at the till.

## Modules and features

**Public site**
- Home: live counts of salons and cities and the lowest listed price, a search bar
  (salon name, city, salon type), browse-by-city links and the salon directory
- Search: filters for salon type, city and starting price; name search; sort by
  name or price; filters are kept in the URL so results can be shared
- Salon page: photos, services grouped by category with prices and durations,
  team, gallery, about and contact, directions link, and a booking form (service,
  stylist or "anyone available", date and time, contact details)
- For business: application form that creates a partner request

**Salon console**
- Dashboard: today's appointments and next appointment, the next 7 days, bookings
  completed in the last 30 days and their value at list price, today's schedule,
  requests awaiting confirmation (confirm in one click), bookings per day for the
  last two weeks and the week ahead, booking outcomes, most booked services and
  each stylist's load this week. Every figure is calculated from the salon's own
  bookings.
- Bookings: day calendar with one column per stylist, appointments sized by
  duration and coloured by status, shaded hours outside each stylist's working
  hours and a "now" line; week list grouped by day; filters by status; search by
  client, phone or service; booking details with confirm, complete, reopen and
  cancel actions
- Clients: a client list built from booking history (the system has no client
  accounts), with visits, upcoming and cancelled bookings and completed value
- Services: menu grouped by category, with search, booking counts and
  add, edit and delete (delete is blocked for services that have bookings)
- Team: profiles with upcoming and recent bookings, working days and today's
  hours; weekly working-hours editor
- Gallery and page content: manage photos, the "About" text and contact details,
  with a live preview

**Platform console**
- Salons table with status, features and search; per-salon management dialog
- Partner requests: waiting, approved and declined tabs; approve creates the salon
  and emails the owner a sign-in, or shows a temporary password if email isn't set up

## Technologies actually used

- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Pydantic 2,
  python-jose (JWT), passlib/bcrypt, Resend (email), Google Maps geocoding,
  Anthropic API (chat), pytest
- **Frontend:** Next.js 14 App Router, React 18, TypeScript, Tailwind CSS 3,
  framer-motion, lucide-react; Cormorant Garamond, DM Sans and DM Mono
- **Tooling:** ESLint, GitHub Actions CI, Playwright (screenshots)

## UI/UX improvements in this redesign

**Design system**
- One set of colour tokens (forest green, champagne, cream) with matching
  status colours for pending, confirmed, completed and cancelled, always shown
  with a text label as well as colour
- Fixed a token bug: colour opacity modifiers (`bg-accent/10` and similar)
  generated no CSS before, so many tints and borders were silently missing
- Shared components: buttons with loading state, form fields with labels, hints
  and errors, modals with focus trapping and a mobile bottom-sheet layout,
  confirmation dialogs for destructive actions, empty and error states with a way
  forward, skeleton loaders, avatars with initials fallback, images with a
  designed fallback, tabs, segmented controls and toasts
- Lining numerals in the display face so prices and times read clearly

**Salon console**
- New shared sidebar layout for both consoles, with a mobile drawer
- Dashboard rebuilt around real booking data instead of a bare list
- Bookings: day calendar with duration-sized appointments and working hours,
  week list, status filters with counts and search
- New Clients page, staff profiles with history, a clearer working-hours editor
- Destructive actions (delete, cancel, suspend, decline) now ask for confirmation

**Public site**
- Removed controls that did nothing: a favourite (heart) button, carousel arrows,
  a fixed "Date: Today" search field, language chips and a "Save" button
- Removed claims the product doesn't support, such as "pay online" and payment
  card logos; the site now says payment is taken at the salon
- The home page search now actually filters by city and salon type
- A guided booking form: service cards, stylist picker, date and time limited to
  the future, a running summary and a clear confirmation
- 404 and error pages in the same style

**Bugs fixed along the way**
- Deleting a staff member or service with working hours or links no longer fails
  with a server error; deleting one that has bookings is refused with a clear message
- Creating a salon no longer fails when the address can't be geocoded
- Mobile layouts no longer scroll sideways on the dashboard, platform console or
  partner requests
- Images that fail before the page becomes interactive now show their fallback
  instead of a broken-image icon

## Benefits

- Salon staff see the day at a glance and confirm requests in one click
- Owners get a dashboard that reflects what actually happened in their salon
- Clients see real prices, durations and stylists before they book
- The operator can onboard salons from partner requests without manual setup
- Consistent components make new screens quicker to build and keep the product coherent

## About the screenshots

The screenshots in `screenshots/` were captured from the running application
(production build) with Playwright, at 1440 px wide for desktop and as an
iPhone 13 for mobile. All salons, people, phone numbers and bookings shown are
fictional demo data created by `backend/scripts/seed_demo_data.py` and
`backend/scripts/seed_demo_activity.py`; demo client emails use `@example.com`.
No real customer data appears in them.

## Screenshot index

Each screen is in `screenshots/desktop/` (1440 px wide at 2x) and
`screenshots/mobile/` (iPhone 13). `screenshots.zip` contains both folders.

| File | Screen |
| --- | --- |
| `01-home.png` | Home page |
| `02-search.png` | Salon search with filters |
| `03-salon-page.png` | Salon page |
| `04-booking-form.png` | Booking form with a service selected |
| `05-list-your-salon.png` | "For business" application form |
| `06-salon-console-sign-in.png` | Salon console sign-in |
| `07-salon-dashboard.png` | Salon dashboard |
| `08-bookings-day-calendar.png` | Bookings: day calendar by stylist |
| `09-bookings-week-list.png` | Bookings: week list |
| `10-booking-details.png` | Booking details and actions |
| `11-clients.png` | Clients with booking history |
| `12-team.png` | Team profiles |
| `13-working-hours.png` | Working-hours editor |
| `14-services.png` | Service menu |
| `15-gallery.png` | Gallery manager |
| `16-page-content.png` | Page content editor with live preview |
| `17-platform-salons.png` | Platform console: salons |
| `18-platform-manage-salon.png` | Platform console: manage a salon |
| `19-partner-requests.png` | Platform console: partner requests |

The photos on public pages and sign-in screens are CC0 stock photos bundled with
the app (see `frontend/public/images/stock/CREDITS.md`); they illustrate the
product and are not photos of the listed demo salons.
