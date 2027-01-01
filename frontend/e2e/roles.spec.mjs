import { expect, test } from "@playwright/test";
import { signIn } from "./helpers.mjs";

const STYLIST = "stylist@serendibbeauty.lk";
const PASSWORD = process.env.DEMO_OWNER_PASSWORD;

test("an owner gives a stylist a sign-in, and the stylist only gets their own bookings", async ({ page, browser }) => {
  await signIn(page, "owner@serendibbeauty.lk");

  let link;

  await test.step("the week calendar opens a day", async () => {
    await page.goto("/admin/bookings");
    await page.locator("label, button").filter({ hasText: /^Week$/ }).first().click();
    const table = page.getByRole("table", { name: "Bookings of the week by stylist" });
    await expect(table.getByRole("columnheader")).toHaveCount(8);
    const spills = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(spills).toBe(false);
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/week.png` });
    await table.getByRole("button", { name: /^Open Monday/ }).click();
    await expect(table).toHaveCount(0);
  });

  await test.step("add the sign-in", async () => {
    await page.goto("/admin/sign-ins");
    await page.getByLabel("Email", { exact: true }).fill(STYLIST);
    const access = page.getByLabel("Access", { exact: true });
    await access.selectOption(await access.locator("optgroup option").first().getAttribute("value"));
    await page.getByRole("button", { name: "Add sign-in" }).click();
    link = await page.getByRole("dialog").locator("#invitation-link").inputValue();
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/invitation.png` });
    await page.getByRole("dialog").getByRole("button", { name: "Done" }).click();
    await expect(page.getByRole("listitem").filter({ hasText: STYLIST })).toContainText("Has not chosen a password yet");
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/signins.png` });
  });

  await test.step("the stylist chooses a password and sees a smaller console", async () => {
    const stylist = await (await browser.newContext()).newPage();
    await stylist.goto(link);
    await stylist.getByLabel("New password (12 characters or more)").fill(PASSWORD);
    await stylist.getByLabel("New password again").fill(PASSWORD);
    await stylist.getByRole("button", { name: "Save new password" }).click();
    const saved = stylist.getByRole("status").filter({ hasText: "Your password is changed" });
    await saved.getByRole("link", { name: "Sign in" }).click();
    await stylist.waitForURL("**/admin/login");
    await signIn(stylist, STYLIST);
    await stylist.waitForURL("**/admin/bookings");
    const menu = stylist.getByRole("navigation", { name: "Console" });
    await expect(menu.getByRole("link")).toHaveText(["Bookings", "Clients", "Password and sign-in"]);
    await expect(stylist.getByRole("button", { name: "New booking" })).toHaveCount(0);
    await stylist.goto("/admin/services");
    await stylist.waitForURL("**/admin/bookings");
  });
});
