import { createHmac } from "node:crypto";
import { expect, test } from "@playwright/test";

/** No email arrives here, so the test signs the same link the API would send. */
function signInLink(email) {
  const part = (value) => Buffer.from(JSON.stringify(value)).toString("base64url");
  const body = `${part({ alg: "HS256", typ: "JWT" })}.${part({ sub: email, n: 0, use: "client-sign-in", exp: Math.floor(Date.now() / 1000) + 600 })}`;
  return `/account#${body}.${createHmac("sha256", process.env.JWT_SECRET_KEY).update(body).digest("base64url")}`;
}

test("a client signs in with their link and saves a favourite salon", async ({ page }) => {
  const link = signInLink("favourites@example.com");
  await page.goto(link);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText("Signed in as favourites@example.com")).toBeVisible();
  await expect(page.getByText("No bookings yet")).toBeVisible();
  expect(new URL(page.url()).hash).toBe("");

  await page.goto("/salons/glamour-lk");
  await page.getByRole("button", { name: "Favourite" }).click();
  await expect(page.getByRole("button", { name: "Favourite" })).toHaveAttribute("aria-pressed", "true");
  await page.goto("/account");
  await expect(page.getByRole("heading", { name: "Glamour Salon Colombo" })).toBeVisible();
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/account.png`, fullPage: true });

  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(page.getByLabel("Email")).toBeVisible();
  await page.goto("/");
  await page.goto(link);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText("already used")).toBeVisible();
});
