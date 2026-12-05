import { locale, t } from "../i18n";
import { serverText } from "../server-text";
import { ScrollText } from "lucide-react";
import { useState } from "react";
import { useApi } from "../hooks";
import { Empty, PageHead } from "../ui";

type Status = "ok" | "rejected" | "error" | "unanswerable";
type Entry = {
  seq: number; created_at: string; user_email: string | null; question: string; sql: string | null;
  status: Status; reason: string | null; row_count: number | null;
};

const statuses = (): Record<Status, string> => ({
  ok: t("Cevaplandı", "Answered"), rejected: t("Engellendi", "Blocked"),
  error: t("Hata", "Error"), unanswerable: t("Cevaplanamadı", "Not answerable"),
});
const PAGE = 50;
const when = (at: Date) =>
  `${new Intl.DateTimeFormat(locale(), { day: "2-digit", month: "2-digit", year: "numeric" }).format(at)} ${new Intl.DateTimeFormat(locale(), { timeStyle: "short" }).format(at)}`;

function Chain() {
  const chain = useApi<{ ok: boolean; entries: number; broken_at: number | null }>("/audit/verify");
  if (chain.error) return <p role="alert">{chain.error}</p>;
  if (!chain.data) return null;
  return chain.data.ok
    ? <p role="status">{t(`Zincir sağlam: ${chain.data.entries} kayıt.`, `Chain intact. Records: ${chain.data.entries}.`)}</p>
    : <p role="alert">{t(`Zincir ${chain.data.broken_at}. kayıtta bozulmuş.`, `The chain is broken at record ${chain.data.broken_at}.`)}</p>;
}

export default function Audit() {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(0);
  const query = new URLSearchParams({ limit: String(PAGE), offset: String(page * PAGE) });
  if (status) query.set("status", status);
  const list = useApi<{ total: number; items: Entry[] }>(`/audit?${query}`);
  const total = list.data?.total ?? 0;

  return (
    <>
      <PageHead title={t("Denetim", "Audit")} hint={t("Kim ne sordu, hangi SQL çalıştı, ne engellendi.", "Who asked what, which SQL ran, what was blocked.")}>
        <label>{t("Durum", "Status")}
          <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(0); }}>
            <option value="">{t("Tümü", "All")}</option>
            {Object.entries(statuses()).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </PageHead>
      <Chain />
      {list.error && <p role="alert">{list.error}</p>}
      {list.data && total === 0 && (
        <Empty icon={<ScrollText aria-hidden />}>{status ? t("Bu durumda kayıt yok.", "No records with this status.") : t("Henüz soru sorulmadı.", "No questions yet.")}</Empty>
      )}
      <div className="stack">
        {list.data?.items.map((entry) => {
          const at = new Date(entry.created_at);
          return (
            <article className="card entry" key={entry.seq}>
              <p className="question">{entry.question}</p>
              <small>
                {when(at)}, {entry.user_email ?? t("bilinmeyen kullanıcı", "unknown user")}
                {entry.row_count !== null && `, ${entry.row_count} ${t("satır", "rows")}`}
                <span className={`badge ${entry.status}`}>{statuses()[entry.status]}</span>
              </small>
              {entry.reason && <p className="muted">{serverText(entry.reason)}</p>}
              {entry.sql && (
                <details className="sql">
                  <summary>SQL</summary>
                  <pre>{entry.sql}</pre>
                </details>
              )}
            </article>
          );
        })}
      </div>
      {total > PAGE && (
        <div className="pager">
          <button className="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("Daha yeni", "Newer")}</button>
          <span className="muted">{page + 1} / {Math.ceil(total / PAGE)}</span>
          <button className="secondary" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>{t("Daha eski", "Older")}</button>
        </div>
      )}
    </>
  );
}
