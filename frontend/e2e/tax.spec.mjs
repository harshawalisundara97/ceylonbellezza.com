import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { signIn } from "./helpers.mjs";

test("an owner turns on tax, and only new receipts show it", async ({ page }) => {
  test.slow(); // one long journey
  const shot = (name) => process.env.SHOTS && page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true, animations: "disabled" });
  await signIn(page, "owner@teahillsspa.lk");

  const sell = async () => {
    await page.goto("/admin/sales");
    await page.getByRole("button", { name: "New sale" }).click();
    const sale = page.getByRole("dialog", { name: "New sale" });
    await sale.getByLabel("Add a service").selectOption({ index: 1 });
    await sale.getByRole("button", { name: /^Record Rs/ }).click();
    return page.getByRole("dialog", { name: /^Receipt/ });
  };

  await test.step("without tax, receipts don't mention it", async () => {
    const receipt = await sell();
    await expect(receipt).toContainText("Total");
    await expect(receipt).not.toContainText("Tax");
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "Tax on these days" })).toHaveCount(0);
  });

  await test.step("the owner enters the rate and number, and plans a new rate", async () => {
    await page.goto("/admin/profile");
    const form = page.getByRole("form", { name: "Tax on receipts" });
    await expect(form).toContainText("Now: No tax on receipts");
    await form.getByLabel("My prices include tax").check();
    await form.getByLabel("Tax rate (%)").fill("18");
    await form.getByLabel("Tax registration number").fill("123456789-7000");
    await form.getByRole("button", { name: "Save tax settings" }).click();
    await expect(form).toContainText("Now: 18% included in your prices, number 123456789-7000");

    await form.getByLabel("Tax rate (%)").fill("20");
    await form.getByLabel("From", { exact: true }).fill(`${new Date().getFullYear() + 1}-04-01`);
    await form.getByRole("button", { name: "Save tax settings" }).click();
    const planned = form.getByRole("list", { name: "Planned changes" });
    await expect(planned).toContainText("20% included in your prices");
    await shot("tax-form");
    await planned.getByRole("button", { name: /^Remove the change from 1 April/ }).click();
    await expect(planned).toHaveCount(0);
    await expect(form).toContainText("Now: 18%");
  });

  await test.step("a new receipt shows the tax, the earlier one stays as it was", async () => {
    const receipt = await sell();
    await expect(receipt).toContainText("Tax registration number 123456789-7000");
    await expect(receipt).toContainText("Tax in the total (18%)");
    await shot("tax-receipt");
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: /Receipt 1,/ }).click();
    await expect(page.getByRole("dialog", { name: "Receipt 1" })).not.toContainText("Tax");
    await page.keyboard.press("Escape");
  });

  await test.step("the file for the accountant has the taxed receipt only", async () => {
    const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Tax on these days" }).click()]);
    expect(file.suggestedFilename()).toMatch(/^tax-.*\.csv$/);
    const lines = (await readFile(await file.path(), "utf8")).trim().split("\n");
    expect(lines).toHaveLength(2);
    expect(lines[1]).toContain(",2,Sale,");
    expect(lines[1]).toContain("123456789-7000");
  });
});
