import { t } from "../i18n";
import { Landmark } from "lucide-react";
import { type FormEvent, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { formatTRY } from "../format";
import { type Account, useApi } from "../hooks";
import { Empty, PageHead } from "../ui";

export default function Accounts() {
  const owner = useAuth().session?.org.role === "owner";
  const accounts = useApi<Account[]>("/accounts");
  const [error, setError] = useState("");
  const [editing, setEditing] = useState("");

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      await api("/accounts", {
        method: "POST",
        body: JSON.stringify({
          name: data.get("name"),
          iban: data.get("iban") || null,
          opening_balance: String(data.get("opening")).replace(",", "."),
        }),
      });
      form.reset();
      setError("");
      accounts.reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function setOpening(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = String(new FormData(event.currentTarget).get("opening"));
    try {
      await api(`/accounts/${editing}`, {
        method: "PATCH",
        body: JSON.stringify({ opening_balance: value.replace(",", ".") }),
      });
      setError("");
      setEditing("");
      accounts.reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <>
      <PageHead title={t("Hesaplar", "Accounts")} hint={t("Açılış bakiyesi, en eski işlemden önceki bakiyedir.", "The opening balance is the balance before the oldest transaction.")} />
      {(error || accounts.error) && <p role="alert">{error || accounts.error}</p>}
      {accounts.data?.length === 0 && (
        <Empty icon={<Landmark aria-hidden />}>{t("Henüz hesap yok. Döküm yüklemek için önce bir hesap ekleyin.", "No accounts yet. Add one before uploading a statement.")}</Empty>
      )}
      {!!accounts.data?.length && (
        <div className="account-grid">
          {accounts.data.map((a) => (
            <article className="card" key={a.id}>
              <div className="row"><span className="icon-tile"><Landmark aria-hidden /></span>
                <div><h2>{a.name}</h2><small>{a.iban_masked ?? t("IBAN girilmedi", "No IBAN")}</small></div>
              </div>
              <div><small>{t("Açılış bakiyesi", "Opening balance")}</small><div className="value">{formatTRY(a.opening_balance)}</div></div>
              {owner && (editing === a.id ? (
                <form className="row" onSubmit={setOpening}>
                  <label>{t("Yeni bakiye", "New balance")}<input name="opening" required inputMode="decimal" defaultValue={a.opening_balance} autoFocus /></label>
                  <button>{t("Kaydet", "Save")}</button>
                  <button type="button" className="quiet" onClick={() => setEditing("")}>{t("Vazgeç", "Cancel")}</button>
                </form>
              ) : (
                <button className="secondary" onClick={() => setEditing(a.id)}>{t("Bakiyeyi düzelt", "Correct the balance")}</button>
              ))}
            </article>
          ))}
        </div>
      )}
      {owner && (
        <form onSubmit={add} className="card">
          <div className="card-head"><h2>{t("Yeni hesap", "New account")}</h2></div>
          <div className="fields">
            <label>{t("Hesap adı", "Account name")}<input name="name" required maxLength={200} /></label>
            <label>{t("IBAN (isteğe bağlı)", "IBAN (optional)")}<input name="iban" maxLength={64} placeholder="TR…" /></label>
            <label>{t("Açılış bakiyesi", "Opening balance")}<input name="opening" required inputMode="decimal" defaultValue="0" /></label>
            <button>{t("Hesap ekle", "Add account")}</button>
          </div>
        </form>
      )}
    </>
  );
}
