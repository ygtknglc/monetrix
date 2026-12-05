import { useSyncExternalStore } from "react";

export type Lang = "tr" | "en";

/** The user's choice; until there is one, Turkish for a Turkish browser and English for everyone else. */
export function getLang(): Lang {
  const saved = localStorage.getItem("lang");
  if (saved === "tr" || saved === "en") return saved;
  return navigator.language?.toLowerCase().startsWith("tr") ? "tr" : "en";
}

/** Picks the text for the current language. Both versions sit side by side where they are shown. */
export const t = (tr: string, en: string) => (getLang() === "tr" ? tr : en);

export const locale = () => t("tr-TR", "en-GB");

export function setLang(lang: Lang) {
  localStorage.setItem("lang", lang);
  window.dispatchEvent(new Event("lang"));
}

function subscribe(changed: () => void) {
  window.addEventListener("lang", changed);
  return () => window.removeEventListener("lang", changed);
}

export const useLang = () => useSyncExternalStore(subscribe, getLang);
