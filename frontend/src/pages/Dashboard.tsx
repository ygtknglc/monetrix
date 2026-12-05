import { ArrowDownLeft, ArrowUpRight, LayoutDashboard, Scale } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDate, formatMonth, formatTRY } from "../format";
import { type Account, useApi } from "../hooks";
import { Empty, PageHead } from "../ui";

type Balance = { date: string; balance: string };
type Monthly = { month: string; income: string; expense: string };
type ByCategory = { category: string; total: string };
type Recent = { items: { id: string; booked_on: string; amount: string; description: string; counterparty: string | null }[] };

// Validated pair (dataviz palette check, light surface).
const INCOME = "#2a78d6";
const EXPENSE = "#eb6834";
const compact = new Intl.NumberFormat("tr-TR", { notation: "compact" });
const axis = { tickLine: false, axisLine: false };
const tick = (fill: string) => ({ fill, fontSize: 12 });
const money = (value: unknown) => formatTRY(Number(value));
const tooltip = { contentStyle: { borderRadius: 10, border: "1px solid #e3e9e7", fontSize: 13, color: "#0f1f1d" } };

/** Change against the previous month; `rising` says whether an increase is good news. */
function trend(now: number, before: number | undefined, rising: "good" | "bad") {
  if (!before || before < 0) return null;
  const percent = Math.round(((now - before) / before) * 100);
  if (percent === 0) return { text: "Önceki ayla aynı", tone: "" };
  const good = percent > 0 === (rising === "good");
  return { text: `%${Math.abs(percent)} ${percent > 0 ? "artış" : "azalış"}`, tone: good ? "good" : "bad" };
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
  return percent === 0 && part > 0 ? "<%1" : `%${percent}`;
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

  if (error) return <p role="alert">{error}</p>;
  if (!balance.data || !monthly.data || !categories.data) return <p className="muted">Yükleniyor…</p>;
  if (balance.data.length === 0)
    return (
      <>
        <PageHead title="Pano" />
        <Empty icon={<LayoutDashboard aria-hidden />}>
          Henüz işlem yok. <Link to="/yukle">Döküm yükleyin</Link> ve nakit akışınız burada görünsün.
        </Empty>
      </>
    );

  const latest = balance.data[balance.data.length - 1];
  const line = balance.data.map((p) => ({ date: p.date, balance: Number(p.balance) }));
  const bars = monthly.data.map((m) => ({ month: m.month, Gelir: Number(m.income), Gider: Number(m.expense) }));
  const current = bars.at(-1);
  const previous = bars.at(-2);
  const net = (m: typeof current) => (m ? m.Gelir - m.Gider : 0);
  const spent = categories.data.reduce((sum, c) => sum + Number(c.total), 0);

  return (
    <>
      <PageHead title="Pano" hint={current && `Özet kartları: ${formatMonth(current.month)}`}>
        <label>Hesap
          <select value={account} onChange={(e) => setAccount(e.target.value)}>
            <option value="">Tüm hesaplar</option>
            {accounts.data?.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        </label>
        <label>Dönem
          <select value={months} onChange={(e) => setMonths(Number(e.target.value))}>
            {[3, 6, 12, 24].map((n) => <option key={n} value={n}>Son {n} ay</option>)}
          </select>
        </label>
      </PageHead>

      {current && (
        <div className="overview">
          <Stat label="Gelir" value={current.Gelir} icon={<ArrowDownLeft aria-hidden />} note={trend(current.Gelir, previous?.Gelir, "good")} />
          <Stat label="Gider" value={current.Gider} icon={<ArrowUpRight aria-hidden />} note={trend(current.Gider, previous?.Gider, "bad")} />
          <Stat label="Net akış" value={net(current)} icon={<Scale aria-hidden />}
            note={net(current) < 0 ? { text: "Gider geliri aştı", tone: "bad" } : { text: "Artıda", tone: "good" }} />
        </div>
      )}

      <section className="card hero" aria-label="Bakiye seyri">
        <p className="muted">{formatDate(latest.date)} itibarıyla bakiye</p>
        <p className="figure">{formatTRY(latest.balance)}</p>
        <ResponsiveContainer width="100%" height={230}>
          <AreaChart data={line} margin={{ left: 0, right: 8 }}>
            <defs>
              <linearGradient id="balance" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#34d399" stopOpacity={0.35} />
                <stop offset="100%" stopColor="#34d399" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="rgb(255 255 255 / .1)" vertical={false} />
            <XAxis dataKey="date" {...axis} tick={tick("#a7d4cb")} tickFormatter={formatDate} minTickGap={48} />
            <YAxis {...axis} tick={tick("#a7d4cb")} width={58} tickFormatter={(v) => compact.format(v)} />
            <Tooltip {...tooltip} formatter={money} labelFormatter={(l) => formatDate(String(l))} />
            <Area isAnimationActive={false} type="monotone" dataKey="balance" name="Bakiye" stroke="#34d399" strokeWidth={2} fill="url(#balance)" dot={line.length < 2} />
          </AreaChart>
        </ResponsiveContainer>
      </section>

      <section className="card">
        <div className="card-head"><h2>Aylık gelir ve gider</h2></div>
        <ResponsiveContainer width="100%" height={270}>
          <BarChart data={bars} barGap={3}>
            <CartesianGrid stroke="#e9eeec" vertical={false} />
            <XAxis dataKey="month" {...axis} tick={tick("#5c6f6b")} tickFormatter={formatMonth} />
            <YAxis {...axis} tick={tick("#5c6f6b")} width={58} tickFormatter={(v) => compact.format(v)} />
            <Tooltip {...tooltip} cursor={{ fill: "#f4f6f5" }} formatter={money} labelFormatter={(l) => formatMonth(String(l))} />
            <Legend iconType="circle" iconSize={9} formatter={(v) => <span style={{ color: "#0f1f1d", fontSize: 13 }}>{v}</span>} />
            <Bar isAnimationActive={false} dataKey="Gelir" fill={INCOME} radius={[4, 4, 0, 0]} maxBarSize={22} />
            <Bar isAnimationActive={false} dataKey="Gider" fill={EXPENSE} radius={[4, 4, 0, 0]} maxBarSize={22} />
          </BarChart>
        </ResponsiveContainer>
        <details>
          <summary>Tablo olarak göster</summary>
          <table>
            <thead><tr><th>Ay</th><th className="num">Gelir</th><th className="num">Gider</th></tr></thead>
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
          <div className="card-head"><h2>Para nereye gidiyor</h2><small>Son {months} ay</small></div>
          {categories.data.length === 0 ? <p className="muted">Bu dönemde gider yok.</p> : (
            <ul className="shares">
              {categories.data.map((c) => (
                <li key={c.category}>
                  <span>{c.category}</span>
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
          <div className="card-head"><h2>Son işlemler</h2><Link to="/islemler">Tümünü gör</Link></div>
          {recent.error && <p className="muted">İşlemler alınamadı.</p>}
          <ul className="feed">
            {recent.data?.items.map((t) => {
              const incoming = Number(t.amount) > 0;
              return (
                <li key={t.id}>
                  <span className={incoming ? "dot in" : "dot"}>
                    {incoming ? <ArrowDownLeft size={18} aria-hidden /> : <ArrowUpRight size={18} aria-hidden />}
                  </span>
                  <div><span>{t.description}</span><small>{formatDate(t.booked_on)}</small>{t.counterparty && <small>{t.counterparty}</small>}</div>
                  <span className={`num ${incoming ? "money-in" : "money-out"}`}>{incoming && "+"}{formatTRY(t.amount)}</span>
                </li>
              );
            })}
          </ul>
        </section>
      </div>
    </>
  );
}
