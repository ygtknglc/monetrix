import { useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDate, formatMonth, formatTRY } from "../format";
import { type Account, useApi } from "../hooks";

type Balance = { date: string; balance: string };
type Monthly = { month: string; income: string; expense: string };
type ByCategory = { category: string; total: string };

// Validated pair (dataviz palette check, light surface).
const INCOME = "#2a78d6";
const EXPENSE = "#eb6834";
const GRID = "#e4ebe8";
const compact = new Intl.NumberFormat("tr-TR", { notation: "compact" });
const axis = { tick: { fill: "#51645e", fontSize: 12 }, tickLine: false, axisLine: false };
const money = (value: unknown) => formatTRY(Number(value));

export default function Dashboard() {
  const [account, setAccount] = useState("");
  const [months, setMonths] = useState(12);
  const query = `?months=${months}${account ? `&account_id=${account}` : ""}`;
  const accounts = useApi<Account[]>("/accounts");
  const balance = useApi<Balance[]>(`/dashboard/balance${query}`);
  const monthly = useApi<Monthly[]>(`/dashboard/monthly${query}`);
  const categories = useApi<ByCategory[]>(`/dashboard/categories${query}`);
  const error = balance.error || monthly.error || categories.error;

  if (error) return <p role="alert">{error}</p>;
  if (!balance.data || !monthly.data || !categories.data) return <p>Yükleniyor…</p>;
  if (balance.data.length === 0)
    return (
      <>
        <h1>Pano</h1>
        <p>Henüz işlem yok. <Link to="/yukle">Döküm yükleyin</Link> ve nakit akışınız burada görünsün.</p>
      </>
    );

  const latest = balance.data[balance.data.length - 1];
  const line = balance.data.map((p) => ({ date: p.date, balance: Number(p.balance) }));
  const bars = monthly.data.map((m) => ({ month: m.month, Gelir: Number(m.income), Gider: Number(m.expense) }));
  const spend = categories.data.map((c) => ({ category: c.category, Gider: Number(c.total) }));

  return (
    <>
      <h1>Pano</h1>
      <div className="row">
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
      </div>

      <section className="balance" aria-label="Bakiye seyri">
        <p>{formatDate(latest.date)} itibarıyla bakiye</p>
        <p className="figure">{formatTRY(latest.balance)}</p>
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={line}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="date" {...axis} tickFormatter={formatDate} minTickGap={40} />
            <YAxis {...axis} width={56} tickFormatter={(v) => compact.format(v)} />
            <Tooltip formatter={money} labelFormatter={(l) => formatDate(String(l))} />
            <Line isAnimationActive={false} type="stepAfter" dataKey="balance" name="Bakiye" stroke="#0f5e5a" strokeWidth={2} dot={line.length < 2} />
          </LineChart>
        </ResponsiveContainer>
      </section>

      <h2>Aylık gelir ve gider</h2>
      <div className="chart">
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={bars} barGap={2}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="month" {...axis} tickFormatter={formatMonth} />
            <YAxis {...axis} width={56} tickFormatter={(v) => compact.format(v)} />
            <Tooltip formatter={money} labelFormatter={(l) => formatMonth(String(l))} />
            <Legend formatter={(v) => <span style={{ color: "#14231f" }}>{v}</span>} />
            <Bar isAnimationActive={false} dataKey="Gelir" fill={INCOME} radius={[4, 4, 0, 0]} maxBarSize={24} />
            <Bar isAnimationActive={false} dataKey="Gider" fill={EXPENSE} radius={[4, 4, 0, 0]} maxBarSize={24} />
          </BarChart>
        </ResponsiveContainer>
      </div>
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

      <h2>Para nereye gidiyor</h2>
      {spend.length === 0 ? <p>Bu dönemde gider yok.</p> : (
        <>
          <div className="chart">
            <ResponsiveContainer width="100%" height={spend.length * 34 + 30}>
              <BarChart data={spend} layout="vertical">
                <CartesianGrid stroke={GRID} horizontal={false} />
                <XAxis type="number" {...axis} tickFormatter={(v) => compact.format(v)} />
                <YAxis type="category" dataKey="category" {...axis} width={140} />
                <Tooltip formatter={money} />
                <Bar isAnimationActive={false} dataKey="Gider" fill={EXPENSE} radius={[0, 4, 4, 0]} maxBarSize={20} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <details>
            <summary>Tablo olarak göster</summary>
            <table>
              <thead><tr><th>Kategori</th><th className="num">Gider</th></tr></thead>
              <tbody>{categories.data.map((c) => <tr key={c.category}><td>{c.category}</td><td className="num">{formatTRY(c.total)}</td></tr>)}</tbody>
            </table>
          </details>
        </>
      )}
    </>
  );
}
