import { TrendingUp } from "lucide-react";
import { useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDate, formatTRY } from "../format";
import { type Account, useApi } from "../hooks";
import { AXIS, BAD, GOLD, GRID, tooltip } from "../theme";
import { Empty, Method, PageHead } from "../ui";

type Point = { date: string; expected: string; low: string; high: string };
type Result = {
  status: "ok" | "insufficient_history"; as_of: string | null; stale: boolean; balance: string;
  horizons: (Point & { days: number })[]; series: Point[];
  recurring: { label: string; amount: string; cadence: "weekly" | "monthly"; next_date: string }[];
  negative: { expected: string | null; low: string | null };
};

const CADENCE = { weekly: "Haftalık", monthly: "Aylık" };
const compact = new Intl.NumberFormat("tr-TR", { notation: "compact" });
const axis = { tickLine: false, axisLine: false, tick: { fill: AXIS, fontSize: 12 } };

function Warning({ negative }: { negative: Result["negative"] }) {
  if (negative.expected)
    return <p role="alert">Dikkat: beklenen bakiye {formatDate(negative.expected)} tarihinde eksiye düşüyor.</p>;
  if (negative.low)
    return <p role="alert">Dikkat: aralığın alt ucu {formatDate(negative.low)} tarihinde eksiye düşüyor.</p>;
  return <p role="status">90 gün içinde eksiye düşme beklenmiyor.</p>;
}

export default function Forecast() {
  const [account, setAccount] = useState("");
  const accounts = useApi<Account[]>("/accounts");
  const result = useApi<Result>(`/forecast${account && `?account_id=${account}`}`);
  const data = result.loading ? undefined : result.data;
  const head = (
    <PageHead title="Tahmin" method={<Method>İstatistik hesabı, yapay zekâ yok</Method>} hint={data?.as_of ? `Son işlem: ${formatDate(data.as_of)}, bakiye ${formatTRY(data.balance)}` : undefined}>
      <label>Hesap
        <select value={account} onChange={(e) => setAccount(e.target.value)}>
          <option value="">Tüm hesaplar</option>
          {accounts.data?.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </select>
      </label>
    </PageHead>
  );

  if (result.error) return <>{head}<p role="alert">{result.error}</p></>;
  if (!data) return <>{head}<p className="muted">Yükleniyor…</p></>;
  if (data.status !== "ok")
    return <>{head}<Empty icon={<TrendingUp aria-hidden />}>Tahmin için en az 3 aylık işlem geçmişi gerekir.</Empty></>;

  const chart = data.series.map((p) => ({ date: p.date, Beklenen: Number(p.expected), Aralık: [Number(p.low), Number(p.high)] }));
  const weekly = data.series.filter((_, i) => i % 7 === 0);

  return (
    <>
      {head}
      {data.stale && <p role="status">Veriler eski: tahmin bugünden değil, son işlem tarihinden başlar. Güncel döküm yükleyin.</p>}
      <Warning negative={data.negative} />
      <div className="overview">
        {data.horizons.map((h) => (
          <div className="card stat" role="group" aria-label={`${h.days} gün sonra`} key={h.days}>
            <div className="stat-top"><span>{h.days} gün sonra</span><small>{formatDate(h.date)}</small></div>
            <span className="value">{formatTRY(h.expected)}</span>
            <small>Aralık: {formatTRY(h.low)} ile {formatTRY(h.high)}</small>
          </div>
        ))}
      </div>
      <section className="card">
        <div className="card-head"><h2>Beklenen bakiye</h2><small>Çizgi beklenen, gölge %80 aralık</small></div>
        <ResponsiveContainer width="100%" height={280}>
          <ComposedChart data={chart} margin={{ left: 0, right: 8 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="date" {...axis} tickFormatter={formatDate} minTickGap={48} />
            <YAxis {...axis} width={58} tickFormatter={(v) => compact.format(v)} />
            <Tooltip {...tooltip} labelFormatter={(l) => formatDate(String(l))}
              formatter={(v) => (Array.isArray(v) ? v.map((n) => formatTRY(Number(n))).join(" ile ") : formatTRY(Number(v)))} />
            <ReferenceLine y={0} stroke={BAD} strokeDasharray="4 4" ifOverflow="extendDomain" />
            <Area isAnimationActive={false} dataKey="Aralık" stroke="none" fill={GOLD} fillOpacity={0.16} />
            <Line isAnimationActive={false} dataKey="Beklenen" stroke={GOLD} strokeWidth={2} dot={false} />
          </ComposedChart>
        </ResponsiveContainer>
        <p className="muted note">
          Bu bir tahmin, garanti değil. Tekrarlayan ödemelere ve geçmiş haftaların ortalamasına dayanır; henüz yaşanmamış değişiklikleri bilemez.
        </p>
        <details>
          <summary>Tablo olarak göster</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>Tarih</th><th className="num">Alt uç</th><th className="num">Beklenen</th><th className="num">Üst uç</th></tr></thead>
              <tbody>
                {weekly.map((p) => (
                  <tr key={p.date}><td>{formatDate(p.date)}</td><td className="num">{formatTRY(p.low)}</td><td className="num">{formatTRY(p.expected)}</td><td className="num">{formatTRY(p.high)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </section>
      <section className="card flush scroll">
        <table>
          <thead><tr><th>Tekrarlayan ödeme</th><th>Sıklık</th><th>Sıradaki</th><th className="num">Beklenen tutar</th></tr></thead>
          <tbody>
            {data.recurring.length === 0 && <tr><td colSpan={4} className="muted">Tekrarlayan ödeme bulunamadı.</td></tr>}
            {data.recurring.map((r) => (
              <tr key={`${r.label}-${r.next_date}-${r.amount}`}>
                <td><strong>{r.label}</strong></td><td>{CADENCE[r.cadence]}</td><td>{formatDate(r.next_date)}</td>
                <td className={`num ${Number(r.amount) > 0 ? "money-in" : "money-out"}`}>{formatTRY(r.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
