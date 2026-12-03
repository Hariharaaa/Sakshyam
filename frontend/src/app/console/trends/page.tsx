"use client";
import { useState } from "react";
import { Bar, CartesianGrid, Cell, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { COMMISSIONERATES, CONFIG, CURRENT_WEEK, DATA_SOURCE, EVENTS, OFFICIAL, WEEKS, STATIONS, countable, seriesForCommissionerate, seriesForStation, stationById, type Commissionerate } from "@/lib/data";
import { useSession } from "@/lib/session";
import { Card, PageHeader, SimulatedPill } from "@/components/ui";

// One colour for "unusually high" bars, legend and summary (bg-gold turns blue inside the console theme)
const HIGH = "#a8741f";

export default function TrendsPage() {
  const o = useSession()!.officer!;
  const [scope, setScope] = useState<string>(o.stationId ?? o.commissionerate);
  const isStation = !!stationById[scope];
  const data = (isStation ? seriesForStation(scope) : seriesForCommissionerate(scope as Commissionerate)).map((p) => ({
    ...p,
    baseline: p.baseline == null ? null : +p.baseline.toFixed(2),
  }));

  const cyb26 = EVENTS.filter((e) => e.commissionerate === "Cyberabad" && countable(e)).length;
  const officialHalfYear = OFFICIAL.cyberabad.value / 2;
  const verified = OFFICIAL.telangana.verified && OFFICIAL.cyberabad.verified;
  const now = data[CURRENT_WEEK];

  return (
    <>
      <PageHeader
        title="Trends & official comparison"
        sub="Bars show how many narcotics events were counted each week. The line shows the usual level, worked out from recent weeks. An amber bar means that week was unusually high."
        right={
          <select value={scope} onChange={(e) => setScope(e.target.value)} className="rounded-lg bg-panel px-3 py-2 text-sm ring-1 ring-ink/10" aria-label="Area">
            {COMMISSIONERATES.map((c) => (
              <optgroup key={c.id} label={c.id}>
                <option value={c.id}>{c.id} (all stations)</option>
                {STATIONS.filter((s) => s.commissionerate === c.id).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        }
      />

      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-2xl">{isStation ? stationById[scope].name : `${scope} Commissionerate`}</h2>
          <SimulatedPill />
        </div>
        {now && (
          <p className="mt-2 text-sm text-mute">
            This week ({now.label}): <b className="text-ink">{now.count}</b> {now.count === 1 ? "event" : "events"} counted
            {now.baseline != null && <>, about <b className="text-ink">{now.baseline.toFixed(1)}</b> is usual</>}.{" "}
            {now.surge ? <b style={{ color: HIGH }}>Unusually high.</b> : "Nothing unusual."}
          </p>
        )}
        <div className="mt-4 h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -20 }}>
              <CartesianGrid stroke="rgba(27,29,46,0.08)" vertical={false} />
              <XAxis dataKey="label" tick={{ fill: "#5b5870", fontSize: 11 }} tickLine={false} axisLine={false} interval={2} />
              <YAxis allowDecimals={false} tick={{ fill: "#5b5870", fontSize: 11 }} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{ background: "#ffffff", border: "1px solid rgba(27,29,46,0.12)", borderRadius: 12, fontSize: 12 }}
                labelStyle={{ color: "#1b1d2e" }}
                formatter={(v, name) => [name === "count" ? v : Number(v).toFixed(1), name === "count" ? "Events counted" : "Usual level"]}
              />
              <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                {data.map((p) => (
                  <Cell key={p.week} fill={p.surge ? HIGH : "rgba(61,116,194,0.45)"} />
                ))}
              </Bar>
              <Line dataKey="baseline" stroke="#c0672c" strokeWidth={2} dot={false} connectNulls />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-3 flex flex-wrap gap-4 text-xs text-mute">
          <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-ev-reported/60" /> Events counted (unconfirmed and denied reports left out)</span>
          <span className="flex items-center gap-1.5"><span className="h-0.5 w-4 bg-peach" /> Usual level (weighted average of past weeks, EWMA)</span>
          <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: HIGH }} /> Unusually high: less than a 1-in-{Math.round(1 / CONFIG.pThreshold)} chance by luck (p &lt; {CONFIG.pThreshold})</span>
        </div>
      </Card>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="font-display text-2xl">Official figures</h2>
          <p className="mt-1 text-xs text-mute">
            Copied by hand from published reports, with source and period.{" "}
            {verified ? "Checked against the official source." : "Not yet checked against the official source."}
          </p>
          <table className="mt-4 w-full text-sm">
            <thead className="text-left text-xs text-faint">
              <tr>
                <th className="pb-2 font-normal">Measure</th>
                <th className="pb-2 font-normal">Period</th>
                <th className="pb-2 text-right font-normal">Cases</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink/[0.06]">
              <tr>
                <td className="py-2">{OFFICIAL.telangana.label}</td>
                <td>{OFFICIAL.telangana.from.period}</td>
                <td className="text-right">{OFFICIAL.telangana.from.value.toLocaleString("en-IN")}</td>
              </tr>
              <tr>
                <td className="py-2">{OFFICIAL.telangana.label}</td>
                <td>{OFFICIAL.telangana.to.period}</td>
                <td className="text-right">
                  {OFFICIAL.telangana.to.value.toLocaleString("en-IN")} <span className="text-gold">({OFFICIAL.telangana.change} vs {OFFICIAL.telangana.from.period})</span>
                </td>
              </tr>
              <tr>
                <td className="py-2">{OFFICIAL.cyberabad.label}</td>
                <td>{OFFICIAL.cyberabad.period}</td>
                <td className="text-right">
                  {OFFICIAL.cyberabad.value.toLocaleString("en-IN")} <span className="text-gold">({OFFICIAL.cyberabad.change} vs year before)</span>
                </td>
              </tr>
            </tbody>
          </table>
          <p className="mt-3 text-[11px] text-faint">
            Sources: Telangana three-year crime review via{" "}
            <a href={OFFICIAL.telangana.source} target="_blank" rel="noreferrer" className="underline hover:text-ink">
              newkerala.com
            </a>{" "}
            (28 Aug 2026); {OFFICIAL.cyberabad.source}.
          </p>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-2xl">News vs official</h2>
            <SimulatedPill />
          </div>
          <p className="mt-1 text-xs text-mute">Roughly how many official cases also show up in the news. A big gap is something to look into, not proof of anything.</p>
          <div className="mt-4 grid grid-cols-3 gap-3 text-center">
            <div className="rounded-xl bg-night/40 p-3">
              <div className="font-display text-3xl">{cyb26}</div>
              <div className="text-[11px] text-mute">Events found in the news, Cyberabad, last {WEEKS.length} weeks ({DATA_SOURCE.short})</div>
            </div>
            <div className="rounded-xl bg-night/40 p-3">
              <div className="font-display text-3xl">~{Math.round(officialHalfYear)}</div>
              <div className="text-[11px] text-mute">Official narcotics (NDPS Act) cases in about the same time: half of {OFFICIAL.cyberabad.period}&apos;s {OFFICIAL.cyberabad.value}</div>
            </div>
            <div className="rounded-xl bg-gold/10 p-3 ring-1 ring-gold/20">
              <div className="font-display text-3xl text-gold">{Math.round((cyb26 / officialHalfYear) * 100)}%</div>
              <div className="text-[11px] text-mute">Share of official cases seen in the news (example only)</div>
            </div>
          </div>
          <p className="mt-3 text-[11px] text-faint">
            The ratio uses {DATA_SOURCE.short.toLowerCase()} counts, so it is not a result. It becomes meaningful once real ingestion runs for the same period as the official figure. Week {CURRENT_WEEK + 1} of the demo period.
          </p>
        </Card>
      </div>
    </>
  );
}
