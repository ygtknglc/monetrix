export type Org = { id: string; name: string; role: "owner" | "viewer" };
export type Session = { token: string; org: Org; orgs: Org[] };

export function loadSession(): Session | null {
  const raw = sessionStorage.getItem("session");
  return raw ? (JSON.parse(raw) as Session) : null;
}

export function saveSession(session: Session | null) {
  if (session) sessionStorage.setItem("session", JSON.stringify(session));
  else sessionStorage.removeItem("session");
  window.dispatchEvent(new Event("session"));
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function describeError(body: any, status: number): string {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join(", ");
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
  const response = await fetch(`/api${path}`, { ...init, headers });
  const body = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && session) saveSession(null);
    throw new ApiError(response.status, describeError(body, response.status));
  }
  return body as T;
}
