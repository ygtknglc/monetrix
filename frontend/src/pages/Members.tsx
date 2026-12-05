import { type FormEvent, useState } from "react";
import { api } from "../api";
import { useApi } from "../hooks";
import { PageHead } from "../ui";

type Member = { user_id: string; email: string; role: "owner" | "viewer"; you: boolean };
const ROLE = { owner: "İşletme sahibi", viewer: "Görüntüleyici" };

export default function Members() {
  const list = useApi<Member[]>("/members");
  const [removing, setRemoving] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<unknown>, done: string) {
    setBusy(true);
    setMessage("");
    setError("");
    try {
      await action();
      setMessage(done);
      setRemoving("");
      list.reload();
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const body = JSON.stringify({ email: data.get("email"), role: data.get("role") });
    if (await run(() => api("/members", { method: "POST", body }), "Üye eklendi. İşletmeyi görmek için yeniden giriş yapmalı."))
      form.reset();
  }

  const remove = (member: Member) =>
    run(() => api(`/members/${member.user_id}`, { method: "DELETE" }), "Üye çıkarıldı; erişimi hemen sona erdi.");

  return (
    <>
      <PageHead title="Üyeler" hint="Bu işletmenin verilerini kimlerin görebildiği." />
      {message && <p role="status">{message}</p>}
      {(error || list.error) && <p role="alert">{error || list.error}</p>}
      {list.data && (
        <div className="card flush scroll">
          <table>
            <thead><tr><th>E-posta</th><th>Rol</th><th className="num">İşlem</th></tr></thead>
            <tbody>
              {list.data.map((m) => (
                <tr key={m.user_id}>
                  <td><strong>{m.email}</strong></td>
                  <td>{ROLE[m.role]}</td>
                  <td className="num">
                    {m.you ? <span className="badge">Siz</span> : removing === m.user_id ? (
                      <>
                        <button disabled={busy} onClick={() => remove(m)}>Evet, çıkar</button>{" "}
                        <button className="quiet" onClick={() => setRemoving("")}>Vazgeç</button>
                      </>
                    ) : (
                      <button className="secondary" onClick={() => setRemoving(m.user_id)}>Çıkar</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <form onSubmit={add} className="card">
        <div className="card-head"><h2>Üye ekle</h2><small>Kişinin önce kendi hesabını oluşturmuş olması gerekir.</small></div>
        <div className="fields">
          <label>E-posta<input name="email" type="email" required maxLength={320} /></label>
          <label>Rol
            <select name="role" defaultValue="viewer">
              <option value="viewer">Görüntüleyici (yalnız okur)</option>
              <option value="owner">İşletme sahibi (tam yetki)</option>
            </select>
          </label>
          <button disabled={busy}>Üye ekle</button>
        </div>
      </form>
    </>
  );
}
