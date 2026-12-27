// The console must show Sri Lankan days and times even when the browser is somewhere else.
process.env.TZ = "America/New_York";

import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../lib/salonTime.ts", import.meta.url), "utf8");
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } });
const time = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`);

const JUST_AFTER_MIDNIGHT = new Date("2026-11-09T19:00:00Z"); // Tuesday 10 November, 00:30 in Colombo

test("reads the Sri Lankan day and time", () => {
  assert.equal(time.toIsoDate(JUST_AFTER_MIDNIGHT), "2026-11-10");
  assert.equal(time.formatTime(JUST_AFTER_MIDNIGHT), "00:30");
  assert.equal(time.minutesOfDay(JUST_AFTER_MIDNIGHT), 30);
  assert.equal(time.weekday(JUST_AFTER_MIDNIGHT), 1);
  assert.equal(time.formatDate(JUST_AFTER_MIDNIGHT, { day: "numeric" }), "10");
});

test("moves between days", () => {
  const day = time.startOfDay(JUST_AFTER_MIDNIGHT);
  assert.equal(day.toISOString(), "2026-11-09T18:30:00.000Z");
  assert.equal(time.toIsoDate(time.addDays(day, 30)), "2026-12-10");
  assert.ok(time.isSameDay(day, JUST_AFTER_MIDNIGHT));
  assert.equal(time.fromIsoDate("2026-11-10").getTime(), day.getTime());
});
