# Handoff: CeylonBellezza.lk — customer booking + salon owner dashboard UI

## Overview

Complete UI/UX design for **CeylonBellezza.lk**, an online booking platform for beauty
salons and barbershops in Sri Lanka. Two audiences in one visual system:

- **Customer web** — discover salons, browse services, pick a stylist and time slot, book, manage bookings.
- **Salon owner dashboard** — today's chairs, week calendar, services & pricing, team rosters, payments & reports, plus an on-the-floor mobile view.

14 screens total, desktop (1440) and mobile (390), including empty / loading / error states
and a design-token sheet.

## About the design files

The files in this bundle are **design references created in HTML** — prototypes that show
intended look, layout and behaviour. They are **not production code to copy directly**.

`CeylonBellezza.dc.html` is a single-file HTML design board: one React-rendered component
where every screen is a fixed-width "frame" laid out on a canvas. It uses inline styles
only, a small template DSL (`sc-for` / `sc-if`), and a `renderVals()` method that returns
all mock data.

**The task is to recreate these designs in the CeylonBellezza codebase's own environment**
— the existing Next.js frontend (`frontend/app/…`, `frontend/components/ui/…`, Tailwind)
against the FastAPI backend — using its established patterns, component library and data
layer. Do not port the DSL, the inline-style approach, or the mock data arrays. Read the
frames as specification; implement idiomatically.

## Fidelity

**High-fidelity.** Final colours, typography, spacing, radii, shadows and copy. Recreate
pixel-close using the codebase's existing component primitives; where a primitive doesn't
exist (time-slot chip, day-column calendar), build it to the spec in *Design tokens* and
*Components* below.

Two deliberate deviations to be aware of: the palette and type here are the CeylonBellezza
brand direction (emerald + champagne, Cormorant Garamond + DM Sans), which supersedes any
generic starter theme currently in the repo.

---

## Design tokens

### Colour

| Token | Hex | Use |
| --- | --- | --- |
| `forest-900` | `#0E3B32` | Primary. Headings, primary buttons, owner sidebar, dark panels |
| `emerald-700` | `#14574A` | Links, icons, secondary emphasis, "added" states |
| `emerald-100` | `#E8F0ED` | Tint fills, selected chips, avatar backgrounds, confirmed blocks |
| `champagne-500` | `#C9A34E` | Accent. Confirm CTA, stars, active progress, highlights |
| `champagne-100` | `#F3E9D2` | Badges, warning/pending surfaces |
| `cream` | `#FBF8F3` | Page ground (all frames) |
| `surface` | `#FFFFFF` | Cards, panels, table bodies |
| `sand-100` | `#F7F3EB` | Inset fills (search fields, note blocks, table headers) |
| `sand-200` | `#EFE9DE` | Disabled fills, grid lines, dividers |
| `border` | `#E9E2D6` | Card borders |
| `border-strong` | `#DED5C6` | Input and secondary-button borders |
| `divider` | `#EAE2D5` | Header / top-bar rules |
| `charcoal` | `#1E2422` | Body text, text on champagne |
| `slate-600` | `#4A544F` | Nav labels, body-secondary |
| `slate-500` | `#6B7570` | Meta text |
| `slate-400` | `#8A938E` | Overlines, placeholders |
| `disabled-text` | `#A9A29A` / `#B3ADA4` | Disabled labels, struck-through slots |
| `success` | `#2F7D5F` | Available, positive delta |
| `alert` | `#A6412F` | Cancel, errors, negative delta, "now" line |
| `alert-100` | `#F7E4DE` | Error surfaces, cancelled blocks |
| `alert-border` | `#E9C9BE` | Error card border |
| `sage` | `#7A8A5E` | Third series colour in charts only |
| Canvas ground | `#E4DCCE` | Board background behind frames (not part of the app) |

Text on tinted surfaces: `#5E4715` / `#7A5A18` on champagne-100, `#7A2F20` on alert-100,
`#0E3B32` on emerald-100.

### Typography

