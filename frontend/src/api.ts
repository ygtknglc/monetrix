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

// The interface is Turkish; these are the server's English messages that can reach it.
const MESSAGES: Record<string, string> = {
  "Not authenticated": "Oturum açmanız gerekiyor",
  "No access to this organization": "Bu işletmeye erişiminiz yok",
  "Owner role required": "Bu işlemi yalnız işletme sahibi yapabilir",
  "Email already registered": "Bu e-posta zaten kayıtlı",
  "Invalid email or password": "E-posta ya da parola hatalı",
  "Too many failed logins, try again later": "Çok fazla hatalı giriş. Bir süre sonra yeniden deneyin",
  "No registered user with this email": "Bu e-postayla kayıtlı kullanıcı yok",
  "Already a member": "Bu kişi zaten üye",
  "Not a member": "Bu kişi üye değil. Sayfayı yenileyin",
  "Cannot remove the last owner": "Son işletme sahibi çıkarılamaz",
  "Anomaly not found": "Bulgu bulunamadı. Sayfayı yenileyin",
};
const FIELDS: Record<string, string> = {
  email: "E-posta", password: "Parola", org_name: "İşletme adı", name: "Ad", iban: "IBAN",
  opening_balance: "Açılış bakiyesi", question: "Soru", rule_pattern: "Kural metni",
};

function describeField({ loc, type, msg = "", ctx }: any): string {
  const field = String(loc?.at(-1));
  let problem = "geçersiz değer";
  if (type === "missing") problem = "zorunlu";
  else if (type === "string_too_short") problem = `en az ${ctx?.min_length} karakter olmalı`;
  else if (type === "string_too_long") problem = `en fazla ${ctx?.max_length} karakter olabilir`;
  else if (msg.includes("checksum")) problem = "kontrol basamakları hatalı";
  else if (msg.includes("24 digits")) problem = "TR ve ardından 24 rakam olmalı";
  else if (field === "email") problem = "geçerli bir adres girin";
  return `${FIELDS[field] ?? field}: ${problem}`;
}

function describeError(body: any, status: number): string {
  const detail = body?.detail;
  if (typeof detail === "string") return MESSAGES[detail] ?? detail;
  if (Array.isArray(detail)) return detail.map(describeField).join(", ");
  if (status === 413) return "Dosya en fazla 5 MB olabilir"; // the proxy answers this one itself
  return `İstek başarısız oldu (${status})`;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const session = loadSession();
  const headers = new Headers(init.headers);
  if (session) {
    headers.set("Authorization", `Bearer ${session.token}`);
    headers.set("X-Org-Id", session.org.id);
  }
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(`/api${path}`, { ...init, headers }).catch(() => {
    throw new ApiError(0, "Sunucuya ulaşılamadı. Bağlantınızı kontrol edip yeniden deneyin.");
  });
  const body = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    // A late reply to an old token must not end a newer session.
    if (response.status === 401 && session && loadSession()?.token === session.token) saveSession(null, true);
    throw new ApiError(response.status, describeError(body, response.status));
  }
  return body as T;
}
