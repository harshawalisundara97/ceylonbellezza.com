import { expect, test } from "@playwright/test";

/** Presses Tab until the element has the focus, so it fails if the keyboard can't get there. */
async function tabTo(page, target) {
  for (let i = 0; i < 80; i++) {
    if (await target.evaluate((element) => element === document.activeElement)) return;
    await page.keyboard.press("Tab");
  }
  throw new Error(`Tab never reached ${target}`);
}

// Runs after booking.spec.mjs, which gives this salon its opening hours.
test("a client books with the keyboard only", async ({ page }) => {
  await page.goto("/salons/glamour-lk");
  const form = page.getByRole("region", { name: "Book an appointment" });
  const press = async (target, key) => {
    await tabTo(page, target);
    await page.keyboard.press(key);
  };
  await press(form.locator("input[name=service]").first(), "Space");
  const days = form.locator("input[name=booking-day]:enabled");
  await expect(days.first()).toBeAttached();
  await tabTo(page, days.first());
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  const times = form.locator("input[name=booking-time]:enabled");
  await expect(times.first()).toBeAttached();
  await press(times.first(), "Space");
  for (const [label, text] of [["Full name", "Keyboard Client"], ["Phone", "0771112223"], ["Email", "keyboard@example.com"]]) {
    await tabTo(page, form.getByLabel(label));
    await page.keyboard.type(text);
  }
  await press(form.locator("input[name=gender]:enabled").first(), "Space");
  await press(form.locator("button[type=submit]"), "Enter");
  await expect(page.getByRole("heading", { name: "Request sent" })).toBeVisible();
});
