import { expect, test } from "@playwright/test";
import { signInOperator } from "./helpers.mjs";

test("an operator sees how the salons are doing", async ({ page }) => {
  await signInOperator(page);
  await page.getByRole("link", { name: "Reports" }).click();
  await expect(page.getByRole("heading", { name: "By salon" })).toBeVisible();
  await expect(page.getByRole("rowheader", { name: /Glamour Salon Colombo/ })).toBeVisible();
  await expect(page.getByText(/\d+ live now, \d+ suspended/)).toBeVisible();
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/marketplace.png`, fullPage: true, animations: "disabled" });
});

test("an operator sees whether scheduled work is running", async ({ page }) => {
  await signInOperator(page);
  await page.getByRole("link", { name: "System" }).click();
  await expect(page.getByRole("listitem").filter({ hasText: "Appointment reminders" })).toContainText("Not set up");
  await expect(page.getByText("0 waiting to be sent or tried again")).toBeVisible();
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/system.png` });
});

test("an operator sees which salons can't be booked yet", async ({ page }) => {
  await signInOperator(page);
  await page.goto("/platform");
  await page.getByRole("radio", { name: /Can't be booked/ }).click();
  const rows = page.getByRole("row").filter({ hasText: "Missing:" });
  await expect(rows.first()).toContainText("opening hours");
  await expect(page.getByRole("row")).toHaveCount((await rows.count()) + 1); // and the headings
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/stuck.png` });
});
