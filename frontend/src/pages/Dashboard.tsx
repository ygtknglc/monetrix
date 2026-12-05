import { ArrowDownLeft, ArrowUpRight, LayoutDashboard, Scale } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatCompact, formatDate, formatMonth, formatTRY } from "../format";
import { t } from "../i18n";
import { categoryName } from "../server-text";
import { type Account, useApi } from "../hooks";
import { AXIS, EXPENSE, GOLD, GRID, INCOME, INK, tooltip } from "../theme";
import { Empty, PageHead } from "../ui";

type Balance = { date: string; balance: string };
type Monthly = { month: string; income: string; expense: string };
type ByCategory = { category: string; total: string };
type Recent = { items: { id: string; booked_on: string; amount: string; description: string; counterparty: string | null }[] };

const axis = { tickLine: false, axisLine: false };
const tick = (fill: string) => ({ fill, fontSize: 12 });
const money = (value: unknown) => formatTRY(Number(value));

/** Change against the previous month; `rising` says whether an increase is good news. */
function trend(now: number, before: number | undefined, rising: "good" | "bad") {
  if (!before || before < 0) return null;
  const percent = Math.round(((now - before) / before) * 100);
  if (percent === 0) return { text: t("Önceki ayla aynı", "Same as the month before"), tone: "" };
  const good = percent > 0 === (rising === "good");
  const size = Math.abs(percent);
  const text = percent > 0 ? t(`%${size} artış`, `up ${size}%`) : t(`%${size} azalış`, `down ${size}%`);
  return { text, tone: good ? "good" : "bad" };
}

function Stat({ label, value, icon, note }: { label: string; value: number; icon: ReactNode; note: ReturnType<typeof trend> }) {
  return (
    <div className="card stat" role="group" aria-label={label}>
      <div className="stat-top"><span>{label}</span><span className="icon-tile">{icon}</span></div>
      <span className="value">{formatTRY(value)}</span>
      {note && <span className={`trend ${note.tone}`}>{note.text}</span>}
    </div>
  );
}

// A category with some spending must never read as zero percent.
function share(part: number, whole: number) {
  const percent = Math.round((part / whole) * 100);
  return percent === 0 && part > 0 ? t("<%1", "<1%") : t(`%${percent}`, `${percent}%`);
}

