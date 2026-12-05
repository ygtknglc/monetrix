import { t } from "../i18n";
import { ChartSpline, ShieldCheck, Sparkles, Upload } from "lucide-react";
import { type FormEvent, useState } from "react";
import { sessionExpired } from "../api";
import { useAuth } from "../auth";
import { LangSwitch, Logo, TAGLINE } from "../ui";

export default function Login() {
  const { login, register } = useAuth();
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = String(data.get("email"));
    const password = String(data.get("password"));
    setBusy(true);
    try {
      if (creating) await register(email, password, String(data.get("org")));
      else await login(email, password);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <section className="auth-story">
        <Logo />
        <div>
          <h1 lang="en">{TAGLINE}</h1>
          <p>{t("Paranızın nereye gittiğini görün. Banka dökümünüzü yükleyin; gelir, gider ve bakiye seyriniz tek sayfada.", "See where your money goes. Upload a bank statement and follow income, spending and balance on one page.")}</p>
        </div>
        <ul>
          <li><Upload size={18} aria-hidden />{t("CSV ve Excel dökümü yükleyin", "Upload CSV and Excel statements")}</li>
          <li><ChartSpline size={18} aria-hidden />{t("Nakit akışını ay ay izleyin", "Follow cash flow month by month")}</li>
          <li className="ai"><Sparkles size={18} aria-hidden />{t("Yapay zekâ ile Türkçe soru sorun, işlemleri kategorileyin", "Ask questions and categorize transactions with AI")}</li>
          <li><ShieldCheck size={18} aria-hidden />{t("Her işletmenin verisi ayrı tutulur", "Each business keeps its data separate")}</li>
        </ul>
      </section>
      <main>
        <LangSwitch />
        <h2>{creating ? t("Hesap oluşturun", "Create your account") : t("Tekrar hoş geldiniz", "Welcome back")}</h2>
        {sessionExpired() && !error && <p role="status">{t("Oturumunuzun süresi doldu. Yeniden giriş yapın.", "Your session has expired. Sign in again.")}</p>}
        <form onSubmit={submit}>
          {creating && <label>{t("İşletme adı", "Business name")}<input name="org" required maxLength={200} /></label>}
          <label>{t("E-posta", "E-mail")}<input name="email" type="email" required autoComplete="email" /></label>
          <label>
            {t("Parola", "Password")}{creating && t(" (en az 12 karakter)", " (at least 12 characters)")}
            <input name="password" type="password" required minLength={creating ? 12 : 1} maxLength={128}
              autoComplete={creating ? "new-password" : "current-password"} />
          </label>
          {error && <p role="alert">{error}</p>}
          <button disabled={busy}>{creating ? t("Hesap oluştur", "Create account") : t("Giriş yap", "Sign in")}</button>
          <button type="button" className="quiet" onClick={() => { setCreating(!creating); setError(""); }}>
            {creating ? t("Zaten hesabım var", "I already have an account") : t("Yeni hesap oluştur", "Create a new account")}
          </button>
        </form>
      </main>
    </div>
  );
}
