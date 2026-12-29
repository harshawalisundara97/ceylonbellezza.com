import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";
import { signIn, signInOperator } from "./helpers.mjs";

/** Calls the API as whoever is signed in on this page. */
const call = (page, key, path, method, body) =>
  page.evaluate(
    async ([key, path, method, body]) => {
      const headers = { "Content-Type": "application/json", Authorization: `Bearer ${localStorage.getItem(key)}` };
      const response = await fetch(`http://localhost:8000${path}`, { method, headers, body: JSON.stringify(body) });
      return { status: response.status, body: await response.json() };
    },
    [key, path, method, body]
  );

test("an operator deletes a salon only after suspending it and typing its name", async ({ page }) => {
  await signInOperator(page);
  const slug = `closing-${randomUUID().slice(0, 8)}`;
  const name = `Closing Salon ${slug.slice(-4)}`;
  const made = await call(page, "cb_platform_token", "/admin/salons", "POST", {
    slug, name, category: "unisex", address: "1 Main St", city: "Galle", admin_email: `${slug}@example.com`, admin_password: randomUUID(),
  });
  expect(made.status).toBe(201);
  await call(page, "cb_platform_token", `/admin/salons/${made.body.id}/status`, "PATCH", { status: "suspended" });

  await page.goto("/platform");
  await page.getByRole("searchbox").fill(name);
  await page.getByRole("button", { name: /Manage/ }).first().click();
  await page.getByRole("button", { name: "Delete salon" }).click();
  const dialog = page.getByRole("dialog", { name: `Delete ${name}?` });
  await expect(dialog.getByRole("button", { name: "Delete salon" })).toBeDisabled();
  await dialog.getByLabel("Type the salon's name").fill(name);
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/erase-salon.png`, animations: "disabled" });
  await dialog.getByRole("button", { name: "Delete salon" }).click();
  await expect(page.getByText(`${name} is deleted`)).toBeVisible();
  await page.goto("/platform/activity");
  await expect(page.getByText("Deleted salon").first()).toBeVisible();
});

test("an owner downloads the salon's data and deletes a client", async ({ page }) => {
  await signIn(page, "owner@jaffnaglow.lk");
  await page.goto("/admin/profile");
  const [zip] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download everything" }).click()]);
  expect(zip.suggestedFilename()).toBe("jaffna-glow-salon.zip");
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/salon-copy.png`, fullPage: true, animations: "disabled" });

  const name = `Visitor ${randomUUID().slice(0, 8)}`;
  const days = [0, 1, 2, 3, 4, 5, 6].map((day_of_week) => ({ day_of_week, start_time: "09:00", end_time: "18:00" }));
  expect((await call(page, "cb_admin_token", "/dashboard/hours", "PUT", { days })).status).toBe(200);
  const [service] = (await call(page, "cb_admin_token", "/dashboard/services", "GET")).body;
  const free = await call(page, "cb_admin_token", `/salons/jaffna-glow-salon/availability?service_id=${service.id}`, "GET");
  const booking = await call(page, "cb_admin_token", "/dashboard/bookings", "POST", {
    service_id: service.id, scheduled_at: free.body.days.find((day) => day.times.length > 0).times[0],
    customer_name: name, customer_phone: "0770001122", gender: "female",
  });
  expect(booking.status).toBe(201);

  await page.goto("/admin/clients");
  const list = page.getByRole("region", { name: "Client list" });
  await list.getByRole("button", { name: new RegExp(name) }).click();
  const [copy] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download a copy" }).click()]);
  expect(copy.suggestedFilename()).toBe("client-data.json");
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/client-data.png`, fullPage: true, animations: "disabled" });
  const erase = async () => {
    await page.getByRole("button", { name: "Delete client" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Delete client" }).click();
  };
  await erase();
  await expect(page.getByText("This client has an upcoming booking")).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await call(page, "cb_admin_token", `/dashboard/bookings/${booking.body.id}`, "PATCH", { status: "cancelled" });
  await erase();
  await expect(page.getByText("The client's data is deleted")).toBeVisible();
  await expect(page.getByRole("region", { name, exact: true })).toHaveCount(0);
});