- **Display / headings:** `Cormorant Garamond`, weight 600 (700 for brand mark and big numerals). Line-height 1.0–1.15, letter-spacing −0.01em to −0.02em at large sizes.
- **Body / UI:** `DM Sans`, 400 / 500 / 700.

| Role | Size / line-height | Family & weight |
| --- | --- | --- |
| Hero (desktop) | 62px / 1.04 | Cormorant 600 |
| Page display | 46–52px / 1.02–1.05 | Cormorant 600 |
| Section heading | 40px / 1.05 | Cormorant 600 |
| Sub-heading | 32px / 1.1 | Cormorant 600 |
| Panel title | 26px / 1.1 | Cormorant 600 |
| Card title | 23–24px / 1.15 | Cormorant 600 |
| Big numeral (KPI) | 36–38px / 1 | Cormorant 700 |
| Body large | 17–19px / 1.6–1.7 | DM Sans 400 |
| Body | 15px / 1.5 | DM Sans 400 |
| UI label | 15px bold | DM Sans 700 |
| Meta | 13px / 1.4 | DM Sans 400 |
| Micro | 11–12px | DM Sans 400/700 |
| Overline | 11–12px, +0.10–0.16em, uppercase | DM Sans 700 |

Mobile hero drops to 36px; mobile section headings 25–26px. Never below 11px, and never
below 13px for anything a user must read to act.

### Spacing, radius, elevation

