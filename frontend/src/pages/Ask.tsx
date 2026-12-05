import { Sparkles } from "lucide-react";
import { type FormEvent, useState } from "react";
import { api, ApiError } from "../api";
import { formatDate, formatNumber } from "../format";
import { t } from "../i18n";
import { categoryName, serverText } from "../server-text";
import { Method, PageHead } from "../ui";

type Answer = {
  status: "ok" | "rejected" | "error" | "unanswerable";
  sql: string | null; columns: string[]; rows: unknown[][]; truncated: boolean;
  explanation: string | null; reason: string | null;
};

const examples = () => [
  t("Param nereye gidiyor?", "Where does my money go?"),
  t("En çok hangi tedarikçiye ödeme yaptım?", "Which supplier did I pay the most?"),
  t("Son 3 ayda aylık net akışım ne?", "What was my monthly net flow in the last 3 months?"),
];
const problems = (status: number): string | undefined => ({
  429: t("Çok fazla soru sordunuz. Bir dakika bekleyip yeniden deneyin.", "Too many questions. Wait a minute and try again."),
  502: t("Yapay zekâ servisi cevap veremedi. Yeniden deneyin.", "The AI service could not answer. Try again."),
  503: t("Bu özellik için .env dosyasına ANTHROPIC_API_KEY ekleyip api servisini yeniden başlatın.", "To use this, add ANTHROPIC_API_KEY to .env and restart the api service."),
})[status];

function show(value: unknown) {
  if (value === null) return "—";
  const text = String(value);
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return formatDate(text);
  return /^-?\d+\.\d+$/.test(text) ? formatNumber(Number(text), { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : categoryName(text);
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
      setError((e instanceof ApiError && problems(e.status)) || (e as Error).message);
    }
    setBusy(false);
  }

  return (
    <>
      <PageHead title={t("Sor", "Ask")} hint={t("Verilerinize Türkçe soru sorun.", "Ask about your data in plain language.")}
        method={<Method ai>{t("Yapay zekâ destekli", "Powered by AI")}</Method>} />
      <form className="card ask ai-surface" onSubmit={submit}>
        <label>{t("Sorunuz", "Your question")}
          <textarea rows={3} required minLength={3} maxLength={500} value={question} onChange={(e) => setQuestion(e.target.value)} />
        </label>
        <div className="row">
          {examples().map((example) => (
            <button type="button" key={example} className="secondary chip" onClick={() => setQuestion(example)}>{example}</button>
          ))}
          <button className="send ai-button" disabled={busy}><Sparkles size={16} aria-hidden />{t("Sor", "Ask")}</button>
        </div>
        <p className="muted note">
          {t("Soru ve sonuçlar; IBAN, kimlik, telefon ve karşı taraf adları maskelenerek dış bir yapay zekâ servisine gönderilir. Tanınmayan kişi adları maskelenemez.",
            "Your question and the results are sent to an external AI service with IBANs, ID and phone numbers and counterparty names masked. Names it does not know cannot be masked.")}
        </p>
      </form>
      {busy && <p role="status" className="ai-status">{t("Yapay zekâ cevabı hazırlıyor…", "AI is preparing the answer…")}</p>}
      {error && <p role="alert">{error}</p>}
      {answer && (
        <div className="stack">
          {answer.reason && <p role="alert">{answer.status === "rejected" && t("Sorgu güvenlik denetiminden geçemedi. ", "The query did not pass the security check. ")}{serverText(answer.reason)}</p>}
          {answer.explanation && (
            <div className="card ai-surface">
              <Method ai>{t("Yapay zekâ yorumu", "AI commentary")}</Method>
              <p className="explanation">{answer.explanation}</p>
            </div>
          )}
          {answer.status === "ok" && answer.rows.length === 0 && <div className="card">{t("Sonuç yok.", "No results.")}</div>}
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
          {answer.truncated && <p className="muted">{t("Yalnız ilk 200 satır gösteriliyor.", "Only the first 200 rows are shown.")}</p>}
          {answer.sql && (
            <details className="card sql" open={answer.status !== "ok"}>
              <summary>{answer.status === "rejected" ? t("Engellenen SQL", "Blocked SQL") : t("Çalışan SQL", "SQL that ran")}</summary>
              <p className="muted note">{t("Bu SQL'i yapay zekâ yazdı; çalıştırılmadan önce güvenlik denetiminden geçmesi gerekir.", "AI wrote this SQL; it must pass the security check before it can run.")}</p>
              <pre>{answer.sql}</pre>
            </details>
          )}
        </div>
      )}
    </>
  );
}
