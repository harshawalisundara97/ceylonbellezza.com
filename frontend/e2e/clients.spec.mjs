import { expect, test } from "@playwright/test";
import { signIn } from "./helpers.mjs";

test("an owner finds a client, keeps notes and opens their bookings", async ({ page }) => {
  await signIn(page, "owner@glamour.lk");
  await page.goto("/admin/clients");
  const list = page.getByRole("region", { name: "Client list" });
  await expect(list.getByRole("listitem").first()).toBeVisible();
  const name = await list.getByRole("listitem").first().locator("span.text-ink").first().textContent();
  await page.getByRole("searchbox", { name: "Search clients" }).fill(name.toUpperCase());
  await expect(list.getByText(/^\d+ clients?$/)).toBeVisible();
  await list.getByRole("button", { name: new RegExp(name) }).first().click();

  const client = page.getByRole("region", { name, exact: true });
  await client.getByLabel("Notes").fill("Allergic to ammonia");
  await client.getByRole("button", { name: "Save notes" }).click();
  await expect(client.getByRole("button", { name: "Save notes" })).toHaveCount(0);
  await page.reload();
  await expect(client.getByLabel("Notes")).toHaveValue("Allergic to ammonia");
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/clients.png`, animations: "disabled" });

  await client.getByRole("listitem").getByRole("button").first().click();
  await page.getByRole("dialog", { name: "Appointment" }).getByRole("link", { name: "View client history" }).click();
  await expect(page).toHaveURL(/client=[0-9a-f-]{36}/);
});
