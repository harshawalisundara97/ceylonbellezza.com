import { cache } from "react";
import { cookies } from "next/headers";
import { Language, LANGUAGE_COOKIE, LANGUAGES, Messages, translator } from "./core";

/** DRAFT_LANGUAGES=1, when building and running, also offers what nobody has reviewed. Never set it on the live site. */
export const offeredLanguages = (): Language[] =>
  (Object.keys(LANGUAGES) as Language[]).filter((lang) => LANGUAGES[lang].reviewed || process.env.DRAFT_LANGUAGES === "1");

const LOAD: Record<Language, () => Promise<Messages>> = {
  en: async () => ({}),
  si: () => import("./si.json").then((file) => file.default),
  ta: () => import("./ta.json").then((file) => file.default),
};

export const getLanguage = cache(async (): Promise<{ lang: Language; messages: Messages }> => {
  const offered = offeredLanguages();
  // Reading cookies stops a page from being prepared in advance, so not while there is nothing to choose.
  const chosen = offered.length > 1 ? (await cookies()).get(LANGUAGE_COOKIE)?.value : undefined;
  const lang = offered.find((one) => one === chosen) ?? "en";
  return { lang, messages: await LOAD[lang]() };
});

export async function getT() {
  const { lang, messages } = await getLanguage();
  return translator(lang, messages);
}
