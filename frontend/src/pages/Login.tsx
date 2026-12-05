import { ChartSpline, ShieldCheck, Upload } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useAuth } from "../auth";
import { Logo } from "../ui";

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
          <h1>Paranızın nereye gittiğini görün</h1>
          <p>Banka dökümünüzü yükleyin; gelir, gider ve bakiye seyriniz tek sayfada.</p>
        </div>
        <ul>
          <li><Upload size={18} aria-hidden />CSV ve Excel dökümü yükleyin</li>
          <li><ChartSpline size={18} aria-hidden />Nakit akışını ay ay izleyin</li>
          <li><ShieldCheck size={18} aria-hidden />Her işletmenin verisi ayrı tutulur</li>
        </ul>
      </section>
      <main>
        <h2>{creating ? "Hesap oluşturun" : "Tekrar hoş geldiniz"}</h2>
        <form onSubmit={submit}>
          {creating && <label>İşletme adı<input name="org" required maxLength={200} /></label>}
          <label>E-posta<input name="email" type="email" required autoComplete="email" /></label>
          <label>
            Parola{creating && " (en az 12 karakter)"}
            <input name="password" type="password" required minLength={creating ? 12 : 1} maxLength={128}
              autoComplete={creating ? "new-password" : "current-password"} />
          </label>
          {error && <p role="alert">{error}</p>}
          <button disabled={busy}>{creating ? "Hesap oluştur" : "Giriş yap"}</button>
          <button type="button" className="quiet" onClick={() => { setCreating(!creating); setError(""); }}>
            {creating ? "Zaten hesabım var" : "Yeni hesap oluştur"}
          </button>
        </form>
      </main>
    </div>
  );
}
