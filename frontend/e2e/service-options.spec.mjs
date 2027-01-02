import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { expect, test } from "@playwright/test";
import { callAsOwner, signIn } from "./helpers.mjs";

test.use({ contextOptions: { reducedMotion: "reduce" } });

test("a salon adds price options, and a client and the salon book one", async ({ page }) => {
  test.slow(); // one long journey
  const CUT = `Layer cut ${randomUUID().slice(0, 6)}`;
  const shot = (name) => process.env.SHOTS && page.screenshot({ path: `${process.env.SHOTS}/options-${name}.png`, fullPage: true, animations: "disabled" });
  const noProblems = async (where) => {
    // A colour that is still changing would be measured as if it stayed that way.
    await page.waitForFunction(() => document.getAnimations().every((animation) => animation.playState !== "running"));
    await page.evaluate(await readFile(createRequire(import.meta.url).resolve("axe-core/axe.min.js"), "utf8"));
    expect(await page.evaluate(async (where) => (await window.axe.run(where)).violations.map((v) => `${v.id}: ${v.nodes[0].target} ${v.nodes[0].any[0]?.message ?? ""}`), where)).toEqual([]);
  };
  await signIn(page, "owner@negombohair.lk");
  await callAsOwner(page, "/hours", "PUT", { days: [0, 1, 2, 3, 4, 5, 6].map((day_of_week) => ({ day_of_week, start_time: "09:00", end_time: "18:00" })) });

  await test.step("the owner adds a service with two options", async () => {
    await page.goto("/admin/services");
    await page.getByRole("button", { name: "Add service" }).click();
    const form = page.getByRole("dialog", { name: "Add service" });
    await form.getByLabel("Service name").fill(CUT);
    await form.getByLabel("Category").fill("hair");
    await form.getByLabel("Price (Rs.)", { exact: true }).fill("1500");
    await form.getByLabel("Length (minutes)").fill("30");
    await form.getByRole("button", { name: /Add price options/ }).click();
    await expect(form.getByLabel("Price of option 1")).toHaveValue("1500"); // what was typed is the first option
    await form.getByLabel("Name of option 1").fill("Short hair");
    await form.getByLabel("Name of option 2").fill("short hair");
    await form.getByLabel("Price of option 2").fill("2500");
    await form.getByLabel("Minutes for option 2").fill("60");
    await form.getByRole("button", { name: "Add service" }).click();
    await expect(form.getByRole("alert")).toHaveText("Give each option a different name.");
    await form.getByLabel("Name of option 2").fill("Long hair");
    await noProblems("[role=dialog]");
    await shot("form");
    await form.getByRole("button", { name: "Add service" }).click();
    await expect(form).toBeHidden();
    const row = page.getByRole("listitem").filter({ hasText: CUT });
    await expect(row).toContainText("Short hair Rs. 1,500, 30 min · Long hair Rs. 2,500, 60 min");
    await expect(row).toContainText("from Rs. 1,500");
  });

  await test.step("a client sees \"From\" and chooses an option on a phone", async () => {
    await page.setViewportSize({ width: 375, height: 800 });
    await page.goto("/salons/negombo-hair-studio");
    await expect(page.locator("#services li").filter({ hasText: CUT }).first()).toContainText("From Rs. 1,500");
    await page.getByRole("button", { name: `Book ${CUT}` }).click();
    const form = page.getByRole("region", { name: "Book an appointment" });
    await expect(form.getByText(`Choose an option for ${CUT} to see the free times.`)).toBeVisible();
    await expect(form.locator("input[name=booking-time]")).toHaveCount(0);
    const options = form.getByRole("radiogroup", { name: `Option for ${CUT}` });
    await options.getByRole("radio", { name: /Short hair/ }).focus();
    await page.keyboard.press("ArrowDown");
    await expect(options.getByRole("radio", { name: /Long hair/ })).toBeChecked();
    await form.locator("label:has(input[name=booking-day]:enabled)").nth(1).click();
    await form.locator("label:has(input[name=booking-time]:enabled)").first().click();
    await expect(form.getByText(`${CUT} (Long hair) · 60 min`)).toBeVisible();
    await noProblems("#book");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
    await shot("client");
    await form.getByLabel("Full name").fill("Option Visitor");
    await form.getByLabel("Phone").fill("0774445588");
    await form.getByLabel("Email").fill("options@example.com");
    await form.locator("label:has(input[name=gender]:enabled)").first().click();
    await form.locator("button[type=submit]").click();
    await expect(page.getByRole("heading", { name: "Request sent" })).toBeVisible();
    await page.locator("a[href^='/booking#']").click();
    await expect(page.getByText(`${CUT} (Long hair)`)).toBeVisible();
    await expect(page.getByText("Rs. 2,500")).toBeVisible();
  });

  await test.step("the salon books and sells an option", async () => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto("/admin/bookings");
    await page.getByRole("button", { name: "New booking" }).click();
    const form = page.getByRole("dialog", { name: "New booking" });
    const select = form.getByLabel("Service", { exact: true });
    await select.selectOption(await select.getByRole("option", { name: `${CUT} (Long hair), 60 min, Rs. 2,500` }).getAttribute("value"));
    await expect(form.locator("input[name=booking-time]").first()).toBeAttached();
    await page.goto("/admin/sales");
    await page.getByRole("button", { name: "New sale" }).click();
    const sale = page.getByRole("dialog");
    const menu = sale.getByLabel("Add a service");
    await menu.selectOption(await menu.getByRole("option", { name: `${CUT} (Short hair)` }).getAttribute("value"));
    const who = sale.getByLabel(`Who did ${CUT} (Short hair)`);
    if (await who.count()) await who.selectOption({ index: 1 });
    await sale.getByRole("button", { name: "Record Rs. 1,500" }).click();
    await expect(page.getByRole("dialog", { name: /^Receipt/ })).toContainText(`${CUT} (Short hair)`);
  });
});
