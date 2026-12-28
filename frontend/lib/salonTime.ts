/**
 * Dates and times as they are in Sri Lanka, whatever the visitor's own time
 * zone is. A "day" is the Date of its midnight there. Sri Lanka has no
 * daylight saving, so the offset is fixed.
 */
const TIME_ZONE = "Asia/Colombo";
const OFFSET_MS = 330 * 60_000;
const DAY_MS = 24 * 60 * 60_000;

/** Sri Lankan clock values, readable with the getUTC… methods. */
function clock(d: Date): Date {
  return new Date(d.getTime() + OFFSET_MS);
}

/** YYYY-MM-DD */
export function toIsoDate(d: Date): string {
  return clock(d).toISOString().slice(0, 10);
}

export function fromIsoDate(iso: string): Date {
  return new Date(`${iso}T00:00:00+05:30`);
}

export function startOfDay(d: Date): Date {
  return fromIsoDate(toIsoDate(d));
}

export function addDays(d: Date, days: number): Date {
  return new Date(d.getTime() + days * DAY_MS);
}

export function isSameDay(a: Date, b: Date): boolean {
  return toIsoDate(a) === toIsoDate(b);
}

export function minutesOfDay(d: Date): number {
  return clock(d).getUTCHours() * 60 + clock(d).getUTCMinutes();
}

/** 0 = Monday, as in the API. */
export function weekday(d: Date): number {
  return (clock(d).getUTCDay() + 6) % 7;
}

export function formatTime(value: string | Date): string {
  return new Date(value).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: TIME_ZONE });
}

export function formatDate(
  value: string | Date,
  options: Intl.DateTimeFormatOptions = { day: "numeric", month: "short", year: "numeric" }
): string {
  return new Date(value).toLocaleDateString("en-GB", { ...options, timeZone: TIME_ZONE });
}

/** "Wed, 30 Dec, 10:30" */
export function formatWhen(value: string | Date): string {
  return `${formatDate(value, { weekday: "short", day: "numeric", month: "short" })}, ${formatTime(value)}`;
}
