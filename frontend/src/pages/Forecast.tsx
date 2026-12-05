import { TrendingUp } from "lucide-react";
import { useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatCompact, formatDate, formatTRY } from "../format";
import { t } from "../i18n";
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

const axis = { tickLine: false, axisLine: false, tick: { fill: AXIS, fontSize: 12 } };

function Warning({ negative }: { negative: Result["negative"] }) {
  if (negative.expected)
    return <p role="alert">{t(`Dikkat: beklenen bakiye ${formatDate(negative.expected)} tarihinde eksiye düşüyor.`, `Warning: the expected balance goes below zero on ${formatDate(negative.expected)}.`)}</p>;
  if (negative.low)
    return <p role="alert">{t(`Dikkat: aralığın alt ucu ${formatDate(negative.low)} tarihinde eksiye düşüyor.`, `Warning: the low end of the range goes below zero on ${formatDate(negative.low)}.`)}</p>;
  return <p role="status">{t("90 gün içinde eksiye düşme beklenmiyor.", "The balance is not expected to go below zero within 90 days.")}</p>;
}

export default function Forecast() {
  const [account, setAccount] = useState("");
  const accounts = useApi<Account[]>("/accounts");
  const result = useApi<Result>(`/forecast${account && `?account_id=${account}`}`);
  const data = result.loading ? undefined : result.data;
  const head = (
    <PageHead title={t("Tahmin", "Forecast")} method={<Method>{t("İstatistik hesabı, yapay zekâ yok", "Statistics, no AI")}</Method>}
      hint={data?.as_of ? t(`Son işlem: ${formatDate(data.as_of)}, bakiye ${formatTRY(data.balance)}`, `Last transaction: ${formatDate(data.as_of)}, balance ${formatTRY(data.balance)}`) : undefined}>
      <label>{t("Hesap", "Account")}
        <select value={account} onChange={(e) => setAccount(e.target.value)}>
          <option value="">{t("Tüm hesaplar", "All accounts")}</option>
          {accounts.data?.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </select>
      </label>
    </PageHead>
  );

  if (result.error) return <>{head}<p role="alert">{result.error}</p></>;
  if (!data) return <>{head}<p className="muted">{t("Yükleniyor…", "Loading…")}</p></>;
  if (data.status !== "ok")
    return <>{head}<Empty icon={<TrendingUp aria-hidden />}>{t("Tahmin için en az 3 aylık işlem geçmişi gerekir.", "A forecast needs at least 3 months of history.")}</Empty></>;

  const chart = data.series.map((p) => ({ date: p.date, expected: Number(p.expected), range: [Number(p.low), Number(p.high)] }));
  const weekly = data.series.filter((_, i) => i % 7 === 0);

  return (
    <>
      {head}
      {data.stale && <p role="status">{t("Veriler eski: tahmin bugünden değil, son işlem tarihinden başlar. Güncel döküm yükleyin.", "The data is old: the forecast starts at the last transaction, not today. Upload a recent statement.")}</p>}
      <Warning negative={data.negative} />
      <div className="overview">
        {data.horizons.map((h) => (
          <div className="card stat" role="group" aria-label={t(`${h.days} gün sonra`, `In ${h.days} days`)} key={h.days}>
            <div className="stat-top"><span>{t(`${h.days} gün sonra`, `In ${h.days} days`)}</span><small>{formatDate(h.date)}</small></div>
            <span className="value">{formatTRY(h.expected)}</span>
            <small>{t("Aralık", "Range")}: {formatTRY(h.low)} {t("ile", "to")} {formatTRY(h.high)}</small>
          </div>
        ))}
      </div>
      <section className="card">
        <div className="card-head"><h2>{t("Beklenen bakiye", "Expected balance")}</h2><small>{t("Çizgi beklenen, gölge %80 aralık", "Line: expected. Shade: 80% range")}</small></div>
        <ResponsiveContainer width="100%" height={280}>
          <ComposedChart data={chart} margin={{ left: 0, right: 8 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="date" {...axis} tickFormatter={formatDate} minTickGap={48} />
            <YAxis {...axis} width={58} tickFormatter={formatCompact} />
            <Tooltip {...tooltip} labelFormatter={(l) => formatDate(String(l))}
              formatter={(v) => (Array.isArray(v) ? v.map((n) => formatTRY(Number(n))).join(t(" ile ", " to ")) : formatTRY(Number(v)))} />
            <ReferenceLine y={0} stroke={BAD} strokeDasharray="4 4" ifOverflow="extendDomain" />
            <Area isAnimationActive={false} dataKey="range" name={t("Aralık", "Range")} stroke="none" fill={GOLD} fillOpacity={0.16} />
            <Line isAnimationActive={false} dataKey="expected" name={t("Beklenen", "Expected")} stroke={GOLD} strokeWidth={2} dot={false} />
          </ComposedChart>
        </ResponsiveContainer>
        <p className="muted note">
          {t("Bu bir tahmin, garanti değil. Tekrarlayan ödemelere ve geçmiş haftaların ortalamasına dayanır; henüz yaşanmamış değişiklikleri bilemez.",
            "This is a forecast, not a guarantee. It rests on recurring payments and the average of past weeks; it cannot know about changes that have not happened yet.")}
        </p>
        <details>
          <summary>{t("Tablo olarak göster", "Show as a table")}</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>{t("Tarih", "Date")}</th><th className="num">{t("Alt uç", "Low")}</th><th className="num">{t("Beklenen", "Expected")}</th><th className="num">{t("Üst uç", "High")}</th></tr></thead>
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
          <thead><tr><th>{t("Tekrarlayan ödeme", "Recurring payment")}</th><th>{t("Sıklık", "Frequency")}</th><th>{t("Sıradaki", "Next")}</th><th className="num">{t("Beklenen tutar", "Expected amount")}</th></tr></thead>
          <tbody>
            {data.recurring.length === 0 && <tr><td colSpan={4} className="muted">{t("Tekrarlayan ödeme bulunamadı.", "No recurring payments found.")}</td></tr>}
            {data.recurring.map((r) => (
              <tr key={`${r.label}-${r.next_date}-${r.amount}`}>
                <td><strong>{r.label}</strong></td><td>{r.cadence === "weekly" ? t("Haftalık", "Weekly") : t("Aylık", "Monthly")}</td><td>{formatDate(r.next_date)}</td>
                <td className={`num ${Number(r.amount) > 0 ? "money-in" : "money-out"}`}>{formatTRY(r.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
