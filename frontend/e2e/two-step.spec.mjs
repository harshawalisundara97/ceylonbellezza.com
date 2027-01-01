import { expect, test } from "@playwright/test";
import { authenticatorCode, signInOperator } from "./helpers.mjs";

test("an operator moves two-step sign-in to a new phone and signs in with a recovery code", async ({ page }) => {
  await signInOperator(page);
  await page.goto("/platform/account");
  await page.getByRole("button", { name: "Set up again" }).click();
  await page.getByLabel("Your password").fill(process.env.DEMO_PLATFORM_ADMIN_PASSWORD);
  // The next code, because the current one may have signed in already.
  await page.getByLabel("Code from the app").fill(authenticatorCode(process.env.DEMO_PLATFORM_ADMIN_TWO_STEP_KEY, 1));
  await page.getByRole("button", { name: "Remove this phone" }).click();
  await expect(page.getByText("It is not set up yet")).toBeVisible();

  await page.goto("/platform/leads");
  await page.waitForURL("**/platform/account"); // the console stays closed

  await page.getByRole("button", { name: "Set it up" }).click();
  await expect(page.getByAltText("QR code for your authenticator app")).toBeVisible();
  const key = await page.locator("form span.font-mono").innerText();
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/two-step-setup.png`, fullPage: true, animations: "disabled" });
  await page.getByLabel("Code from the app").fill("000000");
  await page.getByRole("button", { name: "Turn on" }).click();
  await expect(page.getByText("That code is wrong")).toBeVisible();
  await page.getByLabel("Code from the app").fill(authenticatorCode(key));
  await page.getByRole("button", { name: "Turn on" }).click();
  const codes = page.getByRole("list", { name: "Recovery codes" }).getByRole("listitem");
  await expect(codes).toHaveCount(10);
  const recoveryCode = await codes.first().innerText();
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/two-step-codes.png`, fullPage: true, animations: "disabled" });
  await page.getByRole("button", { name: "I have saved them" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Salons");

  await page.evaluate(() => localStorage.clear());
  await page.goto("/platform/login");
  await page.getByLabel("Email").fill("admin@ceylonbellezza.com");
  await page.getByLabel("Password").fill(process.env.DEMO_PLATFORM_ADMIN_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByLabel("Code")).toBeFocused();
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/two-step-login.png`, animations: "disabled" });
  await page.getByLabel("Code").fill("000000");
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText("That code is wrong")).toBeVisible();
  await page.getByLabel("Code").fill(recoveryCode);
  await page.getByRole("button", { name: "Continue" }).click();
  await page.waitForURL("**/platform");
});
