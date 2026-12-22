import { Receipt } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { formatDate, formatTRY } from "../format";
import { useApi } from "../hooks";
import { t } from "../i18n";
import { Empty, Method, PageHead } from "../ui";

type Payment = { id: string; booked_on: string; description: string; counterparty: string | null };
type Invoice = {
  id: string; vendor: string; amount: string; issued_on: string; due_on: string | null;
  status: "paid" | "possible" | "open" | "overdue"; confirmed: boolean; payments: Payment[];
};

const STATUS = {
  paid: { tr: "Ödendi", en: "Paid", tone: "badge" },
  possible: { tr: "Onay bekliyor", en: "Needs confirmation", tone: "badge ai" },
  open: { tr: "Ödenmedi", en: "Unpaid", tone: "badge" },
  overdue: { tr: "Gecikmiş", en: "Overdue", tone: "badge error" },
};

/** "8.400,50" and "8400.50" both become "8400.50". */
const amountText = (value: string) => {
  const text = value.replace(/[\s₺]/g, "");
  if (text.includes(",")) return text.replace(/\./g, "").replace(",", ".");
  return /^\d{1,3}(\.\d{3})+$/.test(text) ? text.replace(/\./g, "") : text;
};

/** Fields a model proposed from a document; the owner checks them before anything is saved. */
type Draft = { vendor: string | null; amount: string | null; issued_on: string | null; due_on: string | null };

export default function Invoices() {
  const session = useAuth().session;
  const owner = session?.org.role === "owner";
  const location = useLocation();
  const navigate = useNavigate();
  // The history entry outlives a change of business, so a draft says which one it was read for.
  const draft: Draft | undefined = location.state?.orgId === session?.org.id ? location.state?.draft : undefined;
  const list = useApi<Invoice[]>("/invoices");
  const [removing, setRemoving] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await action();
      setRemoving("");
      list.reload();
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const body = JSON.stringify({
      vendor: data.get("vendor"), amount: amountText(String(data.get("amount"))),
      issued_on: data.get("issued_on"), due_on: data.get("due_on") || null,
    });
    if (await run(() => api("/invoices", { method: "POST", body }))) {
      form.reset();
      if (draft) navigate(location.pathname, { replace: true, state: null });
    }
  }

  const answer = (invoice: Invoice, payment: Payment, verb: "confirm" | "reject") =>
    run(() => api(`/invoices/${invoice.id}/${verb}`, { method: "POST", body: JSON.stringify({ transaction_id: payment.id }) }));

  const invoices = list.data ?? [];
  return (
    <>
      <PageHead title={t("Faturalar", "Invoices")}
        hint={t("Gelen faturalarınızı girin; hangisinin ödendiğini banka hareketlerinden görün.",
          "Enter the invoices you received and see from your bank transactions which are paid.")} />
      {(error || list.error) && <p role="alert">{error || list.error}</p>}

      {owner && (
        <form key={draft ? location.key : "empty"} onSubmit={add} className="card">
          <div className="card-head">
            <h2>{t("Fatura ekle", "Add an invoice")}</h2>
            <small>{t("Vade boşsa fatura tarihinden 30 gün sonrası sayılır.", "Without a due date, 30 days after the invoice date is assumed.")}</small>
          </div>
          {draft && (
            <p><Method ai>{t("Yapay zekâ önerisi: belgeyle karşılaştırıp onaylayın", "Proposed by AI: check it against the document before adding")}</Method></p>
          )}
          <div className="fields">
            <label>{t("Firma", "Vendor")}<input name="vendor" defaultValue={draft?.vendor ?? ""} required minLength={2} maxLength={200} /></label>
            <label>{t("Tutar (₺)", "Amount (₺)")}<input name="amount" defaultValue={draft?.amount?.replace(".", t(",", ".")) ?? ""} required inputMode="decimal" maxLength={20} /></label>
            <label>{t("Fatura tarihi", "Invoice date")}<input name="issued_on" type="date" defaultValue={draft?.issued_on ?? ""} required /></label>
            <label>{t("Son ödeme tarihi", "Due date")}<input name="due_on" type="date" defaultValue={draft?.due_on ?? ""} /></label>
            <button disabled={busy}>{t("Faturayı ekle", "Add invoice")}</button>
          </div>
        </form>
      )}

      {list.data && invoices.length === 0 && <Empty icon={<Receipt />}>{t("Henüz fatura yok.", "No invoices yet.")}</Empty>}
      {invoices.length > 0 && (
        <div className="card flush scroll">
          <table>
            <thead>
              <tr>
                <th>{t("Firma", "Vendor")}</th><th className="num">{t("Tutar", "Amount")}</th><th>{t("Vade", "Due")}</th>
                <th>{t("Durum", "Status")}</th><th>{t("Ödeme", "Payment")}</th>{owner && <th className="num">{t("İşlem", "Action")}</th>}
              </tr>
            </thead>
            <tbody>
              {invoices.map((invoice) => (
                <tr key={invoice.id}>
                  <td><strong>{invoice.vendor}</strong><br /><small>{formatDate(invoice.issued_on)}</small></td>
                  <td className="num">{formatTRY(invoice.amount)}</td>
                  <td>{invoice.due_on ? formatDate(invoice.due_on) : "—"}</td>
                  <td><span className={STATUS[invoice.status].tone}>{t(STATUS[invoice.status].tr, STATUS[invoice.status].en)}</span></td>
                  <td>
                    {invoice.payments.length === 0 && "—"}
                    {invoice.payments.map((payment) => (
                      <div key={payment.id} className="row">
                        <small>{formatDate(payment.booked_on)} · {payment.counterparty || payment.description}</small>
                        {owner && !invoice.confirmed && (
                          <button className="secondary" disabled={busy} onClick={() => answer(invoice, payment, "confirm")}>{t("Onayla", "Confirm")}</button>
                        )}
                        {owner && (
                          <button className="quiet" disabled={busy} onClick={() => answer(invoice, payment, "reject")}>{t("Bu değil", "Not this one")}</button>
                        )}
                      </div>
                    ))}
                  </td>
                  {owner && (
                    <td className="num">
                      {removing === invoice.id ? (
                        <>
                          <button disabled={busy} onClick={() => run(() => api(`/invoices/${invoice.id}`, { method: "DELETE" }))}>{t("Evet, sil", "Yes, delete")}</button>{" "}
                          <button className="quiet" onClick={() => setRemoving("")}>{t("Vazgeç", "Cancel")}</button>
                        </>
                      ) : (
                        <button className="secondary" onClick={() => setRemoving(invoice.id)}>{t("Sil", "Delete")}</button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
