import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { expect, test } from "@playwright/test";
import { signIn, signInOperator } from "./helpers.mjs";

const axe = await readFile(createRequire(import.meta.url).resolve("axe-core/axe.min.js"), "utf8");
const RULES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"];

/** Lists what axe finds on the page, as "rule: element". */
async function problems(page, path) {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
  await page.evaluate(axe);
  return page.evaluate(async (tags) => {
    const { violations } = await window.axe.run(document, { runOnly: tags });
    return violations.flatMap((v) => v.nodes.map((n) => `${v.id}: ${n.target.join(" ")} ${n.any[0]?.message ?? ""}`));
  }, RULES);
}

async function check(page, paths) {
  for (const path of paths) {
    expect.soft(await problems(page, path), path).toEqual([]);
  }
}

// Animations would be measured half-way, when text is still see-through.
test.use({ contextOptions: { reducedMotion: "reduce" } });

test("public pages have no known accessibility problems", async ({ page }) => {
  await check(page, ["/", "/search", "/salons/glamour-lk", "/join", "/account", "/booking", "/forgot-password", "/admin/login"]);
  await page.setViewportSize({ width: 375, height: 800 });
  await check(page, ["/", "/search", "/salons/glamour-lk"]);
});

test("the salon console has no known accessibility problems", async ({ page }) => {
  await signIn(page, "owner@glamour.lk");
  await check(page, ["", "/bookings", "/clients", "/services", "/staff", "/gallery", "/content", "/profile", "/sign-ins", "/sales", "/products", "/offers", "/expenses", "/reports", "/commission", "/account"].map((p) => `/admin${p}`));
});

test("the operator console has no known accessibility problems", async ({ page }) => {
  await signInOperator(page);
  await check(page, ["", "/leads", "/reviews", "/reports", "/activity", "/system", "/account"].map((p) => `/platform${p}`));
});

test("the skip link and the chat work with the keyboard", async ({ page }) => {
  await page.goto("/salons/glamour-lk");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#content")).toBeFocused();

  await page.getByRole("button", { name: "Ask about salons" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Your question")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Ask about salons" })).toBeFocused();
});

test("the phone menu of the console keeps and returns the focus", async ({ page }) => {
  await signIn(page, "owner@glamour.lk");
  await page.setViewportSize({ width: 375, height: 800 });
  const opener = page.getByRole("button", { name: "Open menu" });
  await opener.focus();
  await page.keyboard.press("Enter");
  const menu = page.getByRole("dialog", { name: "Menu" });
  await page.keyboard.press("Shift+Tab");
  await page.keyboard.press("Shift+Tab");
  await expect(menu.locator(":focus")).toHaveCount(1);
  await page.keyboard.press("Escape");
  await expect(opener).toBeFocused();
});
