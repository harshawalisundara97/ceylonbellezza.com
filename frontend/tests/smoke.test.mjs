// Starts the built site against a small stand-in API and checks that the main pages answer correctly.
// Run `npm run build` first, without NEXT_PUBLIC_API_URL set, then `npm test`.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { after, before, test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";

const HOST = "127.0.0.1";
const SALON = {
  id: "1",
  slug: "test-salon",
  name: "Test Salon",
  rating: 4.5,
  review_count: 1,
  category: "unisex",
  city: "Kandy",
  address: "1 Test Road",
  phone: "011 234 5678",
  latitude: null,
  longitude: null,
  template_settings: {},
  starting_price: 1500,
  services: [{ id: "2", name: "Haircut", description: null, category: "Hair", price: 1500, duration_minutes: 30, options: [] }],
  staff: [],
  gallery: [],
  content: {},
  takes_online_bookings: true,
  booking_rules: { notice_hours: 4, days_ahead: 30, change_notice_hours: 24, confirms_automatically: false },
  promotions: [{ name: "New Year", percent: 20, amount: null, service_name: null, last_day: "2027-01-31", once_per_client: false }],
  packages: [{ name: "Five cuts", service_name: "Haircut", visits: 5, price: 8000, valid_days: 180 }],
  opening_hours: [{ day_of_week: 0, start_time: "09:00", end_time: "18:00" }],
};

const api = createServer((request, response) => {
  const found = {
    salons: [{ ...SALON, matching_services: [], distance_km: null }], total: 1, page: 1, pages: 1,
    cities: [{ name: "Kandy", count: 1 }], lowest_price: 1500, highest_price: 1500,
  };
  const body = {
    "/search": found, "/salons": [SALON], "/salons/test-salon": SALON,
    "/salons/test-salon/reviews": {
      total: 1,
      reviews: [{ id: "9", author: "Jane", rating: 4, comment: "Very kind", service_name: "Haircut", created_at: "2026-12-01T10:00:00Z" }],
    },
  }[request.url.split("?")[0]];
  response.writeHead(body ? 200 : 404, { "Content-Type": "application/json" });
  response.end(JSON.stringify(body ?? { detail: "Salon not found" }));
});
const sites = [];
let apiPort;
let base;

async function listen(server) {
  await new Promise((resolve, reject) => server.once("error", reject).listen(0, HOST, resolve));
  return server.address().port;
}

async function get(path) {
  const response = await fetch(base + path);
  return { status: response.status, html: await response.text() };
}

/** Starts the built site on a free port and answers with its address once it responds. */
async function start(apiPort, env = {}) {
  const probe = createServer();
  const port = await listen(probe);
  await new Promise((resolve) => probe.close(resolve));

  const child = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start", "-H", HOST, "-p", String(port)], {
    env: { ...process.env, NEXT_PUBLIC_API_URL: `http://${HOST}:${apiPort}`, ...env },
    stdio: ["ignore", "ignore", "inherit"],
  });
  sites.push(child);
  for (let attempt = 0; attempt < 120 && child.exitCode === null; attempt++) {
    const ready = await fetch(`http://${HOST}:${port}/join`).then(() => true, () => false);
    if (ready) return `http://${HOST}:${port}`;
    await sleep(500);
  }
  throw new Error("The site did not start. Run `npm run build` first.");
}

before(async () => {
  apiPort = await listen(api);
  base = await start(apiPort);
});

after(() => {
  for (const site of sites) site.kill();
  api.close();
});

test("home page lists salons from the API", async () => {
  const { status, html } = await get("/");
  assert.equal(status, 200);
  assert.match(html, /Test Salon/);
});

test("salon page shows the salon named in the address", async () => {
  const { status, html } = await get("/salons/test-salon");
  assert.equal(status, 200);
  assert.match(html, /<title>Test Salon, Kandy/);
  assert.match(html, /Haircut/);
  assert.match(html, /20% off/);
  assert.match(html, /Five cuts/);
});

test("unknown salons and unknown addresses answer 404", async () => {
  assert.equal((await get("/salons/nope")).status, 404);
  assert.equal((await get("/nope")).status, 404);
});

test("search, sign-in, console and platform pages open", async () => {
  const paths = [
    "/search", "/join", "/booking", "/forgot-password", "/reset-password",
    "/admin/login", "/admin/account", "/admin", "/admin/bookings", "/admin/clients", "/admin/services", "/admin/staff", "/admin/gallery", "/admin/content",
    "/platform/login", "/platform/account", "/platform", "/platform/leads", "/platform/activity", "/platform/reviews", "/platform/reports", "/account", "/admin/profile", "/admin/sign-ins", "/admin/sales", "/admin/products", "/admin/offers", "/admin/expenses", "/admin/reports", "/admin/commission",
  ];
  for (const path of paths) assert.equal((await get(path)).status, 200, path);
});

test("every page sends the security headers", async () => {
  for (const path of ["/", "/admin/login", "/nope"]) {
    const { headers } = await fetch(base + path);
    const policy = headers.get("content-security-policy") ?? "";
    assert.match(policy, /default-src 'self'/, path);
    assert.match(policy, /frame-ancestors 'none'/, path);
    assert.match(policy, /connect-src 'self' http/, path);
    assert.doesNotMatch(policy, /unsafe-eval/, path);
    assert.equal(headers.get("x-content-type-options"), "nosniff");
    assert.equal(headers.get("x-powered-by"), null);
    assert.ok(headers.get("referrer-policy"));
  }
});

test("search engines get the salon's facts, a sitemap and a picture", async () => {
  const { html } = await get("/salons/test-salon");
  const facts = JSON.parse(html.match(/<script type="application\/ld\+json">(.*?)<\/script>/s)[1]);
  assert.equal(facts["@type"], "BeautySalon");
  assert.equal(facts.address.addressLocality, "Kandy");
  assert.equal(facts.aggregateRating.ratingValue, 4.5);
  assert.equal(facts.openingHoursSpecification[0].dayOfWeek, "Monday");
  assert.equal(facts.description, undefined);
  assert.match(html, /<link rel="canonical" href="[^"]+\/salons\/test-salon"/);
  assert.match(html, /<meta property="og:image" content="http/);
  assert.match(html, /Very kind/);

  const sitemap = await get("/sitemap.xml");
  assert.equal(sitemap.status, 200);
  assert.match(sitemap.html, /<loc>[^<]+\/salons\/test-salon<\/loc>/);
  assert.match((await get("/robots.txt")).html, /Disallow: \/admin[\s\S]*Sitemap: http/);

  const picture = await fetch(`${base}/opengraph-image`);
  assert.equal(picture.headers.get("content-type"), "image/png");
});

test("text written by a salon cannot break out of the structured data", async () => {
  const name = SALON.name;
  SALON.name = "</script><script>alert(1)</script>";
  try {
    assert.doesNotMatch((await get("/salons/test-salon")).html, /<script>alert\(1\)/);
  } finally {
    SALON.name = name;
  }
});

test("a language is offered only once it is reviewed", async () => {
  const inSinhala = (site) => fetch(`${site}/salons/test-salon`, { headers: { Cookie: "language=si" } }).then((response) => response.text());
  const live = await inSinhala(base);
  assert.match(live, /<html lang="en"/);
  assert.doesNotMatch(live, /සිංහල/);
  const draft = await inSinhala(await start(apiPort, { DRAFT_LANGUAGES: "1" }));
  assert.match(draft, /<html lang="si"/);
  assert.match(draft, /<option[^>]*>සිංහල/);
});
