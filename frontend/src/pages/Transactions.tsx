import { SearchX, Sparkles } from "lucide-react";
import { Fragment, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { formatDate, formatTRY } from "../format";
import { type Category, useApi } from "../hooks";
import { Empty, PageHead } from "../ui";

type Transaction = {
  id: string; booked_on: string; amount: string; description: string; counterparty: string | null;
  category_id: string | null; category_source: "rule" | "llm" | "user" | null;
};
const SOURCE = { rule: "kural", llm: "yapay zekâ", user: "elle" };
const PAGE = 50;

export default function Transactions() {
  const owner = useAuth().session?.org.role === "owner";
  const [month, setMonth] = useState("");
  const [uncategorized, setUncategorized] = useState(false);
  const [page, setPage] = useState(0);
  const query = new URLSearchParams({ limit: String(PAGE), offset: String(page * PAGE) });
  if (month) query.set("month", month);
  if (uncategorized) query.set("uncategorized", "true");
  const list = useApi<{ items: Transaction[]; total: number }>(`/transactions?${query}`);
  const categories = useApi<Category[]>("/categories");
  const [pending, setPending] = useState<{ id: string; category: string; pattern: string } | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function save(rule: boolean) {
    const body = { category_id: pending!.category, ...(rule && { rule_pattern: pending!.pattern }) };
    try {
      await api(`/transactions/${pending!.id}`, { method: "PATCH", body: JSON.stringify(body) });
      setPending(null);
      setMessage("Kategori kaydedildi.");
      list.reload();
    } catch (e) {
      setMessage((e as Error).message);
    }
  }

  async function categorize() {
    setBusy(true);
    setMessage("Kategoriler isteniyor…");
    try {
      const r = await api<{ updated: number; remaining: number }>("/categorize", { method: "POST" });
      setMessage(`${r.updated} işlem kategorilendi, ${r.remaining} işlem kategorisiz.`);
    } catch (e) {
      const missingKey = e instanceof ApiError && e.status === 503;
      setMessage(missingKey ? "Bu özellik için .env dosyasına ANTHROPIC_API_KEY ekleyip api servisini yeniden başlatın." : (e as Error).message);
    }
    setBusy(false);
    list.reload(); // earlier batches may have been saved even when a later one failed
  }

  const name = (id: string | null) => categories.data?.find((c) => c.id === id)?.name ?? "Kategorisiz";
  const total = list.data?.total ?? 0;
  // Categorizing under "only uncategorized" can empty the page that is being shown.
  useEffect(() => {
    if (!list.loading && list.data && page > 0 && page * PAGE >= total) setPage(Math.max(0, Math.ceil(total / PAGE) - 1));
  }, [list.loading, list.data, page, total]);

  return (
    <>
      <PageHead title="İşlemler" hint={list.data && `${total.toLocaleString("tr-TR")} işlem`}>
        <label>Ay<input type="month" value={month} onChange={(e) => { setMonth(e.target.value); setPage(0); }} /></label>
        <label className="check">
          <input type="checkbox" checked={uncategorized} onChange={(e) => { setUncategorized(e.target.checked); setPage(0); }} />
          Yalnız kategorisizler
        </label>
      </PageHead>
      {owner && (
        <div className="card ai-card ai-surface">
          <span className="icon-tile"><Sparkles aria-hidden /></span>
          <p>
            Kategorisiz işlemlerin açıklamaları, IBAN, kimlik, telefon ve karşı taraf adları maskelenerek dış bir yapay zekâ
            servisine gönderilir. Tanınmayan kişi adları maskelenemez.
          </p>
          <button className="ai-button" onClick={categorize} disabled={busy}>Yapay zekâ ile kategorile</button>
        </div>
      )}
      {message && <p role="status">{message}</p>}
      {list.error && <p role="alert">{list.error}</p>}
      {list.data && total === 0 && <Empty icon={<SearchX aria-hidden />}>Bu filtreye uyan işlem yok.</Empty>}
      {total > 0 && (
        <div className={`card flush scroll${list.loading ? " stale" : ""}`} aria-busy={list.loading}>
          <table>
            <thead><tr><th>Tarih</th><th>Açıklama</th><th>Kategori</th><th className="num">Tutar</th></tr></thead>
            <tbody>
              {list.data!.items.map((t) => (
                <Fragment key={t.id}>
                  <tr className={pending?.id === t.id ? "editing" : undefined}>
                    <td className="muted">{formatDate(t.booked_on)}</td>
                    <td><strong>{t.description}</strong>{t.counterparty && <div><small>{t.counterparty}</small></div>}</td>
                    <td>
                      {owner ? (
                        <select
                          aria-label={`Kategori: ${t.description}`}
                          className={t.category_id ? undefined : "unset"}
                          value={pending?.id === t.id ? pending.category : t.category_id ?? ""}
                          onChange={(e) => setPending({ id: t.id, category: e.target.value, pattern: (t.counterparty ?? t.description).slice(0, 100) })}
                        >
                          <option value="" disabled>Kategorisiz</option>
                          {categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                        </select>
                      ) : name(t.category_id)}
                      {t.category_source && <span className={t.category_source === "llm" ? "badge ai" : "badge"}>
                          {t.category_source === "llm" && <Sparkles size={11} aria-hidden />}
                          {SOURCE[t.category_source]}
                        </span>}
                    </td>
                    <td className={`num ${Number(t.amount) > 0 ? "money-in" : "money-out"}`}>
                      {Number(t.amount) > 0 && "+"}{formatTRY(t.amount)}
                    </td>
                  </tr>
                  {pending?.id === t.id && (
                    <tr className="editing">
                      <td colSpan={4}>
                        <div className="row">
                          <label>İçinde bu metin geçen kategorisiz işlemler
                            <input size={36} maxLength={100} value={pending.pattern} onChange={(e) => setPending({ ...pending, pattern: e.target.value })} />
                          </label>
                          <button onClick={() => save(true)}>Benzerlerine de uygula</button>
                          <button className="secondary" onClick={() => save(false)}>Yalnız bu işlem</button>
                          <button className="quiet" onClick={() => setPending(null)}>Vazgeç</button>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {total > PAGE && (
        <div className="pager">
          <button className="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Önceki</button>
          <span className="muted">{page + 1} / {Math.ceil(total / PAGE)}</span>
          <button className="secondary" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Sonraki</button>
        </div>
      )}
    </>
  );
}
