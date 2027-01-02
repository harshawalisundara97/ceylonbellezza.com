import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";
import { callAsOwner as call, signIn } from "./helpers.mjs";

test("a visit with several services is booked, changed and paid", async ({ page }) => {
  test.slow(); // one long journey
  const shot = (name) => process.env.SHOTS && page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true, animations: "disabled" });
  await signIn(page, "owner@negombohair.lk");
  const id = randomUUID().slice(0, 6);
  const [cut, colour, mask] = ["Cut", "Colour", "Mask"].map((name) => `${name} ${id}`);
  const [ann, bea] = [`Ann ${id}`, `Bea ${id}`];
  const client = `Visitor ${id}`;

  await test.step("two stylists do different services", async () => {
    await call(page, "/hours", "PUT", { days: [0, 1, 2, 3, 4, 5, 6].map((day_of_week) => ({ day_of_week, start_time: "09:00", end_time: "18:00" })) });
    const ids = {};
    for (const [name, price] of [[cut, 1500], [colour, 4000], [mask, 800]]) {
      ids[name] = (await call(page, "/services", "POST", { name, description: "", category: "hair", price, duration_minutes: 30 })).id;
    }
    await call(page, "/staff", "POST", { name: ann, bio: "", photo_url: null, service_ids: [ids[cut]] });
    await call(page, "/staff", "POST", { name: bea, bio: "", photo_url: null, service_ids: [ids[colour], ids[mask]] });
  });

  const pick = async (form, label, name) => {
    const select = form.getByLabel(label, { exact: true });
    await select.selectOption(await select.getByRole("option", { name: new RegExp(name) }).getAttribute("value"));
  };

  await test.step("the owner books two services at once", async () => {
    await page.goto("/admin/bookings");
    await page.getByRole("button", { name: "New booking" }).click();
    const form = page.getByRole("dialog", { name: "New booking" });
    await pick(form, "Service", cut);
    await form.getByRole("button", { name: "Add another service" }).click();
    await pick(form, "Service 2", colour);
    await pick(form, `With, for ${cut}`, ann);
    await pick(form, `With, for ${colour}`, bea);
    await expect(form.getByText("Together 60 min, Rs. 5,500")).toBeVisible();
    await form.locator("label:has(input[name=booking-day]:enabled)").nth(1).click();
    await form.locator("label:has(input[name=booking-time]:enabled)").first().click();
    await form.getByLabel("Client's name").fill(client);
    await form.getByLabel("Phone", { exact: true }).fill("0770005566");
    await form.getByLabel("The appointment is for").selectOption("female");
    await shot("visit-new");
    await form.getByRole("button", { name: "Add booking" }).click();
    await expect(form).toBeHidden();
  });

  await test.step("each stylist has their part in the calendar", async () => {
    await expect(page.getByRole("button", { name: new RegExp(`${client}, ${cut}, Confirmed`) })).toBeVisible();
    await expect(page.getByRole("button", { name: new RegExp(`${client}, ${colour}, Confirmed`) })).toBeVisible();
    await shot("visit-day");
  });

  const open = () => page.getByRole("button", { name: new RegExp(`${client}, ${colour}`) }).first().click();

  await test.step("the cut is swapped for a mask at the same time", async () => {
    await open();
    await expect(page.getByRole("dialog", { name: "Appointment" })).toContainText(ann);
    await page.getByRole("button", { name: "Move or change" }).click();
    const form = page.getByRole("dialog", { name: "Move or change booking" });
    await expect(form.getByRole("button", { name: "Save changes" })).toBeDisabled();
    await form.getByRole("button", { name: `Remove ${cut}` }).click();
    await form.getByRole("button", { name: "Add another service" }).click();
    await pick(form, "Service 2", mask);
    await pick(form, `With, for ${mask}`, bea);
    await shot("visit-change");
    await form.getByRole("button", { name: "Save changes" }).click();
    await expect(page.getByText("Booking changed. Please tell the client: no email was sent.")).toBeVisible();
    await expect(form).toBeHidden();
  });

  await test.step("the receipt has a line for each service, and the services are then fixed", async () => {
    await open();
    await page.getByRole("button", { name: "Take payment" }).click();
    const form = page.getByRole("dialog", { name: "Take payment" });
    await form.getByRole("button", { name: "Add an extra" }).click();
    await form.getByLabel("Extra 1", { exact: true }).fill("Long hair");
    await form.getByLabel("Price of extra 1").fill("200");
    await pick(form, "Extra 1 goes with", mask);
    await shot("visit-pay");
    await form.getByRole("button", { name: "Record Rs. 5,000" }).click();
    const receipt = page.getByRole("dialog", { name: /^Receipt/ });
    for (const line of [colour, mask, "Long hair"]) await expect(receipt).toContainText(line);
    await expect(receipt).not.toContainText(cut);
    await receipt.getByRole("button", { name: "Close" }).click();
    await page.getByRole("button", { name: "Move or change" }).click();
    await expect(page.getByText("To change its services, refund the receipt first.")).toBeVisible();
  });
});