- Spacing rhythm: 4 / 6 / 9 / 12 / 14 / 18 / 22 / 26 / 32 / 44 / 56 / 80.
- Desktop frame gutter: 44px (32px inside the owner shell's content column).
- Radii: `12` small inset · `16` chip/tile · `20` card · `22–24` panel · `28` frame · `38–40` phone shell · `999px` all buttons, inputs, tags, slot chips.
- Shadows: `0 4px 14px rgba(30,36,34,.07)` sm · `0 14px 34px rgba(30,36,34,.13)` md · `0 22px 60px rgba(30,36,34,.16)` frame/lg · `0 16px 44px rgba(30,36,34,.12)` floating search bar.

### Accessibility rules baked into the design

- **Every interactive element has `min-height: 44px`** (buttons, nav rows, slot chips, checkboxes rows, tab pills, bottom-nav items). Icon buttons are 44×44 or 48×48; a few decorative-only 34–40px circles exist inside cards and must gain padding to reach 44 if made interactive.
- Body copy never uses `champagne-500` on cream — use `#7A5A18` or darker.
- Focus ring: `outline: 2px solid #C9A34E; outline-offset: 2px` (never the browser default).
- Buttons and nav items are **fluid-width pills with fixed min-height**, so Sinhala and Tamil strings (~30–45% wider) expand without breaking layout. Never fix a button's width, never truncate a label to one line, and keep icon+label gaps at 8–9px.

### Locale rules

- Currency: `Rs. 3,500` — `Rs.` + non-breaking space + thousands separator. Never `LKR` inline, never decimals.
- Time: 12-hour with meridiem — `3:00 PM`, ranges as `3:00 – 4:45 PM`.
- Dates: `Fri 28 Aug` short, `Friday, 28 August 2026` long, `28 Aug 2026` in tables.
- Phone: `+94` prefix rendered as a separate muted span, then `77 123 4567`. Validation message: "Enter a 9-digit Sri Lankan mobile number".
- Duration always in minutes: `45 min`, `150 min`. Totals as `Total · 105 min`.

---

## Screens / views

### Customer

#### 1. Landing (desktop 1440 · `frontend/app/page.tsx`)

- Sticky-feel top nav, 20px/44px padding, cream, bottom rule `#EAE2D5`: brand mark left (Cormorant 700, 25px, `.lk` in champagne), links `Salons / Services / Offers / For business` at 15px `#4A544F`, right side `List your salon` text link + forest pill `Sign in`.
- Hero: 520px tall, radius 24, full-bleed photo with a 102° gradient scrim `rgba(14,59,50,.92) → .72 at 44% → .12 at 78%`. Copy block inset 64/56: champagne overline of cities, 62px Cormorant headline (max 600px), 18px body at 82% cream (max 470px). Scrim and text are `pointer-events: none` so the photo slot stays reachable.
- **Search bar** overlaps the hero by −58px, inset 56px each side: white card, radius 22, `0 16px 44px` shadow, padding 18, `grid-template-columns: 1.3fr 1fr 1fr auto`, gap 14. Three fields (Service / Location / Date) each an overline label + 44px-tall row with a champagne 18px icon; vertical `1px #EFE9DE` dividers between the first three. Submit: champagne pill, 56px, `Search salons`, 16px bold charcoal.
- Trust row: 4 items, 38px gap, 14px `#4A544F`, emerald icons — verified salons, instant confirmation, free cancellation up to 4 h, and `4.8 average from 26,400 reviews`.
- **Service categories:** heading + "All categories →", 6-up grid, gap 20. Card = white, radius 20, 132px photo, then 23px Cormorant name, 13px description, 12px champagne bold count.
- **Featured this week:** heading + prev/next 44px circle buttons (prev outlined, next forest). 4-up grid, gap 22. Card = 172px photo with a translucent rating pill top-left (star + score) and a 36px heart circle top-right; body has 24px name, pin + `area · distance`, emerald-100 tags, then a top-ruled footer with `From / Rs. …` left and `Next slot / Today 5:15 PM` (success green, bold) right.
- **How it works:** full-width forest panel, 66/100 padding, 40px cream heading, 3 columns gap 56. Each step is a 62px champagne-outlined circle with a Cormorant numeral, 27px title, 15px body at 70% cream.
- **Testimonials:** 3-up, gap 22. White card radius 22, padding 28: five 15px champagne stars, 22px Cormorant quote in charcoal, then 40px emerald-100 initials circle + name + meta.
- **Footer:** charcoal `#1E2422`, 56/100 padding, `1.4fr 1fr 1fr 1fr`. Brand + one-line description + three language pills (English active, සිංහල / தமிழ் at 50% opacity), then Discover / For salons / Company columns (champagne overline headings, 14px links at 62% cream), then a top-ruled bottom bar with copyright and `Payments by PayHere · Visa · Mastercard · eZ Cash`.

#### 2. Landing (mobile 390)

Status bar 44px → 300px hero (vertical scrim `rgba(14,59,50,.55) → .9`, brand + hamburger top, 36px headline bottom) → white search card overlapping −26px with a full-width service field, a 2-up Location/Today row, and a 50px champagne `Search` → 3-up category tiles (88px min, 30px emerald-100 circle + 13px name) → "Near you" list: 20px-radius card, 88px thumb, name + inline star, `area · distance`, price + emerald-100 next-slot pill → bottom tab bar (Explore / Bookings / Saved / Account, 21px icons, 11px labels, active forest).

#### 3. Search results (desktop 1440)

- Top bar: brand, then a **single 52px pill** containing service · location · date separated by 22px hairlines with a forest `Update` button inset at the right end; heart + `TP` avatar at far right.
- Body grid `300px 1fr`, gap 32, padding 32/44.
- **Filter sidebar** (white card radius 20, padding 22): `Filters` + `Clear all`; sections separated by 20px padding + `1px #EFE9DE` — Availability (3 checkbox rows, 22px rounded squares, first checked forest), Price range (Rs. 1,000 / Rs. 25,000 labels, 6px track with a champagne selected span and two 20px white handles), Rating (three 44px pills, `4.5+` active forest), Service type (6 wrapping pills, `Hair` active emerald-100 with emerald border), Location (sand-100 pill, pin icon, "Within 5 km of Colombo 07"). Below it a 200px map card with a floating cream `Show 24 on map` pill.
- **Results header:** 36px Cormorant `Hair colour in Colombo 07`, 15px `24 salons available today · sorted by recommended`, and a `Recommended ▾` sort pill.
- **Result card** (white, radius 22, padding 16, `display: flex`, gap 20): 250×180 photo radius 16 with an optional champagne promo badge (`20% off colour`, `New`); right column has 27px name, a meta row of star+rating+(reviews) / area / distance, sand-100 service tags, then a bottom row — `Starting from` price and `Next available` with up to three 44px outlined time chips in emerald — and a forest `Book now` pill (48px, padding 0 30) pushed right with `margin-top: auto`.

#### 4. Salon profile (desktop 1440)

- Nav gains an in-page tab row (`Services` active: forest bold with a 2px champagne underline) and a right side of outlined `Save` + champagne `Book now`.
- **Gallery:** `grid-template-columns: 2fr 1fr 1fr`, two 150px rows, gap 12; first cell spans both rows; last cell carries a `rgba(14,59,50,.5)` scrim with `+18 photos`.
- Body grid `1fr 380px`, gap 40.
- Left: badge row (`Verified` forest, `Top rated 2026` champagne-100), 52px name, meta row (star + 5.0 + 421 reviews, address, `Open until 8:00 PM` in success green), 17px description max 620px.
- **Services:** 32px heading, category pill row (44px), then a white radius-22 list. Each row: name (17px bold) + note (14px slate), a fixed 92px clock+duration cell, a 110px right-aligned price, and a 44px outlined forest `Add`. Rows divided by `1px #EFE9DE`; final row is a `Show all 34 services ↓` link.
- **Team:** 4-up cards, 88px circular avatar centred, name, role, and a sand-100 rating pill.
- **Reviews:** summary card `200px 1fr` — 64px Cormorant score, five stars, count; right side five bars (`5 star … 1 star`, 8px track, champagne fill, count right). Then 2-up review cards: initials circle, name, `service · when`, inline score, 15px body.
- **Right rail (sticky, top 24):** forest **booking summary** (champagne overline, two service lines, ruled total with 32px Cormorant `Rs. 10,400`, champagne 52px `Continue to booking`, fine print "Pay at salon or online via PayHere"); white **opening hours** card (today bold charcoal, rest slate, `Closed` muted); 200px map; contact card with phone and address rows.

#### 5. Booking flow — 4 steps (mobile 390) + step 3 desktop

Shared mobile chrome: white header with a 40px back circle, `Step N of 4` overline, 24px Cormorant title, and a **4-segment progress bar** (5px, gap 6, completed segments champagne, remaining `#EAE2D5`). Sticky white footer with a summary line and a 52px primary pill.

1. **Select services** — horizontal category pills (`Hair` active forest), service rows in white radius-18 cards with a 44px toggle circle on the right (forest + check when selected, outlined + plus when not). Footer shows `2 services · 105 min` over a 22px total and a `View summary` link; CTA `Continue to stylist`.
2. **Choose stylist** — `Any available` is a promoted emerald-100 card with a 2px emerald border, 52px forest circle, "Widest choice of times · recommended", and a check; below, overline `Or pick a professional` and rows with 52px circular avatar, name, `role · speciality`, inline star rating.
3. **Date & time** — month label with prev/next 36px circles, a 5-day strip (60px min, selected forest with cream text, past days muted `#C3BCB2`, closed day sand-100), then slot groups (`Morning` / `Afternoon` / `Evening`, champagne clock icon) as a 4-column grid of 44px pills: default = white/outlined/emerald text, **selected = forest fill + cream**, **unavailable = `#EFE9DE` fill, `#B3ADA4` text, `line-through`**. Footer echoes `Fri 28 Aug · 3:00 PM · Nimali`.
4. **Your details** — booking summary card (thumb, salon, `area · date, time`, ruled service lines, bold total), then Full name field, **Mobile number** field in the focused state (2px champagne border, muted `+94` prefix, inline emerald-100 `Verified` chip), and Payment as two 50px选 cards — `Pay at salon` selected (2px emerald border, emerald-100) vs `Pay online · PayHere`. Footer fine print "Free cancellation until 11:00 AM on 28 Aug" above a champagne `Confirm booking · Rs. 10,400`.

**Step 3 desktop** replaces the mobile chrome with a wizard strip in the top bar: four numbered 30px circles joined by 44px rules — completed emerald `#14574A`, **current champagne**, upcoming `#EFE9DE` with muted text — plus `Save & exit`. Content grid `1fr 400px`: a 44px question headline, a full month calendar (7 columns, 52px cells, selected day forest, past days `#C3BCB2`, and a 5px availability dot per day — success = good, champagne = few left, `#D8CFC0` = fully booked, with a legend), then a day panel with All day / Morning / Afternoon / Evening filters and 7-column slot grids at 48px. Sticky right rail: salon, per-service lines with stylist and duration, a sand-100 block confirming `Fri 28 Aug · 3:00 PM / Ends around 4:45 PM`, ruled total, forest CTA, and "You won't be charged now · free cancellation up to 4 h before".

#### 6. Confirmation (mobile 390)

Forest upper section: 82px champagne circle with a charcoal check, 38px `You're booked.`, "A confirmation SMS is on its way to +94 77 123 4567", and a translucent pill `Ref CB-2026-084217`. Cream sheet with radius `32 32 0 0` holds the booking card (thumb, salon, address, two sand-100 tiles `When` / `With`, ruled `Pay at salon` + total), then a forest `Add to calendar` with a champagne calendar icon, a 2-up `Call salon` / `Directions` row, and a centred `Reschedule` (emerald) / `Cancel booking` (alert) pair — both 44px tall.

#### 7. Customer account (desktop 1440)

Top bar with champagne `Book again` + avatar. Grid `270px 1fr`, gap 36. Left: profile card (84px circular avatar, 24px name, phone, champagne-100 `Gold member` badge) and a nav card of 46px rows (`Upcoming` active emerald-100, counts right-aligned). Right: **Upcoming** — 40px Cormorant heading, then cards with a 76px forest date tile (champagne month over a 30px numeral), 76px thumb, salon name + status chip (`Confirmed` emerald-100, `Pay at salon` champagne-100), services, `time · stylist · Ref`, and a right column of total + `Reschedule` / `Details` buttons. **Past bookings** — a white list of 56px-thumb rows with services + date, an inline rated score, right-aligned total, and a forest `Rebook`. **Favourite salons** — 3-up cards, 112px photo with a filled alert-coloured heart, name, `area · N visits`, and an outlined `Book`.

#### 8. States

- **Empty (no favourites):** 96px emerald-100 circle with an emerald heart, 28px `Nothing saved yet`, 15px explanation max 300px, forest `Explore salons`.
- **Loading (salon card skeleton):** 96px thumb + three bars, each a shimmering `linear-gradient(90deg,#EFE9DE 8%,#F7F3EB 24%,#EFE9DE 40%)` at `background-size: 420px 100%` animated by `@keyframes shimmer { 0% { background-position:-420px 0 } 100% { background-position:420px 0 } }` over 1.4s linear infinite; three static `#F1EBE0` tag pills; caption "Finding salons near Colombo 07…".
- **Error (no slots available):** white card with `1px #E9C9BE` border — 44px alert-100 circle with an alert icon, 25px `Fully booked on Fri 28 Aug`, explanation naming the required 105-minute gap, then two sand-100 alternative rows (next day same stylist / same day different stylist) each with a `Pick` action, and an outlined `Notify me if a slot opens`.

### Salon owner

Shared app shell: `grid-template-columns: 248px 1fr`. **Sidebar** is forest `#0E3B32`, padding 26/18: brand mark, a salon switcher (translucent `rgba(251,248,243,.08)` card, 38px logo, name + area, chevron), then 44px nav rows — active row `rgba(251,248,243,.12)` with cream bold text, inactive `rgba(251,248,243,.72)` — with champagne count badges on Appointments and Reviews, and a pinned `Listing health 92%` card at the bottom. **Top bar** is white with a `1px #EAE2D5` rule, a 32px Cormorant title + meta line left, and actions right (search pill, 44px bell with an alert dot, champagne `New booking`).

#### O1. Dashboard — today at a glance

Greeting + `Friday, 28 August 2026 · open 9:00 AM – 8:00 PM`. Four **KPI cards** (white, radius 20, padding 20): overline label, 36px Cormorant value with an inline coloured delta (success or alert), 13px sub-line — Bookings today 18 / Revenue today Rs. 84,600 / Chair utilisation 76% / No-shows this week 2.

Content grid `1fr 340px`, gap 22.

**Today's chairs** (white panel radius 24): title + "Drag a block to reschedule · click a gap to add", and Day / Week / List pills. Header row `78px repeat(4, 1fr)` gives each staff member a 34px initials circle, name and `N booked`, ruled below. The grid body repeats those columns: the first column is 11 hour labels at 64px each (9:00 AM – 7:00 PM, `translateY(-6px)` so the label sits on the line); each staff column is a 704px-tall `position: relative` track with `repeating-linear-gradient(to bottom, #FBF8F3 0 63px, #EFE9DE 63px 64px)` hour rules and radius 14. **Appointment blocks** are absolutely positioned (`top`/`height` in px, `left/right: 5px`), radius 12, padding 8/10, with a 3px left border and a 12px bold title over an 11px meta line at 72% opacity:
- Confirmed — `#E8F0ED` / border `#14574A` / text `#0E3B32`
- Selected or focus booking — `#0E3B32` / cream text
- Unconfirmed or hold — `#F3E9D2` / border `#C9A34E` / text `#5E4715`
- Cancelled — `#F7E4DE` / border `#A6412F` / text `#7A2F20`
- Break — `#EFE9DE` / border `#D8CFC0` / text `#6B7570`

A 2px alert line across all columns marks **now** (3:00 PM → `top: 384px`). A legend below repeats all five states plus the now-line.

Right rail: forest **Next up** card (three translucent rows — `time · customer`, champagne total, service list, stylist, and a payment chip `Paid online` emerald-100 / `Pay at salon` champagne-100); white **Requests** card with a champagne `3 waiting` badge and per-request `Accept` (forest) / `Decline` (outlined) 44px pair; white **Needs attention** card of three tinted advisory blocks (champagne-100, alert-100, sand-200).

#### O2. Calendar — week view with appointment drawer

Top bar: `25 – 31 August`, prev/next 40px circles, `Today` pill; right side `All staff ▾`, outlined `Block time off`, champagne `New booking`.

Content splits `1fr 356px`. Left: a 7-up day header strip (dow, 28px Cormorant date, `N bookings`, and a 5px champagne utilisation bar), then the week grid `68px repeat(7, 1fr)` on the same 64px/hour, 704px tall geometry as O1 — today's column carries a `1px #0E3B32` border, blocks shrink to 10px titles and 9px meta.

Right: **appointment drawer** on white with a left rule — `Appointment` overline + 34px close, `Confirmed` chip, 30px customer name, `Ref … · 12 visits`, a sand-100 block with calendar / stylist+chair / phone rows, ruled service lines and total, `Payment: Pay at salon` in `#7A5A18`, a sand-100 **customer note** block, then forest `Mark as arrived`, a 2-up `Reschedule` / `Message`, and a centred alert `Cancel appointment`.

#### O3. Services & pricing

Title + `34 services across 6 categories · 31 visible to customers`; actions `Bulk price update` (outlined) and champagne `Add service`. A filter pill row (`All 34` active, per-category counts, plus a **dashed** `Hidden 3` pill).

Grid `1fr 340px`. Left: one block per category — 26px Cormorant heading + `Reorder` link, then a white radius-22 table. Header row is sand-100, 11px uppercase, columns `1fr 96px 130px 110px 96px 88px` = Service / Duration / Price / Assigned / Bookings / Live. Body rows 17px padding, `1px #EFE9DE` dividers: 15px bold name, duration, right-aligned 16px bold price, assigned-staff count, monthly bookings, and a **48×28 toggle** — on = emerald `#14574A` with the 22px knob right, off = `#E4DCCE` with the knob left.

Right: sticky **Edit service** panel — name field, a 2-up Duration / Price row where **Price is the focused state** (2px champagne), an `Who can perform it` chip set (two emerald-100 staff chips + a dashed `+ add`), a 3-up buffer segmented control (`0` / `15 min` active forest / `30 min`), a sand-100 row with `Require patch test` + toggle + "Blocks booking within 48 h", a forest `Save changes`, and a centred alert `Delete service`.

#### O4. Team & rosters

Title + `4 professionals · week of 25 August`; `Copy last week` and champagne `Invite staff`.

Four **staff cards** (52px circular avatar, name, role, ruled footer with star rating and a `Manage` link). Then a **weekly roster** panel: grid `210px repeat(7, 1fr)`, gap 9 — a header row of `DOW NN`, then one row per staff member using `display: contents` so the name cell and seven 48px shift cells share the parent grid. Cell states: working `#E8F0ED` / `#0E3B32`, extended or weekend `#0E3B32` / cream, off `#EFE9DE` / `#A9A29A`; label is the shift range (`9-6`, `8-9`, `Off`). Legend below. Caption: "Tap a cell to edit shift hours".

Bottom 2-up: white **Commission & targets** (per-staff row with initials circle, name, right-aligned earnings, and a sub-line `N jobs · 10% commission · rating X`) and a forest **Time-off requests** card (two translucent request blocks with name, duration chip, dates + impact, and champagne `Approve` / outlined `Decline`).

#### O5. Payments & reports

Title + `March – August 2026 · all channels`; `Last 6 months ▾` and outlined `Export CSV`.

Four KPI cards — the first is **forest-filled** (champagne overline, 38px cream value `Rs. 3.16 M`, "+51% vs July · best month yet"), the other three white (Avg. ticket Rs. 5,940 / Repeat rate 64% / PayHere payout Rs. 214,300).

Grid `1fr 380px`. Left: **Monthly revenue** — a 280px-tall 6-column bar chart, bars forest with radius `14 14 0 0`, heights as a percentage of the track, value label above each bar and month below. Right column: **How guests pay** (three labelled 9px bars — PayHere online 48% forest, Cash at salon 37% champagne, Card at salon 15% sage — each with an amount) and **Top services** (five rows of name + amount, a 7px champagne bar, and a booking count).

#### O6. Owner on the floor (mobile 390) — two frames

- **Today:** forest upper block with `Bellezza Studio` overline, 30px `Friday, 28 Aug`, a 42px bell, and three stat tiles (Bookings 18 / Revenue 84.6k on translucent, **Waiting 3 on champagne**). Cream sheet radius `32 32 0 0`: `Up next` + `Full day` link, three rows (62px emerald-100 time tile, customer, services, payment chip + stylist, right-aligned total), then a champagne-100 block "3 requests waiting" with a forest `Review all`. Bottom tab bar: Today / Bookings / Reports / Salon.
- **Walk-in:** back circle + `Walk-in` title, a champagne-100 hint "Dinesh is free from 3:15 PM — 35 min gap", then Customer mobile (focused champagne field with muted `+94`), Service select, a Staff pill pair (`Dinesh R.` active), and a 3-up start-time grid (`3:15 PM` selected forest). Sticky footer: `40 min · ends 3:55 PM` + `Rs. 2,800` over a champagne `Add to today's schedule`.

---

## Interactions & behaviour

- **Search → results:** submitting the hero search navigates to results with service, location and date as query params; the results top bar renders those three values inline and `Update` re-runs the query.
- **Filters** apply immediately (no Apply button) and are reflected in the result count line. `Clear all` resets to defaults. Price range is a two-handle slider; Rating is single-select; Service type is multi-select.
- **Service selection** is multi-select and accumulates a running total and total duration, shown in the sticky footer / right rail on every subsequent step. Adding a service switches its row to the "Added" treatment (emerald-100 row, emerald filled button with a check).
- **Stylist step:** `Any available` is pre-selected; choosing a named professional narrows the slot set in step 3 and the header of step 3 reads "Showing availability for {name} · {N} minutes needed".
- **Slot availability** must respect the summed duration plus the per-service buffer: a slot is bookable only if a continuous gap of that length exists. Unavailable slots stay visible, disabled and struck through — never hidden.
- **No-slots error** is shown in place of the slot grid when zero bookable slots exist for the chosen day + stylist, and must offer at least two computed alternatives (same stylist next available day, same day alternative stylist) plus a notify-me subscription.
- **Auth:** phone/OTP is primary. The mobile field verifies inline (chip flips to `Verified`); OTP entry is a modal or its own step before confirmation. Signed-in users skip name entry.
- **Payment:** two options, pay-at-salon default. Choosing PayHere hands off to their redirect flow and returns to the confirmation screen with the reference.
- **Confirmation** shows the reference immediately, fires the SMS, and exposes add-to-calendar (ICS), call, directions, reschedule and cancel. Cancel is only free until 4 h before the slot — after that show the fee in a confirm dialog.
- **Owner calendar:** blocks are draggable to reschedule (drop snaps to 15-minute increments and re-validates staff availability); clicking empty grid opens the new-booking sheet pre-filled with that staff member and time; clicking a block opens the drawer. The now-line position derives from current time and should update on an interval.
- **Requests** accept/decline immediately and decrement the sidebar badge; declining prompts for an optional reason sent by SMS.
- **Service toggles** publish or hide a service from the customer-facing profile without deleting it.
- **Roster cells** open a shift editor; changes must warn when existing bookings fall outside the new shift.
- Transitions: 150–200 ms ease for hover and chip selection; 250 ms for drawer and sheet entry. Nothing needs a spring or a bounce.
- Hover states: cards lift to the `md` shadow; outlined buttons fill with a 6–8% accent tint; forest buttons darken; slot chips gain an emerald border. Pressed states go one step darker (`#0A2E27` on forest, `#B8892F` on champagne).
- **Responsive:** the desktop frames are 1440 designs; the natural breakpoints are ≥1280 (as drawn), 1024–1279 (right rails drop below content, result cards keep the horizontal split), 768–1023 (single column, filters become a bottom sheet), <768 (the mobile frames). Owner sidebar collapses to icons at 1024 and to the bottom tab bar at 768.

## State management

Customer booking flow needs a single booking draft object, persisted (session or localStorage) so a refresh mid-flow doesn't lose it:

```
draft = {
  salonId, serviceIds[], staffId | "any",
  date, slotStart,            // ISO + 12h display derived
  totalMinutes, totalLKR,     // derived from serviceIds
  customer: { name, phone, verified },
  payment: "salon" | "payhere",
  step: 1..4
}
```

Plus per-screen state: search query (service, location, date), filter set, sort, results page, gallery index, favourite toggles, and the OTP verification flag.

Owner dashboard needs: current view (day / week / list), selected date or week range, staff filter, selected appointment id (drawer open), drag-in-progress block, requests queue, service being edited, roster week, report date range.

Data the backend must supply: salon list with distance and next-available slot; salon detail with services, staff, reviews, rating breakdown, hours; availability for (salon, staff, date, duration); booking create/cancel/reschedule; owner day and week schedules; services CRUD; staff and roster CRUD; time-off requests; revenue aggregates by month, service, payment channel and staff.

## Assets

- **Photography** is not included. Every photo in the design is a drop-in placeholder (`<image-slot>` in the prototype) with a caption describing the intended shot: salon interiors in warm daylight, styling chairs, colour bar, treatment room, reception, per-category imagery, staff portraits, and two map previews. Replace with real salon photography; keep the rounded corners and the gradient scrims where specified.
- **Icons** are inline SVG in the Lucide style at `stroke-width: 2.75`, `stroke-linecap/linejoin: round`. Use the real Lucide set in implementation: search, map-pin, calendar, clock, star (filled), heart, shield-check, phone, chevron-left/right/down, plus, check, x, bell, alert-circle, refresh-cw, home, user, menu, bar-chart. Stars are filled `#C9A34E`; all other icons take the local text or accent colour.
- **Fonts:** Cormorant Garamond (400/500/600/700 + italic) and DM Sans (400/500/700) — Google Fonts.
- No logo file exists yet; the brand mark is set type — `CeylonBellezza` in Cormorant 700 with `.lk` in champagne.

## Files

- `CeylonBellezza.dc.html` — the full design board: all 14 frames plus the token sheet. Open in a browser. Mock data lives in the `renderVals()` method of the script at the bottom of the file; markup is the `<x-dc>` body.
- `image-slot.js` — the placeholder-image web component the prototype uses for photos. Not needed in production.

Frame order in the file: owner section first (`O1`–`O6`), then the customer section (`01`–`08`).
