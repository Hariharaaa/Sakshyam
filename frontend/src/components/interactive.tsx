"use client";
// Interactive landing pieces. All numbers shown are either simulated (labelled) or computed
// live from the same Poisson maths the pipeline uses (lib/stats.ts).
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { poissonTail } from "@/lib/stats";
import { useInView } from "./motion";
import { Icon } from "./icons";

const reduced = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** 3D tilt toward the pointer. */
export function Tilt({ children, className = "" }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div
      ref={ref}
      className={`transition-transform duration-300 ease-out [transform-style:preserve-3d] ${className}`}
      onPointerMove={(e) => {
        if (e.pointerType !== "mouse" || reduced()) return;
        const r = e.currentTarget.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        e.currentTarget.style.transform = `perspective(900px) rotateX(${(-y * 8).toFixed(2)}deg) rotateY(${(x * 10).toFixed(2)}deg) translateY(-4px)`;
      }}
      onPointerLeave={(e) => (e.currentTarget.style.transform = "")}
    >
      {children}
    </div>
  );
}

const pmf = (k: number, l: number) => {
  let v = Math.exp(-l);
  for (let i = 1; i <= k; i++) v *= l / i;
  return v;
};
const fmtP = (p: number) => (p < 0.0001 ? "< 0.0001" : p.toFixed(p < 0.01 ? 4 : 3));

function Slider({ label, value, min, max, step, onChange, hint }: { label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void; hint: string }) {
  return (
    <label className="block">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-sm font-medium">{label}</span>
        <span className="font-display text-3xl tabular-nums">{value}</span>
      </div>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(+e.target.value)} className="mt-2 w-full accent-[#a8741f]" />
      <div className="mt-1 text-xs text-faint">{hint}</div>
    </label>
  );
}

