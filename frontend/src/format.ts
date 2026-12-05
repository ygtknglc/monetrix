const lira = new Intl.NumberFormat("tr-TR", { style: "currency", currency: "TRY" });

export const formatTRY = (value: string | number) => lira.format(Number(value));

export const formatDate = (iso: string) => iso.split("-").reverse().join(".");

export const formatMonth = (key: string) =>
  new Intl.DateTimeFormat("tr-TR", { month: "short", year: "2-digit", timeZone: "UTC" }).format(new Date(`${key}-01`));
