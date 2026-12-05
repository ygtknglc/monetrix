import { t } from "../i18n";
import { type FormEvent, useState } from "react";
import { api } from "../api";
import { useApi } from "../hooks";
import { PageHead } from "../ui";

type Member = { user_id: string; email: string; role: "owner" | "viewer"; you: boolean };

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
    if (await run(() => api("/members", { method: "POST", body }), t("Üye eklendi. İşletmeyi görmek için yeniden giriş yapmalı.", "Member added. They need to sign in again to see the business.")))
      form.reset();
  }

  const remove = (member: Member) =>
    run(() => api(`/members/${member.user_id}`, { method: "DELETE" }), t("Üye çıkarıldı; erişimi hemen sona erdi.", "Member removed; their access ended immediately."));

  return (
    <>
      <PageHead title={t("Üyeler", "Members")} hint={t("Bu işletmenin verilerini kimlerin görebildiği.", "Who can see this business's data.")} />
      {message && <p role="status">{message}</p>}
      {(error || list.error) && <p role="alert">{error || list.error}</p>}
      {list.data && (
        <div className="card flush scroll">
          <table>
            <thead><tr><th>{t("E-posta", "E-mail")}</th><th>{t("Rol", "Role")}</th><th className="num">{t("İşlem", "Action")}</th></tr></thead>
            <tbody>
              {list.data.map((m) => (
                <tr key={m.user_id}>
                  <td><strong>{m.email}</strong></td>
                  <td>{m.role === "owner" ? t("İşletme sahibi", "Owner") : t("Görüntüleyici", "Viewer")}</td>
                  <td className="num">
                    {m.you ? <span className="badge">{t("Siz", "You")}</span> : removing === m.user_id ? (
                      <>
                        <button disabled={busy} onClick={() => remove(m)}>{t("Evet, çıkar", "Yes, remove")}</button>{" "}
                        <button className="quiet" onClick={() => setRemoving("")}>{t("Vazgeç", "Cancel")}</button>
                      </>
                    ) : (
                      <button className="secondary" onClick={() => setRemoving(m.user_id)}>{t("Çıkar", "Remove")}</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <form onSubmit={add} className="card">
        <div className="card-head"><h2>{t("Üye ekle", "Add a member")}</h2><small>{t("Kişinin önce kendi hesabını oluşturmuş olması gerekir.", "The person needs to have registered first.")}</small></div>
        <div className="fields">
          <label>{t("E-posta", "E-mail")}<input name="email" type="email" required maxLength={320} /></label>
          <label>{t("Rol", "Role")}
            <select name="role" defaultValue="viewer">
              <option value="viewer">{t("Görüntüleyici (yalnız okur)", "Viewer (read only)")}</option>
              <option value="owner">{t("İşletme sahibi (tam yetki)", "Owner (full access)")}</option>
            </select>
          </label>
          <button disabled={busy}>{t("Üye ekle", "Add member")}</button>
        </div>
      </form>
    </>
  );
}
