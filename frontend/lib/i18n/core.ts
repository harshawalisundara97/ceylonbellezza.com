import { Fragment, createElement, ReactNode } from "react";
import { formatDate, formatTime } from "@/lib/salonTime";

/**
 * The English sentence is the key: t("Choose a time"). Translations are in si.json and ta.json.
 * tests/i18n.test.mjs fails when one is missing, no longer used, or lost a {name}.
 */
export type Language = "en" | "si" | "ta";
export type Messages = Record<string, string>;

/** `reviewed` puts a language in the switch. Only a fluent speaker who read all of it may say so. */
export const LANGUAGES: Record<Language, { name: string; reviewed: boolean }> = {
  en: { name: "English", reviewed: true },
  si: { name: "සිංහල", reviewed: false },
  ta: { name: "தமிழ்", reviewed: false },
};

export const LANGUAGE_COOKIE = "language";

/** Marks text outside a component for the language files. Pass it to t() where it is shown. */
export const msg = (text: string) => text;

/** The words of English dates, for the language files: browsers do not all know Sinhala ones. */
export const DATE_WORDS = [
  msg("Monday"), msg("Tuesday"), msg("Wednesday"), msg("Thursday"), msg("Friday"), msg("Saturday"), msg("Sunday"),
  msg("Mon"), msg("Tue"), msg("Wed"), msg("Thu"), msg("Fri"), msg("Sat"), msg("Sun"),
  msg("January"), msg("February"), msg("March"), msg("April"), msg("May"), msg("June"),
  msg("July"), msg("August"), msg("September"), msg("October"), msg("November"), msg("December"),
  msg("Jan"), msg("Feb"), msg("Mar"), msg("Apr"), msg("Jun"), msg("Jul"), msg("Aug"), msg("Sept"), msg("Oct"), msg("Nov"), msg("Dec"),
];

export interface Translate {
  (text: string, values?: Record<string, string | number>): string;
  /** The same with elements as values. */
  rich: (text: string, values: Record<string, ReactNode>) => ReactNode;
  lang: Language;
  time: (value: string | Date) => string;
  date: (value: string | Date, options?: Intl.DateTimeFormatOptions) => string;
  when: (value: string | Date) => string;
}

export function translator(lang: Language, messages: Messages): Translate {
  const pattern = (text: string) => messages[text] || text;
  const t = (text: string, values: Record<string, string | number> = {}) =>
    pattern(text).replace(/\{(\w+)\}/g, (all, name) => (name in values ? String(values[name]) : all));
  const date = (value: string | Date, options?: Intl.DateTimeFormatOptions) => formatDate(value, options).replace(/[A-Za-z]+/g, pattern);
  return Object.assign(t, {
    lang,
    rich: (text: string, values: Record<string, ReactNode>) =>
      pattern(text)
        .split(/\{(\w+)\}/)
        .map((part, i) => createElement(Fragment, { key: i }, i % 2 ? values[part] : part)),
    time: formatTime,
    date,
    when: (value: string | Date) => `${date(value, { weekday: "short", day: "numeric", month: "short" })}, ${formatTime(value)}`,
  });
}
