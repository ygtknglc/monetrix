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
      <PageHead title="Hesaplar" hint="Açılış bakiyesi, en eski işlemden önceki bakiyedir." />
      {(error || accounts.error) && <p role="alert">{error || accounts.error}</p>}
      {accounts.data?.length === 0 && (
        <Empty icon={<Landmark aria-hidden />}>Henüz hesap yok. Döküm yüklemek için önce bir hesap ekleyin.</Empty>
      )}
      {!!accounts.data?.length && (
        <div className="account-grid">
          {accounts.data.map((a) => (
            <article className="card" key={a.id}>
              <div className="row"><span className="icon-tile"><Landmark aria-hidden /></span>
                <div><h2>{a.name}</h2><small>{a.iban_masked ?? "IBAN girilmedi"}</small></div>
              </div>
              <div><small>Açılış bakiyesi</small><div className="value">{formatTRY(a.opening_balance)}</div></div>
              {owner && (editing === a.id ? (
                <form className="row" onSubmit={setOpening}>
                  <label>Yeni bakiye<input name="opening" required inputMode="decimal" defaultValue={a.opening_balance} autoFocus /></label>
                  <button>Kaydet</button>
                  <button type="button" className="quiet" onClick={() => setEditing("")}>Vazgeç</button>
                </form>
              ) : (
                <button className="secondary" onClick={() => setEditing(a.id)}>Bakiyeyi düzelt</button>
              ))}
            </article>
          ))}
        </div>
      )}
      {owner && (
        <form onSubmit={add} className="card">
          <div className="card-head"><h2>Yeni hesap</h2></div>
          <div className="fields">
            <label>Hesap adı<input name="name" required maxLength={200} /></label>
            <label>IBAN (isteğe bağlı)<input name="iban" maxLength={64} placeholder="TR…" /></label>
            <label>Açılış bakiyesi<input name="opening" required inputMode="decimal" defaultValue="0" /></label>
            <button>Hesap ekle</button>
          </div>
        </form>
      )}
    </>
  );
}
