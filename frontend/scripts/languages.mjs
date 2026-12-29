// The visitor-facing text of the site, and the files that hold its translations.
// `npm run languages` adds new sentences to si.json and ta.json as "" (shown in English until translated)
// and removes the ones the site no longer uses.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const IN_ENGLISH_ONLY = /(^|\/)(admin|platform)\/|opengraph-image|lib\/structuredData/;
const TEXT_ATTRIBUTES = new Set(["alt", "aria-label", "description", "hint", "label", "message", "placeholder", "title"]);
const NAMES = /^(Ceylon|Bellezza|Ceylon Bellezza\.?|Rs\.|&nbsp;|©|\+94[ X\d]*|\s)+$/;

export const languageFile = (lang) => join(ROOT, "lib/i18n", `${lang}.json`);
export const placeholders = (text) => (text.match(/\{\w+\}/g) ?? []).sort().join();

function strings(node) {
  if (ts.isStringLiteralLike(node)) return [node.text];
  if (ts.isConditionalExpression(node)) return [...strings(node.whenTrue), ...strings(node.whenFalse)];
  return [];
}

/** `keys`: every sentence given to t() or msg(). `loose`: text on a public page that skips the language files. */
export function siteText() {
  const keys = new Set();
  const loose = [];
  for (const folder of ["app", "components", "lib"]) {
    for (const name of readdirSync(join(ROOT, folder), { recursive: true })) {
      const file = join(folder, name).replaceAll("\\", "/");
      if (!/\.tsx?$/.test(file) || IN_ENGLISH_ONLY.test(file)) continue;
      const source = ts.createSourceFile(file, readFileSync(join(ROOT, file), "utf8"), ts.ScriptTarget.Latest, true);
      const report = (node, text) => {
        if (/\p{L}/u.test(text) && !NAMES.test(text)) loose.push(`${file}:${source.getLineAndCharacterOfPosition(node.getStart()).line + 1} ${text.trim()}`);
      };
      const visit = (node) => {
        if (ts.isCallExpression(node) && ["t", "t.rich", "msg"].includes(node.expression.getText()) && node.arguments.length > 0) {
          strings(node.arguments[0]).forEach((text) => keys.add(text));
        }
        if (ts.isJsxText(node)) report(node, node.text);
        if (ts.isJsxAttribute(node) && TEXT_ATTRIBUTES.has(node.name.getText()) && node.initializer && ts.isStringLiteral(node.initializer)) {
          report(node, node.initializer.text);
        }
        ts.forEachChild(node, visit);
      };
      visit(source);
    }
  }
  return { keys: [...keys].sort(), loose };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { keys } = siteText();
  for (const lang of ["si", "ta"]) {
    const old = JSON.parse(readFileSync(languageFile(lang), "utf8"));
    writeFileSync(languageFile(lang), `${JSON.stringify(Object.fromEntries(keys.map((key) => [key, old[key] ?? ""])), null, 2)}\n`);
    console.log(`${lang}: ${keys.filter((key) => old[key]).length} of ${keys.length} translated`);
  }
}
