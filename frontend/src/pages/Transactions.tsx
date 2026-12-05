import { SearchX, Sparkles } from "lucide-react";
import { Fragment, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { formatDate, formatNumber, formatTRY } from "../format";
import { t } from "../i18n";
import { categoryName } from "../server-text";
import { type Category, useApi } from "../hooks";
import { Empty, PageHead } from "../ui";

type Transaction = {
  id: string; booked_on: string; amount: string; description: string; counterparty: string | null;
  category_id: string | null; category_source: "rule" | "llm" | "user" | null;
};
const source = (kind: "rule" | "llm" | "user") =>
  ({ rule: t("kural", "rule"), llm: t("yapay zekâ", "AI"), user: t("elle", "manual") })[kind];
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
      setMessage(t("Kategori kaydedildi.", "Category saved."));
      list.reload();
    } catch (e) {
      setMessage((e as Error).message);
    }
  }

  async function categorize() {
    setBusy(true);
    setMessage(t("Kategoriler isteniyor…", "Asking for categories…"));
    try {
      const r = await api<{ updated: number; remaining: number }>("/categorize", { method: "POST" });
      setMessage(t(`${r.updated} işlem kategorilendi, ${r.remaining} işlem kategorisiz.`, `${r.updated} categorized, ${r.remaining} still uncategorized.`));
    } catch (e) {
      const missingKey = e instanceof ApiError && e.status === 503;
      setMessage(missingKey ? t("Bu özellik için .env dosyasına ANTHROPIC_API_KEY ekleyip api servisini yeniden başlatın.", "To use this, add ANTHROPIC_API_KEY to .env and restart the api service.") : (e as Error).message);
    }
    setBusy(false);
    list.reload(); // earlier batches may have been saved even when a later one failed
  }

  const name = (id: string | null) => categoryName(categories.data?.find((c) => c.id === id)?.name ?? "Kategorisiz");
  const total = list.data?.total ?? 0;
  // Categorizing under "only uncategorized" can empty the page that is being shown.
  useEffect(() => {
    if (!list.loading && list.data && page > 0 && page * PAGE >= total) setPage(Math.max(0, Math.ceil(total / PAGE) - 1));
  }, [list.loading, list.data, page, total]);

  return (
    <>
      <PageHead title={t("İşlemler", "Transactions")} hint={list.data && `${formatNumber(total)} ${t("işlem", "transactions")}`}>
        <label>{t("Ay", "Month")}<input type="month" value={month} onChange={(e) => { setMonth(e.target.value); setPage(0); }} /></label>
        <label className="check">
          <input type="checkbox" checked={uncategorized} onChange={(e) => { setUncategorized(e.target.checked); setPage(0); }} />
          {t("Yalnız kategorisizler", "Uncategorized only")}
        </label>
      </PageHead>
      {owner && (
        <div className="card ai-card ai-surface">
          <span className="icon-tile"><Sparkles aria-hidden /></span>
          <p>
            {t("Kategorisiz işlemlerin açıklamaları, IBAN, kimlik, telefon ve karşı taraf adları maskelenerek dış bir yapay zekâ servisine gönderilir. Tanınmayan kişi adları maskelenemez.",
              "Descriptions of uncategorized transactions are sent to an external AI service with IBANs, ID and phone numbers and counterparty names masked. Names it does not know cannot be masked.")}
          </p>
          <button className="ai-button" onClick={categorize} disabled={busy}>{t("Yapay zekâ ile kategorile", "Categorize with AI")}</button>
        </div>
      )}
      {message && <p role="status">{message}</p>}
      {list.error && <p role="alert">{list.error}</p>}
      {list.data && total === 0 && <Empty icon={<SearchX aria-hidden />}>{t("Bu filtreye uyan işlem yok.", "No transactions match this filter.")}</Empty>}
      {total > 0 && (
        <div className={`card flush scroll${list.loading ? " stale" : ""}`} aria-busy={list.loading}>
          <table>
            <thead><tr><th>{t("Tarih", "Date")}</th><th>{t("Açıklama", "Description")}</th><th>{t("Kategori", "Category")}</th><th className="num">{t("Tutar", "Amount")}</th></tr></thead>
            <tbody>
              {list.data!.items.map((row) => (
                <Fragment key={row.id}>
                  <tr className={pending?.id === row.id ? "editing" : undefined}>
                    <td className="muted">{formatDate(row.booked_on)}</td>
                    <td><strong>{row.description}</strong>{row.counterparty && <div><small>{row.counterparty}</small></div>}</td>
                    <td>
                      {owner ? (
                        <select
                          aria-label={`${t("Kategori", "Category")}: ${row.description}`}
                          className={row.category_id ? undefined : "unset"}
                          value={pending?.id === row.id ? pending.category : row.category_id ?? ""}
                          onChange={(e) => setPending({ id: row.id, category: e.target.value, pattern: (row.counterparty ?? row.description).slice(0, 100) })}
                        >
                          <option value="" disabled>{categoryName("Kategorisiz")}</option>
                          {categories.data?.map((c) => <option key={c.id} value={c.id}>{categoryName(c.name)}</option>)}
                        </select>
                      ) : name(row.category_id)}
                      {row.category_source && <span className={row.category_source === "llm" ? "badge ai" : "badge"}>
                          {row.category_source === "llm" && <Sparkles size={11} aria-hidden />}
                          {source(row.category_source)}
                        </span>}
                    </td>
                    <td className={`num ${Number(row.amount) > 0 ? "money-in" : "money-out"}`}>
                      {Number(row.amount) > 0 && "+"}{formatTRY(row.amount)}
                    </td>
                  </tr>
                  {pending?.id === row.id && (
                    <tr className="editing">
                      <td colSpan={4}>
                        <div className="row">
                          <label>{t("İçinde bu metin geçen kategorisiz işlemler", "Uncategorized transactions containing this text")}
                            <input size={36} maxLength={100} value={pending.pattern} onChange={(e) => setPending({ ...pending, pattern: e.target.value })} />
                          </label>
                          <button onClick={() => save(true)}>{t("Benzerlerine de uygula", "Apply to similar ones")}</button>
                          <button className="secondary" onClick={() => save(false)}>{t("Yalnız bu işlem", "This one only")}</button>
                          <button className="quiet" onClick={() => setPending(null)}>{t("Vazgeç", "Cancel")}</button>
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
          <button className="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("Önceki", "Previous")}</button>
          <span className="muted">{page + 1} / {Math.ceil(total / PAGE)}</span>
          <button className="secondary" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>{t("Sonraki", "Next")}</button>
        </div>
      )}
    </>
  );
}
