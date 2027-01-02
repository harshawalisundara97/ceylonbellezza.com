import { createHmac } from "node:crypto";

async function fillIn(page, path, email, password) {
  await page.goto(path);
  await page.locator("input[type=email]").fill(email);
  await page.locator("input[type=password]").fill(password);
  await page.locator("button[type=submit]").click();
  await page.waitForURL((url) => url.pathname !== path);
}

/** Signs a demo salon owner in to the console. */
export const signIn = (page, email) => fillIn(page, "/admin/login", email, process.env.DEMO_OWNER_PASSWORD);

/** Calls the API as the owner who is signed in on this page. */
export const callAsOwner = (page, path, method = "GET", body) =>
  page.evaluate(
    async ([path, method, body]) => {
      const headers = { "Content-Type": "application/json", Authorization: `Bearer ${localStorage.getItem("cb_admin_token")}` };
      const response = await fetch(`http://localhost:8000/dashboard${path}`, { method, headers, body: JSON.stringify(body) });
      if (!response.ok) throw new Error(await response.text());
      return response.json();
    },
    [path, method, body]
  );

/** What an authenticator app shows for this key, or will show `ahead` steps of 30 seconds later. */
export function authenticatorCode(key, ahead = 0) {
  const bits = [...key.replace(/=+$/, "")].map((letter) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(letter).toString(2).padStart(5, "0")).join("");
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000) + ahead));
  const digest = createHmac("sha1", Buffer.from(bits.match(/.{8}/g).map((byte) => parseInt(byte, 2)))).update(step).digest();
  return String((digest.readUInt32BE(digest[19] & 15) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

let operatorToken;

/** Signs in once and keeps the session for later tests: a code works only once. */
export async function signInOperator(page) {
  if (operatorToken) {
    await page.goto("/platform/login");
    await page.evaluate((token) => localStorage.setItem("cb_platform_token", token), operatorToken);
    await page.goto("/platform");
    return;
  }
  await page.goto("/platform/login");
  await page.locator("input[type=email]").fill("admin@ceylonbellezza.com");
  await page.locator("input[type=password]").fill(process.env.DEMO_PLATFORM_ADMIN_PASSWORD);
  await page.locator("button[type=submit]").click();
  await page.getByLabel("Code").fill(authenticatorCode(process.env.DEMO_PLATFORM_ADMIN_TWO_STEP_KEY));
  await page.locator("button[type=submit]").click();
  await page.waitForURL("**/platform");
  operatorToken = await page.evaluate(() => localStorage.getItem("cb_platform_token"));
}
