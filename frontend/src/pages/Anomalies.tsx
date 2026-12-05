import { ShieldCheck, Sparkles } from "lucide-react";
import { useState } from "react";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { formatDate, formatNumber, formatTRY } from "../format";
import { t } from "../i18n";
import { categoryName } from "../server-text";
import { useApi } from "../hooks";
import { Empty, Method, PageHead } from "../ui";

type Anomaly = {
  id: string; kind: "outlier" | "duplicate"; baseline: string; score: string; dismissed: boolean;
  explanation: string | null; related_booked_on: string | null;
  transaction: { booked_on: string; amount: string; description: string; counterparty: string | null; category: string | null };
};

const problems = (status: number): string | undefined => ({
  429: t("Çok fazla istek gönderdiniz. Bir dakika bekleyip yeniden deneyin.", "Too many requests. Wait a minute and try again."),
  502: t("Yapay zekâ servisi cevap veremedi. Yeniden deneyin.", "The AI service could not answer. Try again."),
  503: t("Açıklama için .env dosyasına ANTHROPIC_API_KEY ekleyip api servisini yeniden başlatın.", "For explanations, add ANTHROPIC_API_KEY to .env and restart the api service."),
})[status];

function reason(a: Anomaly) {
  if (a.kind === "outlier") {
    const times = formatNumber(Number(a.score), { maximumFractionDigits: 1 });
    return t(`Olağan tutarın ${times} katı (olağan: ${formatTRY(a.baseline)}).`, `${times} times the usual amount (usual: ${formatTRY(a.baseline)}).`);
  }
  const day = formatDate(a.related_booked_on!);
  return t(`Olası çift ödeme: aynı tutar ${day} tarihinde de ödendi.`, `Possible double payment: the same amount was also paid on ${day}.`);
}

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
      setError((e instanceof ApiError && problems(e.status)) || (e as Error).message);
    }
    setBusy("");
  }

  const rescan = () => run("scan", async () => {
    const result = await api<{ open: number }>("/anomalies/scan", { method: "POST" });
    return t(`${result.open} açık bulgu var.`, `Open findings: ${result.open}.`);
  });
  const dismiss = (a: Anomaly) => run(a.id, async () => {
    await api(`/anomalies/${a.id}`, { method: "PATCH", body: JSON.stringify({ dismissed: !a.dismissed }) });
    return t("Güncellendi.", "Updated.");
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
      <PageHead title={t("Anomaliler", "Anomalies")} hint={t("Olağandışı yüksek giderler ve olası çift ödemeler.", "Unusually large expenses and possible double payments.")}
        method={<Method>{t("Tespit istatistikle yapılır", "Detected with statistics")}</Method>}>
        {owner && <button onClick={rescan} disabled={busy !== ""}>{t("Yeniden tara", "Scan again")}</button>}
      </PageHead>
      {message && <p role="status">{message}</p>}
      {(error || list.error) && <p role="alert">{error || list.error}</p>}
      {list.data?.length === 0 && <Empty icon={<ShieldCheck aria-hidden />}>{t("Olağandışı bir ödeme bulunmadı.", "No unusual payments found.")}</Empty>}
      {owner && list.data && list.data.length > 0 && (
        <p className="muted note">
          {t('"Açıkla", tutarları ve maskelenmiş işlem açıklamasını dış bir yapay zekâ servisine gönderir. Tanınmayan kişi adları maskelenemez.',
            '"Explain" sends the amounts and the masked description to an external AI service. Names it does not know cannot be masked.')}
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
                  <small>{[formatDate(a.transaction.booked_on), a.transaction.counterparty, a.transaction.category && categoryName(a.transaction.category)].filter(Boolean).join(", ")}</small>
                </div>
                <span className="money-out">{formatTRY(a.transaction.amount)}</span>
              </div>
              <p>{reason(a)}{a.dismissed && <span className="badge">{t("sorun yok denildi", "marked as fine")}</span>}</p>
              {explanation && (
                <div className="ai-note">
                  <Method ai>{t("Yapay zekâ açıklaması", "AI explanation")}</Method>
                  <p className="explanation">{explanation}</p>
                </div>
              )}
              {owner && (
                <div className="row">
                  {!explanation && (
                    <button className="ai-button outline" title={t("Yapay zekâ ile açıkla", "Explain with AI")} disabled={busy !== ""} onClick={() => explain(a)}><Sparkles size={16} aria-hidden />{t("Açıkla", "Explain")}</button>
                  )}
                  <button className="quiet" disabled={busy !== ""} onClick={() => dismiss(a)}>{a.dismissed ? t("Geri aç", "Reopen") : t("Sorun yok", "It is fine")}</button>
                </div>
              )}
            </article>
          );
        })}
      </div>
    </>
  );
}
