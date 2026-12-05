import { t } from "./i18n";
import { createContext, type ReactNode, useContext, useEffect, useState } from "react";
import { api, loadSession, type Org, saveSession, type Session } from "./api";

type Auth = {
  session: Session | null;
  login(email: string, password: string): Promise<void>;
  register(email: string, password: string, orgName: string): Promise<void>;
  switchOrg(id: string): void;
  logout(): void;
};

const Context = createContext<Auth | null>(null);
export const useAuth = () => useContext(Context)!;

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState(loadSession);
  useEffect(() => {
    const sync = () => setSession(loadSession());
    window.addEventListener("session", sync);
    return () => window.removeEventListener("session", sync);
  }, []);

  const auth: Auth = {
    session,
    async login(email, password) {
      const body = await api<{ token: string; orgs: Org[] }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      if (!body.orgs.length) throw new Error(t("Bu kullanıcının bağlı olduğu bir işletme yok", "This user does not belong to any business"));
      saveSession({ token: body.token, org: body.orgs[0], orgs: body.orgs });
    },
    async register(email, password, orgName) {
      const body = await api<{ token: string; org_id: string }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password, org_name: orgName }),
      });
      const org: Org = { id: body.org_id, name: orgName, role: "owner" };
      saveSession({ token: body.token, org, orgs: [org] });
    },
    switchOrg(id) {
      const org = session?.orgs.find((o) => o.id === id);
      if (session && org) saveSession({ ...session, org });
    },
    logout() {
      // Revokes the token on the server; signing out here must work even if that fails.
      api("/auth/logout", { method: "POST" }).catch(() => {});
      saveSession(null);
    },
  };
  return <Context.Provider value={auth}>{children}</Context.Provider>;
}
