import { t } from "../i18n";
import { serverText } from "../server-text";
import { FileSpreadsheet } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { type Account, useApi } from "../hooks";
import { PageHead } from "../ui";

type Preview = { columns: string[]; rows: string[][] };
type Result = { imported: number; skipped: number; failed: number; errors: { line: number; reason: string }[] };

// Both lowercasings, so that "DEBIT" and "AÇIKLAMA" are each recognised.
const guess = (columns: string[], pattern: RegExp) =>
  columns.find((c) => pattern.test(c.toLowerCase()) || pattern.test(c.toLocaleLowerCase("tr"))) ?? "";

function initialMapping(columns: string[]) {
  const debit = guess(columns, /borç|borc|debit/);
  const credit = guess(columns, /alacak|credit/);
  return {
    date: guess(columns, /tarih|date/),
    date_format: "dmy",
    description: guess(columns, /açıklama|aciklama|description/),
    decimal: t(",", "."),
    style: debit && credit ? "pair" : "single",
    amount: guess(columns, /tutar|miktar|amount/),
    debit,
    credit,
    counterparty: guess(columns, /karşı|alıcı|gönderen|unvan|counterparty|payee/),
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

  if (!owner) return <p>{t("Döküm yüklemeyi yalnız işletme sahibi yapabilir.", "Only the owner can upload statements.")}</p>;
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
    if (!file) return setError(t("Önce bir dosya seçin.", "Choose a file first."));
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
        <option value="">{required ? t("Seçin", "Choose") : t("Yok", "None")}</option>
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
      <PageHead title={t("Döküm yükle", "Upload a statement")} hint={t("Dosya saklanmaz; yalnız işlemler kaydedilir.", "The file is not stored; only the transactions are saved.")} />
      {accounts.data?.length === 0 && <p role="status">{t("Önce", "First")} <Link to="/hesaplar">{t("bir hesap ekleyin", "add an account")}</Link>.</p>}
      {error && <p role="alert">{error}</p>}
      <form onSubmit={readColumns} className="card stack">
        <label className="dropzone">
          <span className="icon-tile" aria-hidden><FileSpreadsheet /></span>
          <strong aria-hidden>{file ? file.name : t("Dosyayı sürükleyin ya da seçmek için tıklayın", "Drop a file here, or click to choose")}</strong>
          <small aria-hidden>{t("CSV veya XLSX, en fazla 5 MB", "CSV or XLSX, up to 5 MB")}</small>
          <input aria-label={t("Döküm dosyası", "Statement file")} type="file" accept=".csv,.txt,.xlsx" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setPreview(null); }} />
        </label>
        <div className="row">
          <label>
            {t("Hesap", "Account")}
            <select value={account ?? ""} onChange={(e) => setAccountId(e.target.value)}>
              {accounts.data?.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </label>
          <label>
            {t("Başlık satırı", "Header row")}
            <input type="number" min={1} max={50} value={headerRow} onChange={(e) => { setHeaderRow(Number(e.target.value)); setPreview(null); }} />
          </label>
          <button disabled={busy || !account}>{t("Sütunları oku", "Read columns")}</button>
        </div>
      </form>
      {preview && (
        <>
          <form onSubmit={importFile} className="card">
            <div className="card-head"><h2>{t("Sütunları eşleştirin", "Match the columns")}</h2></div>
            <div className="fields">
              {choose(t("Tarih sütunu", "Date column"), "date")}
              {option(t("Tarih biçimi", "Date format"), "date_format", [["dmy", t("Gün.Ay.Yıl", "Day.Month.Year")], ["ymd", t("Yıl-Ay-Gün", "Year-Month-Day")]])}
              {choose(t("Açıklama sütunu", "Description column"), "description")}
              {option(t("Tutar düzeni", "Amount layout"), "style", [["single", t("Tek tutar sütunu", "One amount column")], ["pair", t("Borç ve alacak sütunları", "Debit and credit columns")]])}
              {mapping.style === "single" ? choose(t("Tutar sütunu", "Amount column"), "amount") : <>{choose(t("Borç sütunu", "Debit column"), "debit")}{choose(t("Alacak sütunu", "Credit column"), "credit")}</>}
              {option(t("Ondalık ayracı", "Decimal separator"), "decimal", [[",", t("Virgül (1.234,56)", "Comma (1.234,56)")], [".", t("Nokta (1,234.56)", "Point (1,234.56)")]])}
              {choose(t("Karşı taraf sütunu", "Counterparty column"), "counterparty", false)}
              <button disabled={busy || !account}>{t("İçe aktar", "Import")}</button>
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
          <div className="card-head"><h2>{t("İçe aktarıldı", "Imported")}</h2><Link className="button" to="/">{t("Panoya git", "Go to the dashboard")}</Link></div>
          <div className="results">
            <div><b>{result.imported}</b><small>{t("yeni işlem", "new transactions")}</small></div>
            <div><b>{result.skipped}</b><small>{t("daha önce yüklenmiş", "already uploaded")}</small></div>
            <div><b>{result.failed}</b><small>{t("okunamayan satır", "unreadable rows")}</small></div>
          </div>
          {result.errors.length > 0 && <ul>{result.errors.map((e) => <li key={e.line}>{t("Satır", "Row")} {e.line}: {serverText(e.reason)}</li>)}</ul>}
        </section>
      )}
    </>
  );
}
