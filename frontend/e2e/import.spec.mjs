import { expect, test } from "@playwright/test";
import { signIn } from "./helpers.mjs";

const csv = (text) => ({ name: "list.csv", mimeType: "text/csv", buffer: Buffer.from(text) });

test("an owner brings clients and services from a spreadsheet", async ({ page }) => {
  const problems = [];
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  await signIn(page, "owner@serendibbeauty.lk");

  await test.step("a file with a mistake shows the row and saves nothing", async () => {
    await page.goto("/admin/clients");
    await page.getByRole("button", { name: "Import" }).click();
    const form = page.getByRole("dialog", { name: "Bring clients from a spreadsheet" });
    await form.getByLabel("CSV file").setInputFiles(csv("Name,Phone,Town\nනිමාලි,0771112223,Kandy\nAmal,12,Galle\n"));
    await expect(form.getByText("1 thing to correct. Nothing has been saved.")).toBeVisible();
    await expect(form.getByRole("row", { name: /^3 Phone/ })).toBeVisible();
    await expect(form.getByText("Columns left out: Town.")).toBeVisible();
    await expect(form.getByText("list.csv")).toBeVisible();
    await expect(form.getByRole("button", { name: "Add", exact: true })).toBeDisabled();
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/import.png` });

    await form.getByLabel("CSV file").setInputFiles(csv("Name,Phone\nනිමාලි,0771112223\nAmal,0771112224\n"));
    await form.getByRole("button", { name: "Add 2 clients" }).click();
    await expect(form).toBeHidden();
    await page.getByRole("button", { name: /නිමාලි/ }).click();
    await expect(page.getByText("No bookings yet").first()).toBeVisible();
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/import-client.png` });
  });

  await test.step("services appear on the menu", async () => {
    await page.goto("/admin/services");
    await page.getByRole("button", { name: "Import" }).click();
    const form = page.getByRole("dialog", { name: "Bring services from a spreadsheet" });
    await form.getByLabel("CSV file").setInputFiles(csv('Name,Category,Price,Minutes\nHead massage,Spa,"Rs. 2,000",30\n'));
    await form.getByRole("button", { name: "Add 1 service" }).click();
    await expect(page.getByText("Head massage")).toBeVisible();
  });

  expect(problems).toEqual([]);
});