/** Live surge test: the same EWMA/Poisson decision the pipeline makes, with break-the-alert. */
export function SurgeLab() {
  const [lambda, setLambda] = useState(2);
  const [obs, setObs] = useState(7);
  const [top, setTop] = useState(2);
  const topN = Math.min(top, obs);
  const p = poissonTail(obs, lambda);
  const alert = p < 0.01;
  const pBreak = poissonTail(obs - topN, lambda);
  const holds = alert && pBreak >= 0.01;
  const K = 16;
  const bars = Array.from({ length: K }, (_, k) => pmf(k, lambda));
  const maxBar = Math.max(...bars);

  const presets: [string, number, number, number][] = [
    ["Normal week", 2, 3, 1],
    ["Surge (7 vs 2)", 2, 7, 0],
    ["Rests on one outlet", 2, 7, 2],
  ];

  return (
    <div className="mt-14 grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="rounded-3xl bg-panel p-7 shadow-card ring-1 ring-ink/[0.05] sm:p-8">
        <div className="flex flex-wrap gap-2">
          {presets.map(([name, l, o, t]) => (
            <button
              key={name}
              onClick={() => {
                setLambda(l);
                setObs(o);
                setTop(t);
              }}
              className={`rounded-full px-3.5 py-1.5 text-xs ring-1 transition ${lambda === l && obs === o && top === t ? "bg-ink text-night ring-ink" : "text-mute ring-ink/15 hover:text-ink"}`}
            >
              {name}
            </button>
          ))}
        </div>
        <div className="mt-8 space-y-7">
          <Slider label="Normal level (per week)" value={lambda} min={0.5} max={6} step={0.5} onChange={setLambda} hint="What the moving average (EWMA) expects for this area" />
          <Slider label="Counted events this week" value={obs} min={0} max={15} step={1} onChange={setObs} hint="Unverified and debunked reports never count" />
          <Slider label="Events from the biggest outlet" value={topN} min={0} max={obs} step={1} onChange={setTop} hint="Break-the-alert removes these and tests again" />
        </div>
      </div>

      <div className="rounded-3xl bg-panel p-7 shadow-card ring-1 ring-ink/[0.05] sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="font-mono text-[11px] uppercase tracking-[0.18em] text-mute">P(X ≥ {obs} | λ = {lambda})</div>
            <div className="mt-1 font-display text-5xl tabular-nums sm:text-6xl">{fmtP(p)}</div>
          </div>
          <span className={`rounded-full px-3 py-1.5 text-sm ring-1 transition ${alert ? (holds ? "bg-peach/10 text-peach ring-peach/30" : "bg-rose/10 text-rose ring-rose/30") : "bg-ok/10 text-ok ring-ok/30"}`}>
            {!alert ? "Normal variation" : holds ? "Candidate held by Passport" : "Candidate alert → Passport"}
          </span>
        </div>

        {/* distribution: probability of each weekly count, tail at or above this week shaded */}
        <div className="mt-8 flex h-40 items-end gap-1" aria-label="Poisson distribution">
          {bars.map((b, k) => (
            <div key={k} className="flex flex-1 flex-col items-center gap-1">
              <div
                className={`w-full rounded-t-md transition-all duration-500 ${k >= obs ? (alert ? "bg-rose/70" : "bg-gold/60") : "hatch bg-ink/[0.04]"}`}
                style={{ height: `${Math.max(2, (b / maxBar) * 130)}px`, "--hatch": "rgb(27 29 46 / 0.18)" } as CSSProperties}
              />
              <span className={`text-[10px] tabular-nums ${k === obs ? "font-semibold text-ink" : "text-faint"}`}>{k}</span>
            </div>
          ))}
        </div>
        <div className="mt-2 text-xs text-faint">How often each weekly count happens by chance. Shaded: this week or more.</div>

        <div className="mt-6 flex flex-wrap gap-1.5" aria-label="This week's events">
          {Array.from({ length: obs }, (_, i) => (
            <span key={i} className={`h-4 w-4 rounded-full transition ${i < topN ? "bg-rose" : "bg-ev-reported/70"}`} title={i < topN ? "biggest outlet" : "other origins"} />
          ))}
          {obs === 0 && <span className="text-xs text-faint">No events this week</span>}
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          <div className="rounded-2xl bg-night p-4">
            <div className="text-xs text-mute">Without the biggest outlet</div>
            <div className="mt-1 text-sm">
              {obs - topN} events · p = <span className="font-semibold tabular-nums">{fmtP(pBreak)}</span>
            </div>
          </div>
          <div className={`rounded-2xl p-4 ${!alert ? "bg-night" : holds ? "bg-peach/10" : "bg-ok/10"}`}>
            <div className="text-xs text-mute">Break-the-alert</div>
            <div className="mt-1 flex items-center gap-1.5 text-sm font-medium">
              {!alert ? (
                "Not needed"
              ) : holds ? (
                <>
                  <Icon name="x" className="h-4 w-4 text-rose" /> Collapses: rests on one story
                </>
              ) : (
                <>
                  <Icon name="check" className="h-4 w-4 text-ok" /> Survives: still unusual
                </>
              )}
            </div>
          </div>
        </div>
        <p className="mt-4 text-[11px] text-faint">Live calculation with the threshold p &lt; 0.01. Numbers are what you set, not real data.</p>
      </div>
    </div>
  );
}

// Worked example from the design: 5 articles → 1 event with 3 independent origins.
const REPORTS = [
  { outlet: "Demo Wire Service", title: "20 kg ganja seized near Gachibowli", origin: "A", type: "Wire story" },
  { outlet: "Sample Daily", title: "20 kg ganja seized near Gachibowli", origin: "A", type: "Copy of wire" },
  { outlet: "Mock Metro Post", title: "20 kg ganja seized near Gachibowli", origin: "A", type: "Copy of wire" },
  { outlet: "Placeholder Herald", title: "Ganja consignment caught in Gachibowli raid", origin: "B", type: "Own reporting" },
  { outlet: "Police press note", title: "Cyberabad police: 20 kg dry ganja seized", origin: "C", type: "Official" },
];
const ORIGIN_COLOR: Record<string, string> = { A: "#3d74c2", B: "#2e8558", C: "#a8741f" };

