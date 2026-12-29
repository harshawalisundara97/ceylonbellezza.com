async function fillIn(page, path, email, password) {
  await page.goto(path);
  await page.locator("input[type=email]").fill(email);
  await page.locator("input[type=password]").fill(password);
  await page.locator("button[type=submit]").click();
  await page.waitForURL((url) => url.pathname !== path);
}

/** Signs a demo salon owner in to the console. */
export const signIn = (page, email) => fillIn(page, "/admin/login", email, process.env.DEMO_OWNER_PASSWORD);

export const signInOperator = (page) =>
  fillIn(page, "/platform/login", "admin@ceylonbellezza.com", process.env.DEMO_PLATFORM_ADMIN_PASSWORD);
