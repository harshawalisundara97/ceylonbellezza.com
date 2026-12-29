// Text that visitors see comes from the language files, and every language has all of it.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { languageFile, placeholders, siteText } from "../scripts/languages.mjs";

const { keys, loose } = siteText();
const core = readFileSync(new URL("../lib/i18n/core.ts", import.meta.url), "utf8");

test("no public page has text outside the language files", () => {
  assert.ok(keys.length > 200);
  assert.deepEqual(loose, [], "wrap these in t()");
});

for (const lang of ["si", "ta"]) {
  const messages = JSON.parse(readFileSync(languageFile(lang), "utf8"));

  test(`${lang}: has every sentence and nothing else`, () => {
    assert.deepEqual(keys.filter((key) => !(key in messages)), [], "missing: run `npm run languages`");
    assert.deepEqual(Object.keys(messages).filter((key) => !keys.includes(key)), [], "unused: run `npm run languages`");
  });

  test(`${lang}: translations keep their {names}`, () => {
    assert.deepEqual(keys.filter((key) => messages[key] && placeholders(messages[key]) !== placeholders(key)), []);
  });

  test(`${lang}: is offered to visitors only when complete`, () => {
    const reviewed = core.match(new RegExp(`^  ${lang}: \\{.*reviewed: (true|false)`, "m"))[1];
    if (reviewed === "true") assert.deepEqual(keys.filter((key) => !messages[key]), [], "not translated");
  });
}
