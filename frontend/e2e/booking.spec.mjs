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
    await form.locator("label:has(input[name=booking-day]:enabled)").nth(1).click();
    await form.locator("label:has(input[name=booking-time]:enabled)").first().click();
    await form.getByLabel("Full name").fill(CLIENT);
    await form.getByLabel("Phone").fill("0771234567");
    await form.getByLabel("Email").fill("client@example.com");
    await form.locator("label:has(input[name=gender]:enabled)").first().click();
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

  await test.step("the owner adds a phone booking and moves it", async () => {
    await owner.getByRole("button", { name: "New booking" }).click();
    const form = owner.getByRole("dialog", { name: "New booking" });
    await form.getByLabel("Service").selectOption({ index: 1 });
    await form.locator("label:has(input[name=booking-day]:enabled)").nth(1).click();
    await form.locator("label:has(input[name=booking-time]:enabled)").first().click();
    await form.getByLabel("Client's name").fill("Phone Client");
    await form.getByLabel("Phone", { exact: true }).fill("0777654321");
    await form.getByLabel("The appointment is for").selectOption("female");
    await form.getByRole("button", { name: "Add booking" }).click();
    await expect(form).toBeHidden();

    const booking = owner.getByRole("listitem").filter({ hasText: "Phone Client" });
    await booking.getByRole("button").first().click();
    await expect(owner.getByRole("button", { name: "No-show" })).toBeHidden(); // it hasn't started
    await owner.getByRole("button", { name: "Move" }).click();
    const move = owner.getByRole("dialog", { name: "Move booking" });
    await move.locator("label:has(input[name=booking-day]:enabled)").nth(1).click();
    await move.locator("label:has(input[name=booking-time]:enabled)").last().click();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/move.png` });
    await move.getByRole("button", { name: /^Move to/ }).click();
    await expect(owner.getByText("Booking moved. Please tell the client: no email was sent.")).toBeVisible();
  });
});
