import { getLang, t } from "./i18n";
import { serverText } from "./server-text";

export type Org = { id: string; name: string; role: "owner" | "viewer" };
export type Session = { token: string; org: Org; orgs: Org[] };

export function loadSession(): Session | null {
  const raw = sessionStorage.getItem("session");
  return raw ? (JSON.parse(raw) as Session) : null;
}

export function saveSession(session: Session | null, expired = false) {
  if (expired) sessionStorage.setItem("expired", "1");
  else sessionStorage.removeItem("expired");
  if (session) sessionStorage.setItem("session", JSON.stringify(session));
  else sessionStorage.removeItem("session");
  window.dispatchEvent(new Event("session"));
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export const sessionExpired = () => sessionStorage.getItem("expired") !== null;

const FIELDS: Record<string, [string, string]> = {
  email: ["E-posta", "E-mail"], password: ["Parola", "Password"], org_name: ["İşletme adı", "Business name"],
  name: ["Ad", "Name"], iban: ["IBAN", "IBAN"], opening_balance: ["Açılış bakiyesi", "Opening balance"],
  question: ["Soru", "Question"], rule_pattern: ["Kural metni", "Rule text"],
};

function describeField({ loc, type, msg = "", ctx }: any): string {
  const field = String(loc?.at(-1));
  let problem = t("geçersiz değer", "invalid value");
  if (type === "missing") problem = t("zorunlu", "required");
  else if (type === "string_too_short") problem = t(`en az ${ctx?.min_length} karakter olmalı`, `needs at least ${ctx?.min_length} characters`);
  else if (type === "string_too_long") problem = t(`en fazla ${ctx?.max_length} karakter olabilir`, `allows at most ${ctx?.max_length} characters`);
  else if (msg.includes("checksum")) problem = t("kontrol basamakları hatalı", "check digits are wrong");
  else if (msg.includes("24 digits")) problem = t("TR ve ardından 24 rakam olmalı", "must be TR followed by 24 digits");
  else if (field === "email") problem = t("geçerli bir adres girin", "enter a valid address");
  return `${FIELDS[field] ? t(...FIELDS[field]) : field}: ${problem}`;
}

function describeError(body: any, status: number): string {
  const detail = body?.detail;
  if (typeof detail === "string") return serverText(detail);
  if (Array.isArray(detail)) return detail.map(describeField).join(", ");
  if (status === 413) return t("Dosya en fazla 5 MB olabilir", "A file can be at most 5 MB"); // the proxy answers this one itself
  return t(`İstek başarısız oldu (${status})`, `The request failed (${status})`);
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const session = loadSession();
  const headers = new Headers(init.headers);
  headers.set("Accept-Language", getLang());
  if (session) {
    headers.set("Authorization", `Bearer ${session.token}`);
    headers.set("X-Org-Id", session.org.id);
  }
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(`/api${path}`, { ...init, headers }).catch(() => {
    throw new ApiError(0, t("Sunucuya ulaşılamadı. Bağlantınızı kontrol edip yeniden deneyin.", "The server cannot be reached. Check your connection and try again."));
  });
  const body = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    // A late reply to an old token must not end a newer session.
    if (response.status === 401 && session && loadSession()?.token === session.token) saveSession(null, true);
    throw new ApiError(response.status, describeError(body, response.status));
  }
  return body as T;
}
