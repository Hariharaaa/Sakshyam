"use client";
import Link from "next/link";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ALERTS, COMMISSIONERATES, CURRENT_WEEK, STATIONS, WEEKS, seriesForCommissionerate, seriesForStation, type Alert, type WeekPoint } from "@/lib/data";
import { useSession } from "@/lib/session";
import { Card, PageHeader, SimulatedPill, StateChip } from "@/components/ui";
import { Icon } from "@/components/icons";

// Heat colours for counted events (0 = empty), surge glow, and Passport verdict colours.
const HEAT = ["#fff4cc", "#fde68a", "#fbbf24", "#f59e0b", "#ea580c", "#c2410c", "#991b1b"];
const heat = (count: number, max: number) => (count <= 0 ? null : HEAT[Math.min(HEAT.length - 1, Math.round((count / Math.max(1, max)) * (HEAT.length - 1)))]);
const VERDICT = { ready: { c: "#2e8558", t: "Ready for review" }, attention: { c: "#d97706", t: "Needs attention" }, held: { c: "#c0453f", t: "Held by Passport" } } as const;
const AREA = { Hyderabad: "#6b4fbb", Cyberabad: "#0e8a8c", Warangal: "#d4673a" } as Record<string, string>;
const SPEEDS = [{ l: "0.5×", ms: 1200 }, { l: "1×", ms: 700 }, { l: "2×", ms: 350 }];

type Row = { id: string; name: string; comm: string; series: WeekPoint[]; all?: boolean };
type Pick = { row: Row; week: number } | null;

