import { expect, test } from "@playwright/test";
import { signIn } from "./helpers.mjs";

const SALON = "/salons/glamour-lk";
const OWNER = "owner@glamour.lk"; // from scripts/seed_demo_data.py
const CLIENT = "Test Client";

test("an owner opens the salon, a client books, the owner confirms and the client sees it", async ({ page, browser }) => {
  test.setTimeout(150_000); // one long journey, with a wait for the console to ask for news
  const owner = await (await browser.newContext()).newPage();

  await test.step("the owner signs in, sees what is missing and sets opening hours", async () => {
    await signIn(owner, OWNER);
    await owner.goto("/admin");
    const checklist = owner.getByRole("region", { name: "Get ready for online booking" });
    await expect(checklist.getByRole("listitem").filter({ hasText: "Add your services" })).toContainText("Done");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/setup.png` });
    await checklist.getByRole("link", { name: "Set hours" }).click();
    const days = owner.getByRole("checkbox");
    await expect(days).toHaveCount(7);
    for (const day of await days.all()) await day.check({ force: true }); // drawn as a switch on top
    await owner.getByRole("button", { name: "Save opening hours" }).click();
    await expect(owner.getByText("Opening hours saved")).toBeVisible();
    await owner.goto("/admin");
    await expect(owner.getByText("Appointments today")).toBeVisible();
    await expect(checklist).toHaveCount(0);
  });

  await test.step("the client books a time", async () => {
    await owner.goto("/admin/services"); // any page of the console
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

  await test.step("the owner hears about it without reloading", async () => {
    const bookings = owner.getByRole("link", { name: "Bookings 1 to answer" });
    await expect(owner.getByText("A client booked or moved an appointment online")).toBeVisible({ timeout: 45_000 });
    await expect(bookings).toBeVisible();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/news.png` });
    await bookings.click();
  });

  await test.step("the owner confirms it", async () => {
    await owner.getByText("Week list").click();
    const booking = owner.getByRole("listitem").filter({ hasText: CLIENT });
    await booking.getByRole("button", { name: "Confirm" }).click();
    await expect(booking.getByText("Confirmed", { exact: true })).toBeVisible();
    await expect(owner.getByRole("link", { name: "Bookings", exact: true })).toBeVisible(); // nothing left to answer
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
    const move = owner.getByRole("dialog", { name: "Move or change booking" });
    await move.locator("label:has(input[name=booking-day]:enabled)").nth(1).click();
    await move.locator("label:has(input[name=booking-time]:enabled)").last().click();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/move.png` });
    await move.getByRole("button", { name: /^Move to/ }).click();
    await expect(owner.getByText("Booking moved. Please tell the client: no email was sent.")).toBeVisible();
  });

  await test.step("the owner takes a split payment, prints the receipt and refunds a part", async () => {
    await owner.reload();
    await owner.getByText("Week list").click();
    await owner.getByRole("listitem").filter({ hasText: CLIENT }).getByRole("button").first().click();
    await owner.getByRole("button", { name: "Take payment" }).click();
    const form = owner.getByRole("dialog", { name: "Take payment" });
    await form.getByRole("button", { name: "Add an extra" }).click();
    await form.getByLabel("Extra 1", { exact: true }).fill("Long hair");
    await form.getByLabel("Price of extra 1").fill("500.50");
    await form.locator("#discount").fill("10");
    await form.getByLabel("Discount in").selectOption("percent");
    await form.getByRole("button", { name: "Paid in two ways" }).click();
    await form.getByLabel("Amount of the second payment").fill("700");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/pay.png` });
    await form.getByRole("button", { name: /^Record/ }).click();

    const receipt = owner.getByRole("dialog", { name: "Receipt 1" });
    await expect(receipt.getByText("Long hair")).toBeVisible();
    await expect(receipt.getByText("Paid by card")).toBeVisible();
    await owner.emulateMedia({ media: "print" });
    await expect(owner.locator(".print-only")).toBeVisible();
    await expect(receipt).toBeHidden();
    await owner.emulateMedia({ media: "screen" });
    await receipt.getByRole("button", { name: "Refund" }).click();
    const refund = owner.getByRole("dialog", { name: "Refund receipt 1" });
    await refund.getByLabel("Amount").fill("100");
    await refund.getByLabel("Reason").fill("Goodwill");
    await refund.getByRole("button", { name: "Record refund" }).click();
    await expect(receipt.getByText("Refunded by cash: Goodwill")).toBeVisible();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/receipt.png` });

    await owner.goto("/admin/sales");
    await expect(owner.getByText("Partly refunded")).toBeVisible();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/sales.png` });
  });

  await test.step("the owner adds a product, sells it and sees that it runs low", async () => {
    await owner.goto("/admin/products");
    await owner.getByRole("button", { name: "Add product" }).click();
    await owner.getByLabel("Name").fill("Argan shampoo");
    await owner.getByLabel("Price (Rs.)").fill("1250.50");
    await owner.getByLabel("In stock now").fill("3");
    await owner.getByLabel("Running low at").fill("1");
    await owner.getByRole("button", { name: "Save" }).click();
    await expect(owner.getByText("3 in stock")).toBeVisible();

    await owner.goto("/admin/sales");
    await owner.getByRole("button", { name: "New sale" }).click();
    await owner.getByLabel("Add a product").selectOption({ index: 1 });
    await owner.getByLabel("How many of Argan shampoo").fill("2");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/sell.png`, animations: "disabled" });
    await owner.getByRole("button", { name: "Record Rs. 2,501" }).click();
    await expect(owner.getByRole("dialog", { name: "Receipt 2" }).getByText("Argan shampoo × 2")).toBeVisible();

    await owner.goto("/admin/products");
    await expect(owner.getByText("1 in stock, running low")).toBeVisible();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/products.png` });
  });

  await test.step("the owner adds an expense and sets a commission rate", async () => {
    await owner.goto("/admin/expenses");
    await owner.getByRole("button", { name: "Add expense" }).click();
    await owner.getByLabel("Amount (Rs.)").fill("101.45");
    await owner.getByLabel("Category").selectOption("rent");
    await owner.getByRole("button", { name: "Save" }).click();
    // 2,600.45 kept from the booking and 2,501 for the products, less the rent
    await expect(owner.getByText("Rs. 5,000", { exact: true })).toBeVisible();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/expenses.png`, animations: "disabled" });

    await owner.goto("/admin/commission");
    const stylists = owner.getByRole("region", { name: "Stylists" });
    await stylists.getByRole("spinbutton").first().fill("12.5");
    await stylists.getByRole("button", { name: /^Save the rate/ }).first().click();
    await expect(owner.getByText("It counts for sales from now on.")).toBeVisible();
    await owner.reload();
    await expect(stylists.getByRole("spinbutton").first()).toHaveValue("12.5");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/commission.png`, animations: "disabled" });
  });

  await test.step("the report and the dashboard show what happened", async () => {
    await owner.goto("/admin/reports");
    await expect(owner.getByText("Rs. 5,101.45")).toBeVisible();
    await owner.getByLabel("To", { exact: true }).fill(new Date(Date.now() + 6 * 86_400_000).toISOString().slice(0, 10));
    await expect(owner.getByRole("table").first()).toContainText("Women's Haircut");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/reports.png`, fullPage: true, animations: "disabled" });
    const [file] = await Promise.all([owner.waitForEvent("download"), owner.getByRole("button", { name: "Bookings as a spreadsheet" }).click()]);
    expect(file.suggestedFilename()).toMatch(/^bookings-.*\.csv$/);
    await owner.goto("/admin");
    await expect(owner.getByText("Most booked services")).toBeVisible();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/dashboard.png`, fullPage: true, animations: "disabled" });
    await owner.goto("/admin/staff");
    await owner.locator('xpath=//*[text()="Kavindi Silva"]/following::button[contains(., "View profile")][1]').click();
    await expect(owner.getByRole("dialog")).toContainText(CLIENT);
  });

  await test.step("the owner opens the cash drawer", async () => {
    await owner.goto("/admin/cash");
    await owner.getByRole("button", { name: "Open the drawer" }).click();
    await owner.getByLabel("Cash in it now (Rs.)").fill("1000");
    await owner.getByRole("button", { name: "Open", exact: true }).click();
    await expect(owner.getByRole("region", { name: "Open now" })).toContainText("Rs. 1,000");
  });

  await test.step("someone without a booking pays for two services with two stylists", async () => {
    await owner.goto("/admin/sales");
    await owner.getByRole("button", { name: "New sale" }).click();
    const sale = owner.getByRole("dialog", { name: "New sale" });
    for (const service of [1, 2]) await sale.getByLabel("Add a service").selectOption({ index: service });
    await expect(sale.getByLabel(/^Who did/)).toHaveCount(2);
    for (const line of [0, 1]) {
      const who = sale.getByLabel(/^Who did/).nth(line);
      await who.selectOption({ index: (await who.locator("option").count()) - 1 - (line && (await who.locator("option").count()) > 2 ? 1 : 0) });
    }
    await sale.getByRole("button", { name: "Add an extra" }).first().click();
    await sale.getByLabel(/^Extra 1 for/).fill("Long hair");
    await sale.getByLabel(/^Price of extra 1 for/).fill("500");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/walk-in.png`, animations: "disabled" });
    await sale.getByRole("button", { name: /^Record Rs/ }).click();
    await expect(owner.getByRole("dialog", { name: "Receipt 3" })).toContainText("Long hair");

    await owner.goto("/admin/reports");
    await expect(owner.getByText(/, 1 without a booking/)).toBeVisible();
  });

  await test.step("the drawer is counted and closed", async () => {
    await owner.goto("/admin/cash");
    await owner.getByRole("button", { name: "Take money out" }).click();
    await owner.getByLabel("Amount (Rs.)").fill("200");
    await owner.getByLabel("What for").fill("Milk");
    await owner.getByRole("button", { name: "Save" }).click();
    // 1,000 to start with and 22,000 from the walk-in, less the milk
    await expect(owner.getByRole("region", { name: "Open now" })).toContainText("Rs. 22,800");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/cash.png`, animations: "disabled" });
    await owner.getByRole("button", { name: "Count and close" }).click();
    await owner.getByLabel("Cash you counted (Rs.)").fill("22700");
    await expect(owner.getByText("Rs. 100 too little")).toBeVisible();
    await owner.getByLabel("Why it differs").fill("Wrong change");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/cash-close.png`, animations: "disabled" });
    await owner.getByRole("button", { name: "Close the drawer" }).click();
    await expect(owner.getByText("Rs. 100 too little: Wrong change")).toBeVisible();
    await expect(owner.getByRole("button", { name: "Open the drawer" })).toBeVisible();
  });

  await test.step("a known client pays part now and the rest later", async () => {
    await owner.goto("/admin/sales");
    await owner.getByRole("button", { name: "New sale" }).click();
    const sale = owner.getByRole("dialog", { name: "New sale" });
    await sale.getByLabel("Add a service").selectOption({ index: 1 });
    await sale.getByLabel(/^Who did/).selectOption({ index: 1 });
    await sale.getByLabel("The client pays the rest later").check();
    await sale.getByLabel("Which client").fill(CLIENT);
    await sale.getByRole("list", { name: "Clients found" }).getByRole("button").first().click();
    await sale.getByLabel("Paid now (Rs.)").fill("5000");
    await expect(sale.getByText("Rs. 10,000 will be owed")).toBeVisible();
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/part.png`, animations: "disabled" });
    await sale.getByRole("button", { name: "Record Rs. 5,000" }).click();
    const receipt = owner.getByRole("dialog", { name: "Receipt 4" });
    await expect(receipt).toContainText("Still to pay");
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/part-receipt.png`, animations: "disabled" });
    await owner.keyboard.press("Escape");

    const owed = owner.getByRole("region", { name: "Money owed to you" });
    if (process.env.SHOTS) await owner.screenshot({ path: `${process.env.SHOTS}/owed.png`, animations: "disabled" });
    await owed.getByRole("button", { name: new RegExp(CLIENT) }).click();
    await receipt.getByRole("button", { name: "Take a payment" }).click();
    await owner.getByRole("button", { name: "Record payment" }).click();
    await expect(receipt).not.toContainText("Still to pay");
    await owner.keyboard.press("Escape");
    await expect(owed).toBeHidden();
  });

  await test.step("with automatic confirmation a client is booked at once", async () => {
    await owner.goto("/admin/profile");
    await owner.getByLabel("Confirm online bookings automatically").check();
    await owner.getByRole("button", { name: "Save rules" }).click();
    await expect(owner.getByText("Booking rules saved")).toBeVisible();

    await page.goto(SALON);
    const form = page.getByRole("region", { name: "Book an appointment" });
    await expect(form).toContainText("Your booking is confirmed at once.");
    await form.locator("input[name=service]").first().check();
    await form.locator("label:has(input[name=booking-day]:enabled)").nth(2).click();
    await form.locator("label:has(input[name=booking-time]:enabled)").first().click();
    await form.getByLabel("Full name").fill("Second Client");
    await form.getByLabel("Phone").fill("0712345678");
    await form.getByLabel("Email").fill("second@example.com");
    await form.locator("label:has(input[name=gender]:enabled)").first().click();
    await form.getByRole("button", { name: "Book now" }).click();
    await expect(page.getByRole("heading", { name: "You're booked" })).toBeVisible();
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/booked.png` });
    await page.locator("a[href^='/booking#']").click();
    await expect(page.getByText("Confirmed", { exact: true })).toBeVisible();

    // The other tests book here too.
    await owner.getByLabel("Confirm online bookings automatically").uncheck();
    await owner.getByRole("button", { name: "Save rules" }).click();
    await expect.poll(async () => (await page.request.get(SALON)).text()).toContain("This is a request until the salon confirms it.");
  });
});
