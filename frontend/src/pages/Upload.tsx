import { FileSpreadsheet } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { type Account, useApi } from "../hooks";
import { PageHead } from "../ui";

type Preview = { columns: string[]; rows: string[][] };
type Result = { imported: number; skipped: number; failed: number; errors: { line: number; reason: string }[] };

const guess = (columns: string[], pattern: RegExp) => columns.find((c) => pattern.test(c.toLocaleLowerCase("tr"))) ?? "";

function initialMapping(columns: string[]) {
  const debit = guess(columns, /borç|borc/);
  const credit = guess(columns, /alacak/);
  return {
    date: guess(columns, /tarih|date/),
    date_format: "dmy",
    description: guess(columns, /açıklama|aciklama|description/),
    decimal: ",",
    style: debit && credit ? "pair" : "single",
    amount: guess(columns, /tutar|miktar|amount/),
    debit,
    credit,
    counterparty: guess(columns, /karşı|alıcı|gönderen|unvan/),
  };
}

export default function Upload() {
  const owner = useAuth().session?.org.role === "owner";
  const accounts = useApi<Account[]>(owner ? "/accounts" : null);
  const [accountId, setAccountId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [headerRow, setHeaderRow] = useState(1);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [mapping, setMapping] = useState(initialMapping([]));
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (!owner) return <p>Döküm yüklemeyi yalnız işletme sahibi yapabilir.</p>;
  const account = accountId || accounts.data?.[0]?.id;

  async function send<T>(path: string, fields: Record<string, string>): Promise<T | null> {
    const body = new FormData();
    body.set("file", file!);
    Object.entries(fields).forEach(([key, value]) => body.set(key, value));
    setBusy(true);
    setError("");
    try {
      return await api<T>(path, { method: "POST", body });
    } catch (e) {
      setError((e as Error).message);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function readColumns(event: FormEvent) {
    event.preventDefault();
    if (!file) return setError("Önce bir dosya seçin.");
    setResult(null);
    const reply = await send<Preview>("/uploads/preview", { header_row: String(headerRow) });
    setPreview(reply);
    if (reply) setMapping(initialMapping(reply.columns));
  }

  async function importFile(event: FormEvent) {
    event.preventDefault();
    const single = mapping.style === "single";
    const payload = {
      header_row: headerRow,
      date: mapping.date,
      date_format: mapping.date_format,
      description: mapping.description,
      decimal: mapping.decimal,
      amount: single ? mapping.amount : null,
      debit: single ? null : mapping.debit,
      credit: single ? null : mapping.credit,
      counterparty: mapping.counterparty || null,
    };
    const reply = await send<Result>(`/accounts/${account}/uploads`, { mapping: JSON.stringify(payload) });
    if (reply) {
      setResult(reply);
      setPreview(null);
    }
  }

  const choose = (label: string, key: keyof typeof mapping, required = true) => (
    <label>
      {label}
      <select required={required} value={mapping[key]} onChange={(e) => setMapping({ ...mapping, [key]: e.target.value })}>
        <option value="">{required ? "Seçin" : "Yok"}</option>
        {preview!.columns.map((c, i) => <option key={i} value={c}>{c}</option>)}
      </select>
    </label>
  );
  const option = (label: string, key: keyof typeof mapping, options: [string, string][]) => (
    <label>
      {label}
      <select value={mapping[key]} onChange={(e) => setMapping({ ...mapping, [key]: e.target.value })}>
        {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
      </select>
    </label>
  );

  return (
    <>
      <PageHead title="Döküm yükle" hint="Dosya saklanmaz; yalnız işlemler kaydedilir." />
      {accounts.data?.length === 0 && <p role="status">Önce <Link to="/hesaplar">bir hesap ekleyin</Link>.</p>}
      {error && <p role="alert">{error}</p>}
      <form onSubmit={readColumns} className="card stack">
        <label className="dropzone">
          <span className="icon-tile" aria-hidden><FileSpreadsheet /></span>
          <strong aria-hidden>{file ? file.name : "Dosyayı sürükleyin ya da seçmek için tıklayın"}</strong>
          <small aria-hidden>CSV veya XLSX, en fazla 5 MB</small>
          <input aria-label="Döküm dosyası" type="file" accept=".csv,.txt,.xlsx" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setPreview(null); }} />
        </label>
        <div className="row">
          <label>
            Hesap
            <select value={account ?? ""} onChange={(e) => setAccountId(e.target.value)}>
              {accounts.data?.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </label>
          <label>
            Başlık satırı
            <input type="number" min={1} max={50} value={headerRow} onChange={(e) => { setHeaderRow(Number(e.target.value)); setPreview(null); }} />
          </label>
          <button disabled={busy || !account}>Sütunları oku</button>
        </div>
      </form>
      {preview && (
        <>
          <form onSubmit={importFile} className="card">
            <div className="card-head"><h2>Sütunları eşleştirin</h2></div>
            <div className="fields">
              {choose("Tarih sütunu", "date")}
              {option("Tarih biçimi", "date_format", [["dmy", "Gün.Ay.Yıl"], ["ymd", "Yıl-Ay-Gün"]])}
              {choose("Açıklama sütunu", "description")}
              {option("Tutar düzeni", "style", [["single", "Tek tutar sütunu"], ["pair", "Borç ve alacak sütunları"]])}
              {mapping.style === "single" ? choose("Tutar sütunu", "amount") : <>{choose("Borç sütunu", "debit")}{choose("Alacak sütunu", "credit")}</>}
              {option("Ondalık ayracı", "decimal", [[",", "Virgül (1.234,56)"], [".", "Nokta (1,234.56)"]])}
              {choose("Karşı taraf sütunu", "counterparty", false)}
              <button disabled={busy || !account}>İçe aktar</button>
            </div>
          </form>
          <section className="card flush scroll">
            <table>
              <thead><tr>{preview.columns.map((c, i) => <th key={i}>{c}</th>)}</tr></thead>
              <tbody>{preview.rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>)}</tbody>
            </table>
          </section>
        </>
      )}
      {result && (
        <section className="card">
          <div className="card-head"><h2>İçe aktarıldı</h2><Link className="button" to="/">Panoya git</Link></div>
          <div className="results">
            <div><b>{result.imported}</b><small>yeni işlem</small></div>
            <div><b>{result.skipped}</b><small>daha önce yüklenmiş</small></div>
            <div><b>{result.failed}</b><small>okunamayan satır</small></div>
          </div>
          {result.errors.length > 0 && <ul>{result.errors.map((e) => <li key={e.line}>Satır {e.line}: {e.reason}</li>)}</ul>}
        </section>
      )}
    </>
  );
}
