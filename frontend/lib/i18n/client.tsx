"use client";

import { createContext, ReactNode, useContext, useMemo } from "react";
import { Language, Messages, translator } from "./core";

const LanguageContext = createContext<{ lang: Language; messages: Messages; offered: Language[] }>({ lang: "en", messages: {}, offered: ["en"] });

interface LanguageProviderProps {
  lang: Language;
  messages?: Messages;
  /** The languages a visitor can choose. */
  offered?: Language[];
  children: ReactNode;
}

export function LanguageProvider({ lang, messages = {}, offered = ["en"], children }: LanguageProviderProps) {
  const value = useMemo(() => ({ lang, messages, offered }), [lang, messages, offered]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export const useLanguage = () => useContext(LanguageContext);

export function useT() {
  const { lang, messages } = useLanguage();
  return useMemo(() => translator(lang, messages), [lang, messages]);
}