export default function ReplayPage() {
  const s = useSession()!;
  const rows: Row[] = useMemo(
    () =>
      COMMISSIONERATES.flatMap((c) => [
        { id: `${c.id.toLowerCase()}-all`, name: "All stations", comm: c.id, series: seriesForCommissionerate(c.id), all: true },
        ...STATIONS.filter((st) => st.commissionerate === c.id).map((st) => ({ id: st.id, name: st.name, comm: c.id, series: seriesForStation(st.id) })),
      ]),
    [],
  );
  const firstData = useMemo(() => {
    const w = Math.min(...rows.flatMap((r) => r.series.filter((p) => p.count > 0).map((p) => p.week)));
    return Number.isFinite(w) ? Math.max(0, w - 1) : 0;
  }, [rows]);
  const startCol = Math.max(0, firstData - 1);
  const gridRef = useRef<HTMLDivElement>(null);
  const alertAt = useMemo(() => {
    const m = new Map<string, Alert>();
    ALERTS.forEach((a) => m.set(`${a.station.id}|${a.week}`, a));
    return m;
  }, []);

  const [week, setWeek] = useState(firstData);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [hover, setHover] = useState<Pick>(null);
  const [pick, setPick] = useState<Pick>(null);

  const running = playing && week < CURRENT_WEEK;
  useEffect(() => {
    if (!running) return;
    const id = setTimeout(() => setWeek((w) => w + 1), SPEEDS[speed].ms);
    return () => clearTimeout(id);
  }, [running, week, speed]);

  useEffect(() => {
    const box = gridRef.current;
    const cell = box?.querySelector<HTMLElement>(`[data-week="${week}"]`);
    if (!box || !cell) return;
    const left = cell.offsetLeft - box.clientWidth / 2;
    box.scrollTo({ left: Math.max(0, left), behavior: "smooth" });
  }, [week]);

  const togglePlay = useCallback(() => {
    if (week >= CURRENT_WEEK) setWeek(firstData);
    setPlaying((p) => !(p && week < CURRENT_WEEK));
  }, [week, firstData]);
  const nextAlertWeek = useMemo(() => ALERTS.map((a) => a.week).filter((w) => w > week).sort((a, b) => a - b)[0], [week]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT") return;
      if (e.key === "ArrowRight") { setPlaying(false); setWeek((w) => Math.min(CURRENT_WEEK, w + 1)); }
      else if (e.key === "ArrowLeft") { setPlaying(false); setWeek((w) => Math.max(startCol, w - 1)); }
      else if (e.key === " ") { e.preventDefault(); togglePlay(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [togglePlay, startCol]);

  const stationMax = Math.max(1, ...rows.filter((r) => !r.all).flatMap((r) => r.series.map((p) => p.count)));
  const commMax = Math.max(1, ...rows.filter((r) => r.all).flatMap((r) => r.series.map((p) => p.count)));
  const fired = ALERTS.filter((a) => a.week <= week).sort((a, b) => b.week - a.week || a.p - b.p);
  const byVerdict = (v: keyof typeof VERDICT) => fired.filter((a) => a.verdict === v).length;
  const thisWeek = rows.filter((r) => r.all).reduce((n, r) => n + (r.series[week]?.count ?? 0), 0);
  const surgesNow = rows.filter((r) => r.series[week]?.surge).length;
  const info = hover ?? pick;
  const infoPoint = info ? info.row.series[info.week] : null;
  const infoAlert = info ? alertAt.get(`${info.row.id}|${info.week}`) : undefined;

  return (
    <>
      <PageHeader
        title="Replay"
        sub="Plays past weeks one at a time and shows when Sakshyam would have raised each candidate alert, and what the Passport did with it. Lead time against official reviews is measured only once verified history is loaded."
        right={<SimulatedPill />}
      />

      {/* live counters */}
      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-5">
        {[
          { l: "Week", v: WEEKS[week].label, c: "#1b1d2e" },
          { l: "Counted events this week", v: thisWeek, c: "#ea580c" },
          { l: "Surge cells this week", v: surgesNow, c: "#c2410c" },
          { l: "Alerts so far", v: fired.length, c: "#2f62d0" },
          { l: "Held by Passport", v: byVerdict("held"), c: VERDICT.held.c },
        ].map((x) => (
          <Card key={x.l} className="p-3">
            <div className="text-[11px] uppercase tracking-wide text-faint">{x.l}</div>
            <div className="mt-1 font-display text-2xl tabular-nums" style={{ color: x.c }}>{x.v}</div>
          </Card>
        ))}
      </div>

      <Card className="p-5">
        {/* controls */}
        <div className="flex flex-wrap items-center gap-3">
          <button onClick={() => { setPlaying(false); setWeek((w) => Math.max(startCol, w - 1)); }} className="flex h-9 w-9 items-center justify-center rounded-full ring-1 ring-ink/15 hover:bg-ink/5" aria-label="Previous week">
            <Icon name="arrow" className="h-4 w-4 rotate-180" />
          </button>
          <button onClick={togglePlay} className="flex h-12 w-12 items-center justify-center rounded-full bg-gradient-to-br from-[#f59e0b] to-[#c2410c] text-white shadow-md transition hover:scale-105" aria-label={running ? "Pause" : "Play"}>
            <Icon name={running ? "pause" : "play"} />
          </button>
          <button onClick={() => { setPlaying(false); setWeek((w) => Math.min(CURRENT_WEEK, w + 1)); }} className="flex h-9 w-9 items-center justify-center rounded-full ring-1 ring-ink/15 hover:bg-ink/5" aria-label="Next week">
            <Icon name="arrow" className="h-4 w-4" />
          </button>
          <div className="flex overflow-hidden rounded-full text-xs ring-1 ring-ink/15" role="radiogroup" aria-label="Speed">
            {SPEEDS.map((sp, i) => (
              <button key={sp.l} role="radio" aria-checked={speed === i} onClick={() => setSpeed(i)} className={`px-2.5 py-1.5 ${speed === i ? "bg-[#f59e0b] text-white" : "text-mute hover:text-ink"}`}>
                {sp.l}
              </button>
            ))}
          </div>
          <button
            disabled={nextAlertWeek === undefined}
            onClick={() => { setPlaying(false); if (nextAlertWeek !== undefined) setWeek(nextAlertWeek); }}
            className="rounded-full px-3 py-1.5 text-xs text-white transition disabled:opacity-40"
            style={{ background: "#2f62d0" }}
          >
            Jump to next alert
          </button>
          <span className="text-[11px] text-faint">Keys: ← → step · Space play/pause</span>
        </div>

        <div className="mt-4">
          <input type="range" min={startCol} max={CURRENT_WEEK} value={week} onChange={(e) => { setPlaying(false); setWeek(+e.target.value); }} className="w-full accent-[#ea580c]" aria-label="Week" />
          <div className="relative mt-1 h-2">
            {ALERTS.map((a) => (
              <span key={a.id} title={`${a.station.name}: ${VERDICT[a.verdict].t}`} className="absolute top-0 h-2 w-2 -translate-x-1/2 rounded-full" style={{ left: `${((a.week - startCol) / Math.max(1, CURRENT_WEEK - startCol)) * 100}%`, background: VERDICT[a.verdict].c }} />
            ))}
          </div>
          <div className="flex justify-between text-[11px] text-faint">
            <span>{WEEKS[startCol].label}</span>
            <span className="font-medium text-ink">Week of {WEEKS[week].label}</span>
            <span>{WEEKS[CURRENT_WEEK].label}</span>
          </div>
        </div>

        <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_280px]">
          {/* heat-map */}
          <div ref={gridRef} className="overflow-x-auto" onMouseLeave={() => setHover(null)}>
            <table className="w-full border-separate border-spacing-[3px] text-[10px]">
              <tbody>
                <tr>
                  <td />
                  {WEEKS.slice(startCol).map((w) => (
                    <td key={w.index} className={`whitespace-nowrap px-0.5 text-center text-[9px] ${w.index === week ? "font-semibold text-ink" : "text-faint"}`}>
                      {w.index % 2 === startCol % 2 || w.index === week ? w.label : ""}
                    </td>
                  ))}
                </tr>
                {COMMISSIONERATES.map((c) => (
                  <Fragment key={c.id}>
                    <tr>
                      <td colSpan={CURRENT_WEEK - startCol + 2} className="pt-3">
                        <span className="inline-flex items-center gap-2 font-display text-lg" style={{ color: AREA[c.id] }}>
                          <span className="h-2.5 w-2.5 rounded-full" style={{ background: AREA[c.id] }} /> {c.id}
                        </span>
                      </td>
                    </tr>
                    {rows.filter((r) => r.comm === c.id).map((r) => (
                      <tr key={r.id}>
                        <td className={`whitespace-nowrap pr-3 ${r.all ? "font-medium text-ink" : "text-mute"}`}>{r.name}</td>
                        {r.series.slice(startCol).map((p) => {
                          const visible = p.week <= week;
                          const bg = visible ? heat(p.count, r.all ? commMax : stationMax) : null;
                          const al = visible ? alertAt.get(`${r.id}|${p.week}`) : undefined;
                          const isPick = pick?.row.id === r.id && pick.week === p.week;
                          return (
                            <td
                              key={p.week}
                              data-week={r.all ? p.week : undefined}
                              onMouseEnter={() => setHover({ row: r, week: p.week })}
                              onClick={() => setPick(isPick ? null : { row: r, week: p.week })}
                              className={`relative h-6 min-w-6 cursor-pointer rounded text-center align-middle tabular-nums transition ${p.week === week ? "outline outline-2 outline-[#1b1d2e]/50" : ""} ${isPick ? "scale-110" : ""}`}
                              style={{
                                background: bg ?? (visible ? "rgba(27,29,46,0.05)" : "rgba(27,29,46,0.025)"),
                                boxShadow: visible && p.surge ? "0 0 0 2px #c2410c, 0 0 10px 2px rgba(234,88,12,0.55)" : undefined,
                                color: p.count / Math.max(1, r.all ? commMax : stationMax) > 0.5 ? "white" : "#5b4a1f",
                              }}
                            >
                              {visible && p.count > 0 ? p.count : ""}
                              {al && <span className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full ring-2 ring-white" style={{ background: VERDICT[al.verdict].c }} />}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>

          {/* detail panel */}
          <div className="rounded-xl bg-night/40 p-4 text-sm ring-1 ring-ink/[0.06]">
            {info && infoPoint ? (
              <>
                <div className="text-[11px] uppercase tracking-wide" style={{ color: AREA[info.row.comm] }}>{info.row.comm}</div>
                <div className="font-display text-xl">{info.row.name}</div>
                <div className="text-xs text-faint">Week of {WEEKS[info.week].label}{pick && !hover ? " · pinned" : ""}</div>
                <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
                  <dt className="text-mute">Counted events</dt><dd className="text-right font-medium tabular-nums">{infoPoint.count}</dd>
                  <dt className="text-mute">Normal level</dt><dd className="text-right tabular-nums">{infoPoint.baseline == null ? "building" : `~${infoPoint.baseline.toFixed(1)}`}</dd>
                  <dt className="text-mute">Poisson p</dt><dd className="text-right tabular-nums">{infoPoint.p == null ? "—" : infoPoint.p < 0.001 ? infoPoint.p.toExponential(1) : infoPoint.p.toFixed(3)}</dd>
                  <dt className="text-mute">Surge test</dt><dd className="text-right font-medium" style={{ color: infoPoint.surge ? "#c2410c" : "#2e8558" }}>{infoPoint.surge ? "Fired" : "No"}</dd>
                </dl>
                {infoAlert ? (
                  <div className="mt-3 rounded-lg p-3 text-xs ring-1" style={{ background: `${VERDICT[infoAlert.verdict].c}14`, borderColor: VERDICT[infoAlert.verdict].c }}>
                    <div className="font-medium" style={{ color: VERDICT[infoAlert.verdict].c }}>Alert: {VERDICT[infoAlert.verdict].t}</div>
                    <div className="mt-1 text-mute">{infoAlert.observed} events vs ~{infoAlert.expected.toFixed(1)} expected</div>
                    <Link href="/console/alerts" className="mt-2 inline-block underline">Open its Passport</Link>
                  </div>
                ) : (
                  <p className="mt-3 text-xs text-faint">No alert for this cell.</p>
                )}
              </>
            ) : (
              <p className="text-xs text-mute">Hover over a cell to see its numbers; click to pin it.</p>
            )}
          </div>
        </div>

        {/* legend */}
        <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] text-mute">
          <span className="flex items-center gap-1">
            Counted events
            {HEAT.map((h) => <span key={h} className="h-3 w-4 rounded-sm" style={{ background: h }} />)}
            more
          </span>
          <span className="flex items-center gap-1.5"><span className="h-3 w-4 rounded-sm" style={{ boxShadow: "0 0 0 2px #c2410c, 0 0 6px 1px rgba(234,88,12,0.55)" }} /> surge test fired</span>
          {(Object.keys(VERDICT) as (keyof typeof VERDICT)[]).map((v) => (
            <span key={v} className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: VERDICT[v].c }} /> {VERDICT[v].t}</span>
          ))}
        </div>
      </Card>

      <Card className="mt-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-2xl">Alerts raised so far ({fired.length})</h2>
          <div className="flex gap-2 text-xs">
            {(Object.keys(VERDICT) as (keyof typeof VERDICT)[]).map((v) => (
              <span key={v} className="rounded-full px-2.5 py-1 text-white" style={{ background: VERDICT[v].c }}>{byVerdict(v)} {VERDICT[v].t.toLowerCase()}</span>
            ))}
          </div>
        </div>
        <ul className="mt-3 space-y-2">
          {fired.map((a) => (
            <li key={a.id}>
              <button
                onClick={() => { setPlaying(false); setWeek(a.week); setPick({ row: rows.find((r) => r.id === a.station.id) ?? rows[0], week: a.week }); }}
                className="flex w-full flex-wrap items-center justify-between gap-2 rounded-lg border-l-4 bg-night/30 px-3 py-2.5 text-left text-sm transition hover:bg-night/50"
                style={{ borderColor: VERDICT[a.verdict].c }}
              >
                <span>
                  <span className="font-medium">{a.station.name}</span> · week of {WEEKS[a.week].label} · {a.observed} vs ~{a.expected.toFixed(1)}
                </span>
                <StateChip a={a} review={s.reviews[a.id]} />
              </button>
            </li>
          ))}
          {fired.length === 0 && <li className="py-3 text-sm text-mute">No alerts yet at this point in the replay. Press play or “Jump to next alert”.</li>}
        </ul>
      </Card>
    </>
  );
}
