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
