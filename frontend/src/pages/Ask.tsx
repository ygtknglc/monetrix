import { Sparkles } from "lucide-react";
import { type FormEvent, useState } from "react";
import { api, ApiError } from "../api";
import { formatDate } from "../format";
import { Method, PageHead } from "../ui";

type Answer = {
  status: "ok" | "rejected" | "error" | "unanswerable";
  sql: string | null; columns: string[]; rows: unknown[][]; truncated: boolean;
  explanation: string | null; reason: string | null;
};

const EXAMPLES = ["Param nereye gidiyor?", "En çok hangi tedarikçiye ödeme yaptım?", "Son 3 ayda aylık net akışım ne?"];
const PROBLEMS: Record<number, string> = {
  429: "Çok fazla soru sordunuz. Bir dakika bekleyip yeniden deneyin.",
  502: "Yapay zekâ servisi cevap veremedi. Yeniden deneyin.",
  503: "Bu özellik için .env dosyasına ANTHROPIC_API_KEY ekleyip api servisini yeniden başlatın.",
};
const decimal = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function show(value: unknown) {
  if (value === null) return "—";
  const text = String(value);
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return formatDate(text);
  return /^-?\d+\.\d+$/.test(text) ? decimal.format(Number(text)) : text;
}

const isNumber = (value: unknown) => typeof value === "number" || /^-?\d+\.\d+$/.test(String(value));

export default function Ask() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setAnswer(null);
    setError("");
    try {
      setAnswer(await api<Answer>("/ask", { method: "POST", body: JSON.stringify({ question }) }));
    } catch (e) {
      setError((e instanceof ApiError && PROBLEMS[e.status]) || (e as Error).message);
    }
    setBusy(false);
  }

  return (
    <>
      <PageHead title="Sor" hint="Verilerinize Türkçe soru sorun." method={<Method ai>Yapay zekâ destekli</Method>} />
      <form className="card ask ai-surface" onSubmit={submit}>
        <label>Sorunuz
          <textarea rows={3} required minLength={3} maxLength={500} value={question} onChange={(e) => setQuestion(e.target.value)} />
        </label>
        <div className="row">
          {EXAMPLES.map((example) => (
            <button type="button" key={example} className="secondary chip" onClick={() => setQuestion(example)}>{example}</button>
          ))}
          <button className="send ai-button" disabled={busy}><Sparkles size={16} aria-hidden />Sor</button>
        </div>
        <p className="muted note">
          Soru ve sonuçlar; IBAN, kimlik, telefon ve karşı taraf adları maskelenerek dış bir yapay zekâ servisine gönderilir.
          Tanınmayan kişi adları maskelenemez.
        </p>
      </form>
      {busy && <p role="status" className="ai-status">Yapay zekâ cevabı hazırlıyor…</p>}
      {error && <p role="alert">{error}</p>}
      {answer && (
        <div className="stack">
          {answer.reason && <p role="alert">{answer.status === "rejected" && "Sorgu güvenlik denetiminden geçemedi. "}{answer.reason}</p>}
          {answer.explanation && (
            <div className="card ai-surface">
              <Method ai>Yapay zekâ yorumu</Method>
              <p className="explanation">{answer.explanation}</p>
            </div>
          )}
          {answer.status === "ok" && answer.rows.length === 0 && <div className="card">Sonuç yok.</div>}
          {answer.rows.length > 0 && (
            <div className="card flush scroll">
              <table>
                <thead><tr>{answer.columns.map((c, i) => <th key={i}>{c}</th>)}</tr></thead>
                <tbody>
                  {answer.rows.map((row, i) => (
                    <tr key={i}>{row.map((v, j) => <td key={j} className={isNumber(v) ? "num" : undefined}>{show(v)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {answer.truncated && <p className="muted">Yalnız ilk 200 satır gösteriliyor.</p>}
          {answer.sql && (
            <details className="card sql" open={answer.status !== "ok"}>
              <summary>{answer.status === "rejected" ? "Engellenen SQL" : "Çalışan SQL"}</summary>
              <p className="muted note">Bu SQL'i yapay zekâ yazdı; çalıştırılmadan önce güvenlik denetiminden geçmesi gerekir.</p>
              <pre>{answer.sql}</pre>
            </details>
          )}
        </div>
      )}
    </>
  );
}
