"use client";
import Link from "next/link";
import { Charminar } from "@/components/landmarks";
import { useState, type CSSProperties } from "react";
import { ALERTS, COMMISSIONERATES, CURRENT_WEEK, DATA_SOURCE, EVENTS, STATIONS, WEEKS, countable, coverage, type Alert } from "@/lib/data";
import { useSession } from "@/lib/session";
import { useT } from "@/lib/i18n";
import { Card, LandmarkIcon, StateChip, fmtDate } from "@/components/ui";
import { Icon } from "@/components/icons";

// All figures on this page are computed from the events in lib/data.ts (backend data; labelled by DATA_SOURCE).
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const AREA_COLOR = { Hyderabad: "#a8741f", Cyberabad: "#3d74c2", Warangal: "#2e8558" } as const;

function CircleLink({ href, label, dark }: { href: string; label: string; dark?: boolean }) {
  return (
    <Link
      href={href}
      aria-label={label}
      className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ring-1 transition hover:rotate-45 sm:h-10 sm:w-10 ${dark ? "bg-night text-ink ring-night" : "text-ink ring-ink/15 hover:bg-ink hover:text-night"}`}
    >
      <Icon name="upright" className="h-4 w-4" />
    </Link>
  );
}

function CardHead({ title, href, label }: { title: string; href?: string; label?: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <h2 className="font-axmono text-base uppercase tracking-[-0.02em]">{title}</h2>
      {href && (
        <Link href={href} className="flex items-center gap-1.5 rounded-full px-3.5 py-2 text-xs text-ink ring-1 ring-ink/15 transition hover:bg-ink hover:text-night">
          <Icon name="upright" className="h-3.5 w-3.5" /> {label ?? "View all"}
        </Link>
      )}
    </div>
  );
}

function Delta({ v, light }: { v: number; light?: boolean }) {
  const up = v >= 0;
  return (
    <span className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium ring-1 ${light ? "text-night/80 ring-night/30" : up ? "text-ok ring-ok/30" : "text-rose ring-rose/30"}`}>
      {up ? "▲" : "▼"} {Math.abs(v).toFixed(v % 1 ? 1 : 0)}
    </span>
  );
}

/** Evidence funnel: how many reports survive each stage of the pipeline (last 4 weeks). */
function Funnel({ stages }: { stages: { label: string; value: number; note: string }[] }) {
  const [active, setActive] = useState(2);
  const max = stages[0].value || 1;
  const a = stages[active];
  const prev = stages[active - 1];
  return (
    <div className="relative mt-6">
      <div className="grid grid-cols-5">
        {stages.map((s, i) => {
          const h = Math.max(6, (s.value / max) * 100);
          const on = i === active;
          return (
            <button
              key={s.label}
              onMouseEnter={() => setActive(i)}
              onFocus={() => setActive(i)}
              onClick={() => setActive(i)}
              className={`group relative flex h-72 min-w-0 flex-col border-l border-ink/[0.07] px-2 text-left transition first:border-l-0 sm:px-4 ${on ? "bg-linear-to-b from-ev-reported/10 to-transparent" : ""}`}
            >
              <span className={`text-[10px] leading-tight [overflow-wrap:anywhere] sm:text-xs ${on ? "text-ink" : "text-faint"}`}>{s.label}</span>
              <span className={`mt-1 text-2xl font-semibold tracking-tight tabular-nums sm:text-3xl ${on ? "text-ink" : "text-faint"}`}>{s.value}</span>
              <span className="mt-auto block w-full" style={{ height: `${h * 0.62}%` } as CSSProperties}>
                <span
                  className={`block h-full w-full rounded-t-lg transition-all duration-500 ${on ? "bg-linear-to-b from-ev-reported to-[#2a4fa0]" : "hatch bg-ev-reported/10"}`}
                  style={{ "--hatch": "rgb(61 116 194 / 0.55)" } as CSSProperties}
                />
              </span>
            </button>
          );
        })}
      </div>
      <div className="pointer-events-none absolute left-1/2 top-28 w-[92%] -translate-x-1/2 rounded-[4px] bg-panel px-4 py-2 text-center text-xs shadow-card ring-1 ring-ink/[0.06] sm:top-24 sm:w-auto sm:whitespace-nowrap sm:rounded-full sm:text-sm">
        <span className="font-semibold">{a.value}</span> <span className="text-mute">{a.note}</span>
        {prev && (
          <>
            <span className="mx-2 text-faint">|</span>
            <span className="text-mute">Kept:</span> <span className="font-semibold">{Math.round((a.value / (prev.value || 1)) * 100)}%</span>
            <span className="mx-2 text-faint">|</span>
            <span className="text-mute">Dropped:</span> <span className="font-semibold">−{prev.value - a.value}</span>
          </>
        )}
      </div>
    </div>
  );
}

