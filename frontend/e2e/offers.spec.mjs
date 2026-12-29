import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";
import { signIn } from "./helpers.mjs";

const SLUG = "negombo-hair-studio";

/** Calls the API as the owner who is signed in on this page. */
const call = async (page, path, method = "GET", body) => {
  const answer = await page.evaluate(
    async ([path, method, body]) => {
      const headers = { "Content-Type": "application/json", Authorization: `Bearer ${localStorage.getItem("cb_admin_token")}` };
      const response = await fetch(`http://localhost:8000${path}`, { method, headers, body: JSON.stringify(body) });
      return { ok: response.ok, body: await response.json() };
    },
    [path, method, body]
  );
  expect(answer.ok, JSON.stringify(answer.body)).toBe(true);
  return answer.body;
};

test("an owner makes offers, sells a package and uses it for a visit", async ({ page }) => {
  test.slow(); // one long journey
  const shot = (name) => process.env.SHOTS && page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true, animations: "disabled" });
  await signIn(page, "owner@negombohair.lk");
  const name = `Visitor ${randomUUID().slice(0, 8)}`;
  let service;

  await test.step("a client has a confirmed visit", async () => {
    const days = [0, 1, 2, 3, 4, 5, 6].map((day_of_week) => ({ day_of_week, start_time: "09:00", end_time: "18:00" }));
    await call(page, "/dashboard/hours", "PUT", { days });
    [service] = (await call(page, "/dashboard/services")).filter((s) => !s.archived);
    const free = await call(page, `/salons/${SLUG}/availability?service_id=${service.id}`);
    await call(page, "/dashboard/bookings", "POST", {
      service_id: service.id, scheduled_at: free.days.find((day) => day.times.length > 0).times[0], customer_name: name, customer_phone: "0770003344", gender: "female",
    });
  });

  await test.step("the owner adds a promotion and a package", async () => {
    await page.goto("/admin/offers");
    await page.getByRole("button", { name: "Add promotion" }).click();
    let form = page.getByRole("dialog", { name: "Add promotion" });
    await form.getByLabel("Name").fill("Avurudu offer");
    await form.getByLabel("Takes off", { exact: true }).fill("15");
    await form.getByLabel("Last day").fill(`${new Date().getFullYear() + 1}-04-30`);
    await form.getByLabel("Once for each client").check();
    await form.getByRole("button", { name: "Save" }).click();
    await expect(page.getByRole("listitem").filter({ hasText: "Avurudu offer" })).toContainText("15% off every service");

    await page.getByRole("button", { name: "Add package" }).click();
    form = page.getByRole("dialog", { name: "Add package" });
    await form.getByLabel("Name").fill("Five visits");
    await form.getByLabel("Service").selectOption(service.id);
    await form.getByLabel("Price for all of them (Rs.)").fill("8000");
    await form.getByRole("button", { name: "Save" }).click();
    await expect(page.getByRole("listitem").filter({ hasText: "Five visits" })).toContainText("5 visits");
    await expect(form).toBeHidden();
    await shot("offers");
  });

  await test.step("visitors see both", async () => {
    await page.goto(`/salons/${SLUG}`);
    const offers = page.getByRole("region", { name: "Offers" });
    await expect(offers).toContainText("15% off");
    await expect(offers).toContainText("Five visits");
    if (process.env.SHOTS) await offers.screenshot({ path: `${process.env.SHOTS}/offers-public.png` });
  });

  await test.step("the client buys the package", async () => {
    await page.goto("/admin/clients");
    await page.getByRole("region", { name: "Client list" }).getByRole("button", { name: new RegExp(name) }).click();
    await page.getByRole("button", { name: "Sell a package" }).click();
    await page.getByRole("dialog").getByRole("button", { name: /^Record/ }).click();
    const receipt = page.getByRole("dialog", { name: /^Receipt/ });
    await expect(receipt).toContainText("Five visits");
    await receipt.getByRole("button", { name: "Close" }).click();
    await expect(page.getByText("5 of 5 visits left")).toBeVisible();
  });

  await test.step("the visit is paid with it, and can be undone", async () => {
    await page.getByRole("region", { name }).getByRole("listitem").getByRole("button").first().click();
    await page.getByRole("button", { name: "Take payment" }).click();
    const form = page.getByRole("dialog", { name: "Take payment" });
    const choice = form.getByLabel("Promotion or package");
    await expect(choice.getByRole("option", { name: /Avurudu offer/ })).toBeAttached();
    await choice.selectOption({ index: 1 });
    await expect(form.getByRole("button", { name: "Record Rs. 0" })).toBeVisible();
    await shot("offer-pay");
    await form.getByRole("button", { name: "Record Rs. 0" }).click();
    const receipt = page.getByRole("dialog", { name: /^Receipt/ });
    await expect(receipt).toContainText("Discount: Five visits");
    await receipt.getByRole("button", { name: "Undo" }).click();
    const undo = page.getByRole("dialog", { name: /^Undo receipt/ });
    await undo.getByLabel("Reason").fill("Wrong client");
    await undo.getByRole("button", { name: "Undo" }).click();
    await expect(page.getByText("Undone. The booking can be paid again.")).toBeVisible();
  });
});
