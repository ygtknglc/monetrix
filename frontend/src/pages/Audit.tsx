import { ScrollText } from "lucide-react";
import { useState } from "react";
import { useApi } from "../hooks";
import { Empty, PageHead } from "../ui";

type Status = "ok" | "rejected" | "error" | "unanswerable";
type Entry = {
  seq: number; created_at: string; user_email: string | null; question: string; sql: string | null;
  status: Status; reason: string | null; row_count: number | null;
};

const STATUS: Record<Status, string> = { ok: "Cevaplandı", rejected: "Engellendi", error: "Hata", unanswerable: "Cevaplanamadı" };
const PAGE = 50;
const date = new Intl.DateTimeFormat("tr-TR", { day: "2-digit", month: "2-digit", year: "numeric" });
const time = new Intl.DateTimeFormat("tr-TR", { timeStyle: "short" });

function Chain() {
  const chain = useApi<{ ok: boolean; entries: number; broken_at: number | null }>("/audit/verify");
  if (chain.error) return <p role="alert">{chain.error}</p>;
  if (!chain.data) return null;
  return chain.data.ok
    ? <p role="status">Zincir sağlam: {chain.data.entries} kayıt.</p>
    : <p role="alert">Zincir {chain.data.broken_at}. kayıtta bozulmuş.</p>;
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
      <PageHead title="Denetim" hint="Kim ne sordu, hangi SQL çalıştı, ne engellendi.">
        <label>Durum
          <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(0); }}>
            <option value="">Tümü</option>
            {Object.entries(STATUS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </PageHead>
      <Chain />
      {list.error && <p role="alert">{list.error}</p>}
      {list.data && total === 0 && (
        <Empty icon={<ScrollText aria-hidden />}>{status ? "Bu durumda kayıt yok." : "Henüz soru sorulmadı."}</Empty>
      )}
      <div className="stack">
        {list.data?.items.map((entry) => {
          const at = new Date(entry.created_at);
          return (
            <article className="card entry" key={entry.seq}>
              <p className="question">{entry.question}</p>
              <small>
                {date.format(at)} {time.format(at)}, {entry.user_email ?? "bilinmeyen kullanıcı"}
                {entry.row_count !== null && `, ${entry.row_count} satır`}
                <span className={`badge ${entry.status}`}>{STATUS[entry.status]}</span>
              </small>
              {entry.reason && <p className="muted">{entry.reason}</p>}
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
          <button className="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Daha yeni</button>
          <span className="muted">{page + 1} / {Math.ceil(total / PAGE)}</span>
          <button className="secondary" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Daha eski</button>
        </div>
      )}
    </>
  );
}