/** Step-line of weekly counted events with a hatched area underneath. */
function StepChart({ values, labels }: { values: number[]; labels: string[] }) {
  const W = 300;
  const H = 120;
  const max = Math.max(1, ...values);
  const step = W / values.length;
  const y = (v: number) => H - (v / max) * (H - 18);
  let d = `M0 ${y(values[0])}`;
  values.forEach((v, i) => {
    d += ` H${i * step} V${y(v)} H${(i + 1) * step}`;
  });
  const peak = values.indexOf(max);
  return (
    <div className="relative mt-6">
      <span
        className="absolute -translate-x-1/2 rounded-full bg-panel px-2.5 py-1 text-xs font-semibold shadow-card ring-1 ring-ink/[0.06]"
        style={{ left: `${((peak + 0.5) / values.length) * 100}%`, top: -6 }}
      >
        {max}
      </span>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-6 h-36 w-full" preserveAspectRatio="none" aria-label="Weekly counted events">
        <defs>
          <pattern id="step-hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(90)">
            <line x1="0" y1="0" x2="0" y2="5" stroke="#b8484b" strokeOpacity="0.18" strokeWidth="2" />
          </pattern>
        </defs>
        <path d={`${d} V${H} H0 Z`} fill="url(#step-hatch)" />
        <path d={d} fill="none" stroke="#b8484b" strokeWidth="2.5" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      </svg>
      <div className="mt-2 flex justify-between text-[11px] text-faint">
        <span>{labels[0]}</span>
        <span>{labels[labels.length - 1]}</span>
      </div>
    </div>
  );
}

/** Semicircle gauge split into Passport outcomes. */
function Gauge({ parts }: { parts: { v: number; color: string; hatch?: boolean }[] }) {
  const total = parts.reduce((s, p) => s + p.v, 0) || 1;
  const lens = parts.map((p) => (p.v / total) * 100);
  const starts = lens.map((_, i) => lens.slice(0, i).reduce((a, b) => a + b, 0));
  return (
    <svg viewBox="0 0 200 110" className="mx-auto w-full max-w-[260px]" aria-hidden>
      <defs>
        <pattern id="gauge-hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="5" stroke="#8d89a0" strokeWidth="2" />
        </pattern>
      </defs>
      <path d="M22 100 A78 78 0 0 1 178 100" fill="none" stroke="rgb(27 29 46 / 0.06)" strokeWidth="26" strokeLinecap="round" />
      {parts.map((p, i) => (
          <path
            key={i}
            d="M22 100 A78 78 0 0 1 178 100"
            fill="none"
            pathLength={100}
            stroke={p.hatch ? "url(#gauge-hatch)" : p.color}
            strokeWidth="26"
            strokeDasharray={`${Math.max(0, lens[i] - 1)} 100`}
            strokeDashoffset={-starts[i]}
          />
      ))}
    </svg>
  );
}

