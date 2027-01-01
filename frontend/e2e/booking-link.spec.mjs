import { expect, test } from "@playwright/test";
import { signIn } from "./helpers.mjs";

test("a salon prints its poster, and opening its link is counted once", async ({ page, browser }) => {
  await signIn(page, "owner@serendibbeauty.lk");
  await page.goto("/admin/booking-link");
  const poster = page.getByRole("listitem").filter({ hasText: "/b/serendib-beauty-kandy/poster" });
  await expect(poster).toContainText("0 opened in 30 days");
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/link.png` });

  await test.step("the poster is one A4 page", async () => {
    await page.emulateMedia({ media: "print" });
    await expect(page.getByText("Scan with your phone’s camera")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Your links" })).toBeHidden();
    const pdf = await page.pdf({ preferCSSPageSize: true, printBackground: true, path: process.env.SHOTS && `${process.env.SHOTS}/poster.pdf` });
    const text = pdf.toString("latin1");
    expect(text.match(/\/Type\s*\/Page\b/g)).toHaveLength(1);
    const [, width, height] = text.match(/\/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)/);
    expect([Math.round(width), Math.round(height)]).toEqual([595, 842]); // points
    await page.emulateMedia({ media: "screen" });
  });

  const visitor = await (await browser.newContext()).newPage();
  const counted = visitor.waitForResponse((response) => response.url().endsWith("/opens"));
  await visitor.goto("/b/serendib-beauty-kandy/poster");
  expect((await counted).status()).toBe(204);
  await expect(visitor).toHaveURL(/\/salons\/serendib-beauty-kandy#book$/);
  await visitor.reload(); // not counted again

  await page.reload();
  await expect(poster).toContainText("1 opened in 30 days");
  expect((await visitor.goto("/b/serendib-beauty-kandy/elsewhere")).status()).toBe(404);
});
