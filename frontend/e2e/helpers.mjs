/** Signs a demo salon owner in to the console. */
export async function signIn(page, email) {
  await page.goto("/admin/login");
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(process.env.DEMO_OWNER_PASSWORD);
  await page.locator("button[type=submit]").click();
  await page.waitForURL((url) => url.pathname !== "/admin/login");
}
