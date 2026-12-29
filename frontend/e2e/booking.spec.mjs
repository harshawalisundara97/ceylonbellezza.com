import { expect, test } from "@playwright/test";

const SALON = "/salons/glamour-lk";
const OWNER = "owner@glamour.lk"; // from scripts/seed_demo_data.py
const CLIENT = "Test Client";

test("an owner opens the salon, a client books, the owner confirms and the client sees it", async ({ page, browser }) => {
  const owner = await (await browser.newContext()).newPage();

  await test.step("the owner signs in and sets opening hours", async () => {
    await owner.goto("/admin/login");
    await owner.locator("#login-email").fill(OWNER);
    await owner.locator("#login-password").fill(process.env.DEMO_OWNER_PASSWORD);
    await owner.locator("button[type=submit]").click();
    await owner.waitForURL((url) => url.pathname !== "/admin/login");
    await owner.goto("/admin/staff");
    await owner.getByText("Hours", { exact: true }).click();
    const days = owner.getByRole("checkbox");
    await expect(days).toHaveCount(7);
    for (const day of await days.all()) await day.check({ force: true }); // drawn as a switch on top
    await owner.getByRole("button", { name: "Save opening hours" }).click();
    await expect(owner.getByText("Opening hours saved")).toBeVisible();
  });

  await test.step("the client books a time", async () => {
    await page.goto(SALON);
    const form = page.getByRole("region", { name: "Book an appointment" });
    await form.locator("input[name=service]").first().check();
    await form.locator("input[name=booking-day]:enabled").nth(1).check({ force: true });
    await form.locator("input[name=booking-time]").first().check({ force: true });
    await form.getByLabel("Full name").fill(CLIENT);
    await form.getByLabel("Phone").fill("0771234567");
    await form.getByLabel("Email").fill("client@example.com");
    await form.locator("input[name=gender]").first().check({ force: true });
    await form.locator("button[type=submit]").click();
    await expect(page.getByRole("heading", { name: "Request sent" })).toBeVisible();
  });

  await test.step("the owner confirms it", async () => {
    await owner.goto("/admin/bookings");
    await owner.getByText("Week list").click();
    const booking = owner.getByRole("listitem").filter({ hasText: CLIENT });
    await booking.getByRole("button", { name: "Confirm" }).click();
    await expect(booking.getByText("Confirmed", { exact: true })).toBeVisible();
  });

  await test.step("the client sees the answer", async () => {
    await page.locator("a[href^='/booking#']").click();
    await expect(page.getByRole("heading", { level: 1, name: "Glamour Salon Colombo" })).toBeVisible();
    await expect(page.getByText("Confirmed", { exact: true })).toBeVisible();
  });
});
