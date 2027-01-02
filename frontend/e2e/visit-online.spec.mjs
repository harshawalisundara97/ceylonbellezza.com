import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { expect, test } from "@playwright/test";
import { callAsOwner, signIn } from "./helpers.mjs";

const SALON = "/salons/negombo-hair-studio";
const id = randomUUID().slice(0, 6);
const NAMES = ["Cut", "Colour", "Mask", "Blow-dry", "Manicure", "Pedicure"].map((name) => `${name} ${id}`);
const [CUT, COLOUR, MASK] = NAMES;
const [ANN, BEA] = [`Ann ${id}`, `Bea ${id}`];

test.use({ contextOptions: { reducedMotion: "reduce" } });

test.beforeAll(async ({ browser }) => {
  test.setTimeout(90_000);
  const page = await browser.newPage();
  await signIn(page, "owner@negombohair.lk");
  await callAsOwner(page, "/hours", "PUT", { days: [0, 1, 2, 3, 4, 5, 6].map((day_of_week) => ({ day_of_week, start_time: "09:00", end_time: "18:00" })) });
  const add = async (name) => (await callAsOwner(page, "/services", "POST", { name, description: "", category: "hair", price: 1000, duration_minutes: 30 })).id;
  const ids = await Promise.all(NAMES.map(add));
  const hire = (name, service_ids) => callAsOwner(page, "/staff", "POST", { name, bio: "", photo_url: null, service_ids });
  await Promise.all([hire(ANN, ids.slice(0, 1)), hire(BEA, ids.slice(1))]);
  await page.close();
});

test("a client books several services on a phone and sees them all", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  const shot = (name, target = page) => process.env.SHOTS && target.screenshot({ path: `${process.env.SHOTS}/online-${name}.png`, animations: "disabled" });
  const noSideways = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.goto(SALON);
  const form = page.getByRole("region", { name: "Book an appointment" });
  const service = (name) => form.getByRole("checkbox", { name: new RegExp(name) });

  await test.step("up to five, in the order chosen", async () => {
    await page.getByRole("button", { name: `Book ${CUT}` }).click();
    await expect(service(CUT)).toBeChecked();
    for (const name of NAMES.slice(1, 5)) await service(name).check();
    await expect(form.getByText("5 services, 150 min, Rs. 5,000")).toBeVisible();
    await expect(form.getByText("This is the most for one visit.")).toBeVisible();
    await expect(service(NAMES[5])).toBeDisabled();
    for (const name of NAMES.slice(2, 5)) await service(name).uncheck();
    await expect(form.getByText("2 services, 60 min, Rs. 2,000")).toBeVisible();
    await expect(service(NAMES[5])).toBeEnabled();
  });

  await test.step("each has its own stylists, and a change clears the time", async () => {
    await expect(form.getByRole("radiogroup", { name: `Stylist for ${CUT}` }).getByText(ANN)).toBeVisible();
    await expect(form.getByRole("radiogroup", { name: `Stylist for ${CUT}` }).getByText(BEA)).toHaveCount(0);
    await form.locator("label:has(input[name=booking-time]:enabled)").first().click();
    await expect(form.locator("input[name=booking-time]:checked")).toHaveCount(1);
    await form.getByRole("radiogroup", { name: `Stylist for ${COLOUR}` }).getByText(BEA).click();
    await expect(form.locator("input[name=booking-time]:checked")).toHaveCount(0);
  });

  await test.step("the form has no known accessibility problems", async () => {
    await page.waitForLoadState("networkidle");
    await page.evaluate(await readFile(createRequire(import.meta.url).resolve("axe-core/axe.min.js"), "utf8"));
    const found = await page.evaluate(async () => (await window.axe.run("#book")).violations.map((v) => `${v.id}: ${v.nodes[0].target}`));
    expect(found).toEqual([]);
    await noSideways();
    await shot("form", form);
  });

  await test.step("the client books and sees each service", async () => {
    await form.locator("label:has(input[name=booking-day]:enabled)").nth(1).click();
    await form.locator("label:has(input[name=booking-time]:enabled)").filter({ hasText: "10:00" }).click();
    await form.getByLabel("Full name").fill("Online Visitor");
    await form.getByLabel("Phone").fill("0774445556");
    await form.getByLabel("Email").fill("visitor@example.com");
    await form.locator("label:has(input[name=gender]:enabled)").first().click();
    await form.locator("button[type=submit]").click();
    await expect(page.getByRole("heading", { name: "Request sent" })).toBeInViewport();
    const sees = async () => {
      await expect(page.locator("dd li").filter({ hasText: CUT })).toContainText(new RegExp(`10:00.*${ANN}`));
      await expect(page.locator("dd li").filter({ hasText: COLOUR })).toContainText(new RegExp(`10:30.*${BEA}`));
      await noSideways();
    };
    await sees();
    await shot("done");
    await page.locator("a[href^='/booking#']").click();
    await expect(page.getByRole("heading", { level: 1, name: "Negombo Hair & Beauty Studio" })).toBeInViewport();
    await expect(page.getByText("Rs. 2,000")).toBeVisible();
    await sees();
    await shot("link");
  });
});

test("a client books several services with the keyboard only", async ({ page }) => {
  await page.goto(SALON);
  const form = page.getByRole("region", { name: "Book an appointment" });
  /** Presses Tab until the element has the focus, so it fails if the keyboard can't get there. */
  const press = async (target, key) => {
    for (let i = 0; i < 80; i++) {
      if (await target.evaluate((element) => element === document.activeElement)) return page.keyboard.press(key);
      await page.keyboard.press("Tab");
    }
    throw new Error(`Tab never reached ${target}`);
  };
  await press(form.getByRole("checkbox", { name: new RegExp(CUT) }), "Space");
  await press(form.getByRole("checkbox", { name: new RegExp(MASK) }), "Space");
  const stylists = form.getByRole("radiogroup", { name: `Stylist for ${MASK}` });
  await press(stylists.getByRole("radio").first(), "ArrowUp"); // from the first to the last
  await expect(stylists.getByRole("radio", { name: BEA })).toBeChecked();
  const times = form.locator("input[name=booking-time]:enabled");
  await expect(times.first()).toBeAttached();
  await press(times.first(), "Space");
  for (const [label, text] of [["Full name", "Keyboard Visitor"], ["Phone", "0774445557"], ["Email", "keys@example.com"]]) {
    await press(form.getByLabel(label), "End");
    await page.keyboard.type(text);
  }
  await press(form.locator("input[name=gender]:enabled").first(), "Space");
  const people = form.locator("label:has(input[name=gender])");
  await expect(people.first()).not.toHaveCSS("box-shadow", "none"); // the outline shows where the keyboard is
  await expect(people.last()).toHaveCSS("box-shadow", "none");
  await press(form.locator("button[type=submit]"), "Enter");
  await expect(page.getByRole("heading", { name: "Request sent" })).toBeVisible();
  await expect(page.locator("dd li").filter({ hasText: MASK })).toContainText(BEA);
});
