import { locale, t } from "./i18n";

export const formatNumber = (value: number, options?: Intl.NumberFormatOptions) =>
  new Intl.NumberFormat(locale(), options).format(value);

export const formatTRY = (value: string | number) =>
  formatNumber(Number(value), { style: "currency", currency: "TRY", currencyDisplay: "narrowSymbol" });

export const formatCompact = (value: number) => formatNumber(value, { notation: "compact" });

export const formatDate = (iso: string) => iso.split("-").reverse().join(t(".", "/"));

export const formatMonth = (key: string) =>
  new Intl.DateTimeFormat(locale(), { month: "short", year: "2-digit", timeZone: "UTC" }).format(new Date(`${key}-01`));
