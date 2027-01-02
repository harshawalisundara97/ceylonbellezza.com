import { expect, test } from "@playwright/test";

test("a visitor chooses a language, and it is kept", async ({ page }) => {
  await page.goto("/salons/glamour-lk");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await page.getByRole("combobox", { name: "Language" }).selectOption({ label: "සිංහල" });
  await expect(page.locator("html")).toHaveAttribute("lang", "si");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "si");
  await page.getByRole("button", { name: "Book Women's Haircut" }).click();
  await expect(page.locator("[role=radiogroup]:has(input[name=booking-day])")).toContainText(/[\u0D80-\u0DFF]/); // the days: Chrome itself has no Sinhala dates
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/language.png`, animations: "disabled" });
  await page.setViewportSize({ width: 360, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/language-phone.png`, animations: "disabled" });
});
