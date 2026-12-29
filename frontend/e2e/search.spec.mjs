import { expect, test } from "@playwright/test";

const KANDY = { latitude: 7.2906, longitude: 80.6337 };

test("a visitor finds salons by service, city, day and distance", async ({ browser }) => {
  const context = await browser.newContext({ geolocation: KANDY, permissions: ["geolocation"] });
  const page = await context.newPage();
  const problems = [];
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  const cards = page.getByRole("article");

  await page.goto("/");
  await page.getByPlaceholder("Haircut, facial").fill("haircut");
  await page.getByRole("button", { name: "Find salons" }).click();
  await page.waitForURL("**/search?service=haircut");
  await expect(cards.first()).toContainText(/haircut/i);
  const all = await cards.count();

  await page.getByRole("button", { name: /^Kandy/ }).click();
  await expect(page).toHaveURL(/location=Kandy/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Salons in Kandy");

  await page.goto("/search");
  await page.getByRole("button", { name: "Near me" }).click();
  await expect(cards.first()).toContainText("km away");
  expect(page.url()).not.toMatch(/7\.29|80\.63/);
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/search.png` });

  await page.getByLabel("Search by service or salon").fill("zzzz");
  await expect(page.getByText("No salons match your search")).toBeVisible();
  await page.getByRole("button", { name: "Clear all filters" }).click();
  await expect(cards.first()).toBeVisible();
  expect(all).toBeGreaterThan(0);
  expect(problems).toEqual([]);
  await context.close();
});