/** Five reports collapse into one event card, showing how copies are counted once. */
export function MergeDemo() {
  const [merged, setMerged] = useState(false);
  const [ref, inView] = useInView<HTMLDivElement>();
  useEffect(() => {
    if (!inView || reduced()) return;
    const id = setTimeout(() => setMerged(true), 1600);
    return () => clearTimeout(id);
  }, [inView]);

  return (
    <div ref={ref} className="mt-14 grid gap-8 lg:grid-cols-[minmax(0,1fr)_320px] lg:items-center">
      <div className="relative h-[430px]">
        {REPORTS.map((r, i) => (
          <div
            key={r.outlet}
            className="absolute inset-x-0 mx-auto max-w-xl rounded-2xl bg-panel p-4 shadow-card ring-1 ring-ink/[0.05] transition-all duration-700 ease-[cubic-bezier(0.2,0.75,0.15,1)]"
            style={{
              top: merged ? 120 + i * 7 : i * 84,
              transform: merged ? `scale(${1 - (REPORTS.length - 1 - i) * 0.025}) rotate(${(i - 2) * 1.2}deg)` : "none",
              transitionDelay: `${merged ? (REPORTS.length - i) * 60 : i * 60}ms`,
              zIndex: i,
            }}
          >
            <div className="flex items-center justify-between gap-3">
              <span className="flex items-center gap-2 text-xs text-mute">
                <span className="h-2 w-2 rounded-full" style={{ background: ORIGIN_COLOR[r.origin] }} />
                {r.outlet} · {r.type}
              </span>
              <span className="font-mono text-[10px] text-faint">origin {r.origin}</span>
            </div>
            <div className="mt-1.5 truncate text-sm font-medium">{r.title}</div>
          </div>
        ))}
        <div
          className={`absolute inset-x-0 bottom-2 mx-auto max-w-xl rounded-2xl bg-ink p-5 text-night shadow-card transition-all duration-700 ${merged ? "translate-y-0 opacity-100" : "pointer-events-none translate-y-6 opacity-0"}`}
          style={{ transitionDelay: merged ? "450ms" : "0ms", zIndex: 10 }}
        >
          <div className="flex items-center justify-between gap-3">
            <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-night/60">1 event</span>
            <span className="rounded-full bg-ok/20 px-2.5 py-0.5 text-xs text-[#7fcb9f]">Corroborated</span>
          </div>
          <div className="mt-2 text-lg font-medium">20 kg ganja seized near Gachibowli</div>
          <div className="mt-3 flex flex-wrap gap-4 text-sm text-night/80">
            <span>
              <b className="text-night">5</b> reports
            </span>
            <span>
              <b className="text-night">3</b> independent origins
            </span>
            <span className="flex items-center gap-1">
              {Object.values(ORIGIN_COLOR).map((c) => (
                <span key={c} className="h-2.5 w-2.5 rounded-full" style={{ background: c }} />
              ))}
            </span>
          </div>
        </div>
      </div>

      <div>
        <p className="text-base leading-relaxed text-mute">
          Two reports become one event only when the text means the same thing, the crime type matches, the dates are within 48 hours and the places are within 2 km. Then copies of the same wire story are counted as a single origin.
        </p>
        <button
          onClick={() => setMerged((m) => !m)}
          data-magnetic
          className="mt-6 inline-flex items-center gap-2 rounded-full bg-ink px-6 py-3 text-sm font-medium text-night hover:bg-gold"
        >
          {merged ? "Show the 5 reports" : "Merge duplicates"}
          <Icon name="arrow" className="h-4 w-4" />
        </button>
        <p className="mt-3 text-[11px] text-faint">Worked example from the design; outlets are fictional.</p>
      </div>
    </div>
  );
}