export default function Dashboard() {
  const s = useSession()!;
  const o = s.officer!;
  const t = useT();
  const hour = new Date().getHours();
  const greet = hour < 12 ? t("morning") : hour < 17 ? t("afternoon") : t("evening");
  const isSho = o.role === "sho";

  // ---- figures ----
  const week = EVENTS.filter((e) => e.week === CURRENT_WEEK);
  const counted = week.filter(countable);
  const avg4 = (n: number) => n / 4;
  const prev4 = EVENTS.filter((e) => e.week < CURRENT_WEEK && e.week >= CURRENT_WEEK - 4 && countable(e)).length;
  const openAlerts = ALERTS.filter((a) => a.week === CURRENT_WEEK && !s.reviews[a.id]);
  const lowData = STATIONS.filter((st) => coverage(st.id).low);
  const attention: Alert[] = isSho ? ALERTS.filter((a) => s.reviews[a.id]?.decision === "approved") : openAlerts;

  const last4 = EVENTS.filter((e) => e.week > CURRENT_WEEK - 4);
  const surgeStations = new Set(ALERTS.filter((a) => a.week > CURRENT_WEEK - 4).map((a) => a.station.id));
  const stages = [
    { label: "Reports collected", value: last4.reduce((n, e) => n + e.report_count, 0), note: "news reports and press notes" },
    { label: "Unique events", value: last4.length, note: "events after merging copies" },
    { label: "Not rumour", value: last4.filter(countable).length, note: "unverified and debunked removed" },
    { label: "Corroborated or official", value: last4.filter((e) => e.evidence_label === "Corroborated" || e.evidence_label === "Officially confirmed").length, note: "2+ origins or police confirmed" },
    { label: "In surge areas", value: last4.filter((e) => countable(e) && surgeStations.has(e.station_id)).length, note: "events behind candidate alerts" },
  ];

  const weekly = WEEKS.slice(-12).map((w) => EVENTS.filter((e) => e.week === w.index && countable(e)).length);

  const byDay = DAYS.map(() => 0);
  last4.filter(countable).forEach((e) => {
    byDay[(new Date(e.incident_date).getUTCDay() + 6) % 7]++;
  });
  const peakDay = byDay.indexOf(Math.max(...byDay));
  const dotScale = Math.max(...byDay) / 6 || 1;
  const prevBlock = EVENTS.filter((e) => e.week <= CURRENT_WEEK - 4 && e.week > CURRENT_WEEK - 8 && countable(e)).length;
  const last4Count = last4.filter(countable).length;

  const strongShare = counted.length ? Math.round((counted.filter((e) => e.independent_origins >= 2 || e.evidence_label === "Officially confirmed").length / counted.length) * 100) : 0;

  const verdicts = {
    ready: openAlerts.filter((a) => a.verdict === "ready").length,
    attention: openAlerts.filter((a) => a.verdict === "attention").length,
    held: openAlerts.filter((a) => a.verdict === "held").length,
  };
  const totalOpen = openAlerts.length || 1;

  const suggestions = [
    ...attention.slice(0, 2).map((a) => {
      const place = a.station.name.replace(" PS", "");
      const text = a.verdict === "held" ? `Why is ${place} held?` : a.verdict === "attention" ? `Why is ${place} flagged?` : `See the evidence for ${place}`;
      return { text, href: `/console/alerts#${a.id}` };
    }),
    { text: "Show low-data areas", href: "/console/map" },
    { text: "Compare with official figures", href: "/console/trends" },
  ];

  const kpis = [
    { label: t("verifiedEvents"), value: counted.length, delta: counted.length - avg4(prev4), note: "vs 4-week average", href: "/console/map" },
    { label: t("awaiting"), value: openAlerts.filter((a) => a.verdict !== "held").length, note: "Passed the Passport", href: "/console/alerts" },
    { label: t("held"), value: verdicts.held, note: "A check failed; never sent", href: "/console/alerts" },
    { label: t("lowData"), value: lowData.length, note: "Quiet means unknown, not safe", href: "/console/map" },
  ];

  return (
    <div className="space-y-4">
      {/* header */}
      <div className="flex flex-wrap items-end justify-between gap-4 px-1 pb-2 pt-2">
        <div>
          <h1 className="font-axmono text-4xl uppercase tracking-[-0.05em] text-[#020b1f] sm:text-5xl">Shift at a glance</h1>
          <p className="mt-2 text-sm text-mute">
            {greet}, {o.name}. Here is what changed in the week of {fmtDate(WEEKS[CURRENT_WEEK].start)}.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="hidden items-center overflow-hidden rounded-full bg-panel text-sm shadow-card ring-1 ring-ink/[0.04] md:flex">
            <span className="flex items-center gap-2 px-4 py-2.5">
              <Icon name="calendar" className="h-4 w-4 text-mute" /> {WEEKS[CURRENT_WEEK].label} – {fmtDate(WEEKS[CURRENT_WEEK].end)}
            </span>
            <span className="bg-night px-4 py-2.5 text-mute">compared to 4-week average</span>
          </div>
          <Link href={isSho ? "/console/map" : "/console/alerts"} className="inline-flex items-center gap-2 rounded-full bg-ink px-5 py-2.5 text-sm font-medium text-night transition hover:bg-gold">
            {isSho ? "Open live map" : "Review alerts"}
          </Link>
        </div>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        {kpis.map((k, i) => {
          const dark = i === 0;
          return (
            <div
              key={k.label}
              className={`relative overflow-hidden rounded-[6px] p-4 shadow-card ring-1 sm:p-6 ${dark ? "siren-bg text-night ring-transparent" : "bg-panel ring-ink/[0.04]"}`}
            >
              {dark && <div className="pointer-events-none absolute -right-10 -top-10 h-40 w-40 rounded-full bg-gold/25 blur-3xl" />}
              <div className="relative flex items-start justify-between gap-3">
                <div className={`text-sm font-medium sm:text-base ${dark ? "text-night/90" : ""}`}>{k.label}</div>
                <CircleLink href={k.href} label={`Open ${k.label}`} dark={dark} />
              </div>
              <div className="relative mt-3 text-4xl font-semibold tracking-[-0.03em] tabular-nums sm:mt-4 sm:text-5xl">{k.value}</div>
              <div className={`relative mt-3 flex flex-wrap items-center gap-2 text-[11px] sm:text-xs ${dark ? "text-night/75" : "text-mute"}`}>
                {k.delta != null && <Delta v={k.delta} light={dark} />}
                {k.note}
              </div>
            </div>
          );
        })}
      </div>

      {/* funnel + areas */}
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
        <Card className="overflow-hidden p-6 pb-0">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="font-axmono text-base uppercase tracking-[-0.02em]">Evidence funnel</h2>
              <p className="mt-1 text-xs text-mute">Last 4 weeks · how many reports survive each stage before anything can alert</p>
            </div>
            <span className="rounded-full bg-peach/10 px-2.5 py-1 text-[11px] font-medium text-peach ring-1 ring-peach/25">{DATA_SOURCE.short}</span>
          </div>
          <Funnel stages={stages} />
          <div className="-mx-6 border-t border-ink/[0.06] bg-linear-to-b from-ev-reported/[0.07] to-transparent px-6 py-4">
            <div className="flex items-center gap-2 text-sm text-mute">
              <Icon name="sparkle" className="h-4 w-4 text-ev-reported" /> What would you like to look at next?
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {suggestions.map((x) => (
                <Link key={x.text} href={x.href} className="rounded-full bg-panel px-3.5 py-2 text-sm shadow-card ring-1 ring-ink/[0.05] transition hover:-translate-y-0.5 hover:ring-gold/40">
                  {x.text}
                </Link>
              ))}
            </div>
          </div>
        </Card>

        <Card className="p-6">
          <div className="font-axmono text-base uppercase tracking-[-0.02em]">This week by area</div>
          <div className="mt-6 text-6xl font-semibold tracking-[-0.04em] tabular-nums">{counted.length}</div>
          <div className="mt-1 text-xs text-mute">counted narcotics events</div>
          <div className="mt-6 space-y-6 border-t border-ink/[0.07] pt-6">
            {COMMISSIONERATES.map((c) => {
              const n = counted.filter((e) => e.commissionerate === c.id).length;
              const share = counted.length ? (n / counted.length) * 100 : 0;
              return (
                <div key={c.id}>
                  <div className="flex items-center justify-between text-sm">
                    <span className="flex items-center gap-2 text-mute">
                      <LandmarkIcon c={c.id} className="h-5 w-5 text-ink/70" /> {c.id}
                    </span>
                    <span className="font-semibold tabular-nums">{n}</span>
                  </div>
                  <div className="mt-2 h-4 overflow-hidden rounded-full bg-ink/[0.05]">
                    <div className="hatch h-full rounded-full transition-all duration-700" style={{ width: `${Math.max(4, share)}%`, "--hatch": AREA_COLOR[c.id], backgroundColor: `${AREA_COLOR[c.id]}33` } as CSSProperties} />
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      {/* trend + activity + insight */}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)_300px]">
        <Card className="p-6">
          <CardHead title="Weekly trend" href="/console/trends" label="Trends" />
          <StepChart values={weekly} labels={WEEKS.slice(-12).map((w) => w.label)} />
        </Card>

        <Card className="p-6">
          <CardHead title="Activity by day" />
          <div className="mt-6 flex flex-wrap items-end justify-between gap-6">
            <div>
              <div className="text-6xl font-semibold tracking-[-0.04em] tabular-nums">{last4Count}</div>
              <div className="mt-1 text-xs text-mute">counted events, last 4 weeks</div>
            </div>
            <div className="relative">
              <span className="absolute -top-9 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-panel px-3 py-1 text-xs shadow-card ring-1 ring-ink/[0.06]">
                <span className="text-mute">Peak:</span> <span className="font-semibold">{DAYS[peakDay]}</span>
              </span>
              <div className="flex items-end gap-2">
                {byDay.map((n, i) => {
                  const dots = Math.max(1, Math.round(n / dotScale));
                  return (
                    <div key={i} className="flex flex-col items-center gap-1" title={`${DAYS[i]}: ${n}`}>
                      <div className="flex flex-col-reverse gap-1">
                        {Array.from({ length: dots }, (_, j) => (
                          <span key={j} className={`h-3 w-3 rounded-full ${i === peakDay ? "bg-ok" : "bg-ok/35"}`} />
                        ))}
                      </div>
                      <span className="text-[10px] text-faint">{DAYS[i][0]}</span>
                    </div>
                  );
                })}
              </div>
            </div>
            <div className="text-right">
              <div className="text-xs text-mute">vs previous 4 weeks</div>
              <div className="mt-1 text-2xl font-semibold tabular-nums">
                {last4Count - prevBlock >= 0 ? "+" : "−"}
                {Math.abs(last4Count - prevBlock)}
              </div>
            </div>
          </div>
        </Card>

        <div className="relative isolate overflow-hidden rounded-[6px] p-6 text-white shadow-card md:col-span-2 xl:col-span-1">
          <div className="siren-bg absolute inset-0 -z-10" />
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1.5 text-xs ring-1 ring-white/30 backdrop-blur">
            <Icon name="sparkle" className="h-3.5 w-3.5" /> Insight
          </span>
          <div className="mt-10 text-7xl font-semibold tracking-[-0.05em] tabular-nums">{strongShare}%</div>
          <p className="mt-2 max-w-[16rem] text-sm text-white/85">of this week&apos;s counted events have two or more independent origins or police confirmation.</p>
        </div>
      </div>

      {/* attention + passport + map */}
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_300px]">
        <Card className="p-6">
          <CardHead title={t("needsAttention")} href="/console/alerts" />
          <ul className="mt-5 space-y-1">
            {attention.slice(0, 5).map((a) => (
              <li key={a.id}>
                <Link href={`/console/alerts#${a.id}`} className="flex items-center gap-4 rounded-[4px] px-2 py-3 transition hover:bg-night">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-gold/10 text-gold">
                    <LandmarkIcon c={a.station.commissionerate} className="h-5 w-5" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-medium">{a.station.name}</div>
                    <div className="truncate text-xs text-mute">
                      {a.station.commissionerate} · <span className="text-ink">{a.observed} events</span> vs ~{a.expected.toFixed(1)} expected · week of {WEEKS[a.week].label}
                    </div>
                  </div>
                  <StateChip a={a} review={s.reviews[a.id]} />
                </Link>
              </li>
            ))}
            {attention.length === 0 && <li className="px-2 py-8 text-sm text-mute">{isSho ? "No approved alerts for your zones yet." : "Nothing waiting. Every alert has a decision."}</li>}
          </ul>
          {isSho && <p className="mt-2 px-2 text-xs text-faint">Station officers see alerts only after an analyst approves them.</p>}
        </Card>

        <Card className="p-6">
          <CardHead title="Passport outcomes" />
          {isSho ? (
            <p className="mt-6 text-sm text-mute">Passport checks run before alerts reach stations. Open an approved alert to see its Passport.</p>
          ) : (
            <>
              <div className="relative mt-6">
                <Gauge
                  parts={[
                    { v: verdicts.ready, color: "#2e8558" },
                    { v: verdicts.attention, color: "#c0672c" },
                    { v: verdicts.held, color: "", hatch: true },
                  ]}
                />
                <div className="absolute inset-x-0 bottom-0 text-center">
                  <div className="text-5xl font-semibold tracking-[-0.04em] tabular-nums">{Math.round((verdicts.ready / totalOpen) * 100)}%</div>
                  <div className="text-xs text-mute">passed every check</div>
                </div>
              </div>
              <div className="mt-6 flex flex-wrap justify-center gap-4 text-xs text-mute">
                <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full bg-ok" /> Ready ({verdicts.ready})</span>
                <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full bg-peach" /> Flagged ({verdicts.attention})</span>
                <span className="flex items-center gap-1.5"><span className="hatch h-3 w-3 rounded-full" style={{ "--hatch": "#8d89a0" } as CSSProperties} /> Held ({verdicts.held})</span>
              </div>
            </>
          )}
        </Card>

        <Link href="/console/map" className="on-photo group relative isolate flex min-h-64 flex-col justify-between overflow-hidden rounded-[6px] siren-bg p-6 shadow-card">
          <Charminar className="absolute -right-4 bottom-0 -z-10 h-[85%] text-ink/15 transition duration-700 group-hover:-translate-y-1 group-hover:text-gold/40" fill="none" stroke="currentColor" strokeWidth={0.6} windows="none" hole="none" />
          <div className="font-axmono text-base uppercase tracking-[-0.02em]">Live map</div>
          <div>
            <div className="text-6xl font-semibold tracking-[-0.04em] tabular-nums">{last4.length}</div>
            <div className="mt-1 text-sm text-ink/75">events on the map, last 4 weeks</div>
            <span className="mt-4 inline-flex items-center gap-2 rounded-full bg-ink px-4 py-2 text-sm font-medium text-night">
              Open map <Icon name="upright" className="h-4 w-4 transition group-hover:rotate-45" />
            </span>
          </div>
        </Link>
      </div>
    </div>
  );
}
