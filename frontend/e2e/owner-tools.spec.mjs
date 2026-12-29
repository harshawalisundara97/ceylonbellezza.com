import { expect, test } from "@playwright/test";
import { signIn } from "./helpers.mjs";

test("an owner changes the profile, adds a holiday and archives a service", async ({ page, browser }) => {
  const problems = [];
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  const visitor = await (await browser.newContext()).newPage();
  await signIn(page, "owner@serendibbeauty.lk");

  await test.step("the new name and phone are public", async () => {
    await page.goto("/admin/profile");
    await page.getByLabel("Salon name").fill("Serendib Renamed");
    await page.getByLabel("Phone").fill("081 234 5678");
    await page.getByRole("button", { name: "Save profile" }).click();
    await expect(page.getByText("Salon profile saved")).toBeVisible();
    await visitor.goto("/salons/serendib-beauty-kandy");
    await expect(visitor.getByRole("heading", { level: 1 })).toContainText("Serendib Renamed");
    await expect(visitor.getByRole("link", { name: "081 234 5678" })).toHaveAttribute("href", "tel:0812345678");
  });

  await test.step("a holiday can be added and removed", async () => {
    await page.goto("/admin/staff");
    await page.getByText("Time off", { exact: true }).click();
    await page.getByLabel("Note").fill("Poya day");
    await page.getByRole("button", { name: "Add time off" }).click();
    const entry = page.getByRole("listitem").filter({ hasText: "Poya day" });
    await expect(entry).toContainText("Whole salon");
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/timeoff.png` });
    await entry.getByRole("button", { name: /^Remove time off/ }).click();
    await expect(page.getByText("No time off planned")).toBeVisible();
  });

  await test.step("an archived service disappears for clients", async () => {
    await page.goto("/admin/services");
    const service = page.getByRole("listitem").filter({ has: page.getByRole("button", { name: "Archive" }) }).first();
    const name = (await service.locator("p").first().innerText()).trim();
    await service.getByRole("button", { name: "Archive" }).click();
    await expect(page.getByRole("button", { name: "Restore" })).toBeVisible();
    await visitor.reload();
    await expect(visitor.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(visitor.getByText(name, { exact: true })).toHaveCount(0);
  });

  expect(problems).toEqual([]);
});
