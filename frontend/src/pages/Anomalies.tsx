import { ShieldCheck, Sparkles } from "lucide-react";
import { useState } from "react";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { formatDate, formatTRY } from "../format";
import { useApi } from "../hooks";
import { Empty, Method, PageHead } from "../ui";

type Anomaly = {
  id: string; kind: "outlier" | "duplicate"; baseline: string; score: string; dismissed: boolean;
  explanation: string | null; related_booked_on: string | null;
  transaction: { booked_on: string; amount: string; description: string; counterparty: string | null; category: string | null };
};

const PROBLEMS: Record<number, string> = {
  429: "Çok fazla istek gönderdiniz. Bir dakika bekleyip yeniden deneyin.",
  502: "Yapay zekâ servisi cevap veremedi. Yeniden deneyin.",
  503: "Açıklama için .env dosyasına ANTHROPIC_API_KEY ekleyip api servisini yeniden başlatın.",
};
const times = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 1 });

const reason = (a: Anomaly) =>
  a.kind === "outlier"
    ? `Olağan tutarın ${times.format(Number(a.score))} katı (olağan: ${formatTRY(a.baseline)}).`
    : `Olası çift ödeme: aynı tutar ${formatDate(a.related_booked_on!)} tarihinde de ödendi.`;

export default function Anomalies() {
  const owner = useAuth().session?.org.role === "owner";
  const list = useApi<Anomaly[]>("/anomalies");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  async function run(key: string, action: () => Promise<string>) {
    setBusy(key);
    setMessage("");
    setError("");
    try {
      setMessage(await action());
      list.reload();
    } catch (e) {
      setError((e instanceof ApiError && PROBLEMS[e.status]) || (e as Error).message);
    }
    setBusy("");
  }

  const rescan = () => run("scan", async () => {
    const result = await api<{ open: number }>("/anomalies/scan", { method: "POST" });
    return `${result.open} açık bulgu var.`;
  });
  const dismiss = (a: Anomaly) => run(a.id, async () => {
    await api(`/anomalies/${a.id}`, { method: "PATCH", body: JSON.stringify({ dismissed: !a.dismissed }) });
    return "Güncellendi.";
  });
  // The reply is kept locally too, so it shows before the list has been fetched again.
  const [explained, setExplained] = useState<Record<string, string>>({});
  const explain = (a: Anomaly) => run(a.id, async () => {
    const result = await api<{ explanation: string }>(`/anomalies/${a.id}/explain`, { method: "POST" });
    setExplained((all) => ({ ...all, [a.id]: result.explanation }));
    return "";
  });

  return (
    <>
      <PageHead title="Anomaliler" hint="Olağandışı yüksek giderler ve olası çift ödemeler."
        method={<Method>Tespit istatistikle yapılır</Method>}>
        {owner && <button onClick={rescan} disabled={busy !== ""}>Yeniden tara</button>}
      </PageHead>
      {message && <p role="status">{message}</p>}
      {(error || list.error) && <p role="alert">{error || list.error}</p>}
      {list.data?.length === 0 && <Empty icon={<ShieldCheck aria-hidden />}>Olağandışı bir ödeme bulunmadı.</Empty>}
      {owner && list.data && list.data.length > 0 && (
        <p className="muted note">
          "Açıkla", tutarları ve maskelenmiş işlem açıklamasını dış bir yapay zekâ servisine gönderir. Tanınmayan kişi adları maskelenemez.
        </p>
      )}
      <div className="stack">
        {list.data?.map((a) => {
          const explanation = explained[a.id] ?? a.explanation;
          return (
            <article className={`card finding${a.dismissed ? " dismissed" : ""}`} key={a.id}>
              <div className="finding-head">
                <div>
                  <strong>{a.transaction.description}</strong>
                  <small>{[formatDate(a.transaction.booked_on), a.transaction.counterparty, a.transaction.category].filter(Boolean).join(", ")}</small>
                </div>
                <span className="money-out">{formatTRY(a.transaction.amount)}</span>
              </div>
              <p>{reason(a)}{a.dismissed && <span className="badge">sorun yok denildi</span>}</p>
              {explanation && (
                <div className="ai-note">
                  <Method ai>Yapay zekâ açıklaması</Method>
                  <p className="explanation">{explanation}</p>
                </div>
              )}
              {owner && (
                <div className="row">
                  {!explanation && (
                    <button className="ai-button outline" title="Yapay zekâ ile açıkla" disabled={busy !== ""} onClick={() => explain(a)}><Sparkles size={16} aria-hidden />Açıkla</button>
                  )}
                  <button className="quiet" disabled={busy !== ""} onClick={() => dismiss(a)}>{a.dismissed ? "Geri aç" : "Sorun yok"}</button>
                </div>
              )}
            </article>
          );
        })}
      </div>
    </>
  );
}