export default function Dashboard() {
  const [account, setAccount] = useState("");
  const [months, setMonths] = useState(12);
  const filter = account ? `&account_id=${account}` : "";
  const query = `?months=${months}${filter}`;
  const accounts = useApi<Account[]>("/accounts");
  const balance = useApi<Balance[]>(`/dashboard/balance${query}`);
  const monthly = useApi<Monthly[]>(`/dashboard/monthly${query}`);
  const categories = useApi<ByCategory[]>(`/dashboard/categories${query}`);
  const recent = useApi<Recent>(`/transactions?limit=6${filter}`);
  const error = balance.error || monthly.error || categories.error;
  const loading = balance.loading || monthly.loading || categories.loading;

  if (error) return <p role="alert">{error}</p>;
  if (!balance.data || !monthly.data || !categories.data) return <p className="muted">{t("Yükleniyor…", "Loading…")}</p>;
  if (balance.data.length === 0)
    return (
      <>
        <PageHead title={t("Pano", "Dashboard")} />
        <Empty icon={<LayoutDashboard aria-hidden />}>
          {t("Henüz işlem yok.", "No transactions yet.")} <Link to="/yukle">{t("Döküm yükleyin", "Upload a statement")}</Link> {t("ve nakit akışınız burada görünsün.", "to see your cash flow here.")}
        </Empty>
      </>
    );

  const latest = balance.data[balance.data.length - 1];
  const line = balance.data.map((p) => ({ date: p.date, balance: Number(p.balance) }));
  const bars = monthly.data.map((m) => ({ month: m.month, income: Number(m.income), expense: Number(m.expense) }));
  const current = bars.at(-1);
  const previous = bars.at(-2);
  const net = (m: typeof current) => (m ? m.income - m.expense : 0);
  const spent = categories.data.reduce((sum, c) => sum + Number(c.total), 0);

  return (
    <>
      <PageHead title={t("Pano", "Dashboard")} hint={current && `${t("Özet kartları", "Summary cards")}: ${formatMonth(current.month)}`}>
        <label>{t("Hesap", "Account")}
          <select value={account} onChange={(e) => setAccount(e.target.value)}>
            <option value="">{t("Tüm hesaplar", "All accounts")}</option>
            {accounts.data?.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        </label>
        <label>{t("Dönem", "Period")}
          <select value={months} onChange={(e) => setMonths(Number(e.target.value))}>
            {[3, 6, 12, 24].map((n) => <option key={n} value={n}>{t(`Son ${n} ay`, `Last ${n} months`)}</option>)}
          </select>
        </label>
      </PageHead>

      <div className={loading ? "stale" : undefined} aria-busy={loading}>
      {current && (
        <div className="overview">
          <Stat label={t("Gelir", "Income")} value={current.income} icon={<ArrowDownLeft aria-hidden />} note={trend(current.income, previous?.income, "good")} />
          <Stat label={t("Gider", "Expenses")} value={current.expense} icon={<ArrowUpRight aria-hidden />} note={trend(current.expense, previous?.expense, "bad")} />
          <Stat label={t("Net akış", "Net flow")} value={net(current)} icon={<Scale aria-hidden />}
            note={net(current) < 0 ? { text: t("Gider geliri aştı", "Spent more than earned"), tone: "bad" } : { text: t("Artıda", "In surplus"), tone: "good" }} />
        </div>
      )}

      <section className="card hero" aria-label={t("Bakiye seyri", "Balance over time")}>
        <p className="muted">{t(`${formatDate(latest.date)} itibarıyla bakiye`, `Balance as of ${formatDate(latest.date)}`)}</p>
        <p className="figure">{formatTRY(latest.balance)}</p>
        <ResponsiveContainer width="100%" height={230}>
          <AreaChart data={line} margin={{ left: 0, right: 8 }}>
            <defs>
              <linearGradient id="balance" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={GOLD} stopOpacity={0.35} />
                <stop offset="100%" stopColor={GOLD} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="date" {...axis} tick={tick(AXIS)} tickFormatter={formatDate} minTickGap={48} />
            <YAxis {...axis} tick={tick(AXIS)} width={58} tickFormatter={formatCompact} />
            <Tooltip {...tooltip} formatter={money} labelFormatter={(l) => formatDate(String(l))} />
            <Area isAnimationActive={false} type="monotone" dataKey="balance" name={t("Bakiye", "Balance")} stroke={GOLD} strokeWidth={2} fill="url(#balance)" dot={line.length < 2} />
          </AreaChart>
        </ResponsiveContainer>
      </section>

      <section className="card">
        <div className="card-head"><h2>{t("Aylık gelir ve gider", "Monthly income and expenses")}</h2></div>
        <ResponsiveContainer width="100%" height={270}>
          <BarChart data={bars} barGap={3}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="month" {...axis} tick={tick(AXIS)} tickFormatter={formatMonth} />
            <YAxis {...axis} tick={tick(AXIS)} width={58} tickFormatter={formatCompact} />
            <Tooltip {...tooltip} cursor={{ fill: "rgb(255 255 255 / .04)" }} formatter={money} labelFormatter={(l) => formatMonth(String(l))} />
            <Legend iconType="circle" iconSize={9} formatter={(v) => <span style={{ color: INK, fontSize: 13 }}>{v}</span>} />
            <Bar isAnimationActive={false} dataKey="income" name={t("Gelir", "Income")} fill={INCOME} radius={[4, 4, 0, 0]} maxBarSize={22} />
            <Bar isAnimationActive={false} dataKey="expense" name={t("Gider", "Expenses")} fill={EXPENSE} radius={[4, 4, 0, 0]} maxBarSize={22} />
          </BarChart>
        </ResponsiveContainer>
        <details>
          <summary>{t("Tablo olarak göster", "Show as a table")}</summary>
          <table>
            <thead><tr><th>{t("Ay", "Month")}</th><th className="num">{t("Gelir", "Income")}</th><th className="num">{t("Gider", "Expenses")}</th></tr></thead>
            <tbody>
              {monthly.data.map((m) => (
                <tr key={m.month}><td>{formatMonth(m.month)}</td><td className="num">{formatTRY(m.income)}</td><td className="num">{formatTRY(m.expense)}</td></tr>
              ))}
            </tbody>
          </table>
        </details>
      </section>

      <div className="split">
        <section className="card">
          <div className="card-head"><h2>{t("Para nereye gidiyor", "Where the money goes")}</h2><small>{t(`Son ${months} ay`, `Last ${months} months`)}</small></div>
          {categories.data.length === 0 ? <p className="muted">{t("Bu dönemde gider yok.", "No spending in this period.")}</p> : (
            <ul className="shares">
              {categories.data.map((c) => (
                <li key={c.category}>
                  <span>{categoryName(c.category)}</span>
                  <span className="amount">{formatTRY(c.total)}</span>
                  <span className="percent">{share(Number(c.total), spent)}</span>
                  <svg className="meter" preserveAspectRatio="none" viewBox="0 0 100 7" aria-hidden="true">
                    <rect width={(Number(c.total) / Number(categories.data![0].total)) * 100} height="7" fill={EXPENSE} />
                  </svg>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="card">
          <div className="card-head"><h2>{t("Son işlemler", "Recent transactions")}</h2><Link to="/islemler">{t("Tümünü gör", "See all")}</Link></div>
          {recent.error && <p className="muted">{t("İşlemler alınamadı.", "Transactions could not be loaded.")}</p>}
          <ul className="feed">
            {recent.data?.items.map((row) => {
              const incoming = Number(row.amount) > 0;
              return (
                <li key={row.id}>
                  <span className={incoming ? "dot in" : "dot"}>
                    {incoming ? <ArrowDownLeft size={18} aria-hidden /> : <ArrowUpRight size={18} aria-hidden />}
                  </span>
                  <div><span>{row.description}</span><small>{formatDate(row.booked_on)}</small>{row.counterparty && <small>{row.counterparty}</small>}</div>
                  <span className={`num ${incoming ? "money-in" : "money-out"}`}>{incoming && "+"}{formatTRY(row.amount)}</span>
                </li>
              );
            })}
          </ul>
        </section>
      </div>
      </div>
    </>
  );
}
