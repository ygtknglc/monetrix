import { type FormEvent, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { formatTRY } from "../format";
import { type Account, useApi } from "../hooks";

export default function Accounts() {
  const owner = useAuth().session?.org.role === "owner";
  const accounts = useApi<Account[]>("/accounts");
  const [error, setError] = useState("");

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

  async function setOpening(account: Account) {
    const value = window.prompt("En eski işlemden önceki bakiye", account.opening_balance);
    if (value === null) return;
    try {
      await api(`/accounts/${account.id}`, {
        method: "PATCH",
        body: JSON.stringify({ opening_balance: value.replace(",", ".") }),
      });
      setError("");
      accounts.reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <>
      <h1>Hesaplar</h1>
      {(error || accounts.error) && <p role="alert">{error || accounts.error}</p>}
      {accounts.data?.length === 0 && <p>Henüz hesap yok. Döküm yüklemek için önce bir hesap ekleyin.</p>}
      {!!accounts.data?.length && (
        <table>
          <thead>
            <tr><th>Hesap</th><th>IBAN</th><th className="num">Açılış bakiyesi</th>{owner && <th />}</tr>
          </thead>
          <tbody>
            {accounts.data.map((a) => (
              <tr key={a.id}>
                <td>{a.name}</td>
                <td>{a.iban_masked ?? "Girilmedi"}</td>
                <td className="num">{formatTRY(a.opening_balance)}</td>
                {owner && <td><button className="quiet" onClick={() => setOpening(a)}>Bakiyeyi düzelt</button></td>}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {owner && (
        <form onSubmit={add} className="row">
          <label>Hesap adı<input name="name" required maxLength={200} /></label>
          <label>IBAN (isteğe bağlı)<input name="iban" maxLength={64} placeholder="TR…" /></label>
          <label>Açılış bakiyesi<input name="opening" required inputMode="decimal" defaultValue="0" /></label>
          <button>Hesap ekle</button>
        </form>
      )}
    </>
  );
}
