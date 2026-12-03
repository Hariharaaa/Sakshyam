"use client";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { SmoothScroll } from "@/components/landing-motion";
import { ConsoleLink, SirenBlobs, SkyHero } from "@/components/sky-hero";
import { MergeDemo, SurgeLab, Tilt } from "@/components/interactive";
import { Logo } from "@/components/landmarks";
import { EVIDENCE_COLOR, Eyebrow, LandmarkIcon } from "@/components/ui";
import { Icon, type IconName } from "@/components/icons";
import { CountUp, InView, Reveal, Words } from "@/components/motion";
import { useT } from "@/lib/i18n";
import { COMMISSIONERATES, DATA_SOURCE, EVENTS, STATIONS } from "@/lib/data";

const STEPS = [
  ["Collect", "News RSS, Google News searches, police press notes and GDELT history, every 15 minutes.", "RSS · GDELT · press notes"],
  ["Extract", "An LLM fills a fixed schema: what, where, when, type. Names are stripped; sensitive cases dropped.", "LLM → JSON schema"],
  ["Locate", "Gazetteer of localities and police stations, precision labelled, H3 cell assigned.", "OSM gazetteer · H3 r8"],
  ["Merge", "Ten copies of one story become one event, with its independent origins counted.", "Embeddings · 48 h · 2 km"],
  ["Detect", "Weekly counts against a moving baseline; a Poisson test flags unusual jumps.", "EWMA + Poisson · p < 0.01"],
  ["Passport", "Origin, break-the-alert, crime-or-crackdown, coverage, freshness. A failed check holds the alert.", "6 checks · fail = hold"],
  ["Review", "An officer approves, rejects or holds, with a recorded reason. Only then does it reach a zone.", "Human in the loop"],
];

const LANDMARK_NAME = { Hyderabad: "Charminar", Cyberabad: "Cyber Towers, HITEC City", Warangal: "Kakatiya Kala Thoranam" };


// Worked examples from the project design. Numbers are illustrative, not results.
const PASSPORT: { key: string; title: string; icon: IconName; what: string; example: string; formula: string; outcome: "pass" | "hold" | "flag" | "info" }[] = [
  {
    key: "origin",
    title: "Origin",
    icon: "shield",
    what: "Counts original sources, not copies. Syndicated wire stories collapse into one origin.",
    example: "5 articles: 3 copies of one agency story, 1 independent outlet and 1 police press note become 1 event with 3 independent origins.",
    formula: "independent_origins = 3",
    outcome: "pass",
  },
  {
    key: "break",
    title: "Break-the-alert",
    icon: "x",
    what: "Re-runs the surge test without the biggest source, and again without the biggest event. If the alert collapses, it rested on one story.",
    example: "7 events where about 2 a week is normal. One outlet alone reported 2. Without it, 5 remain, and that is no longer unusual.",
    formula: "P(X ≥ 5 | λ = 2) ≈ 0.053 > 0.01 → HOLD",
    outcome: "hold",
  },
  {
    key: "crackdown",
    title: "Crime or crackdown",
    icon: "alert",
    what: "Spots rises caused by raids or media attention rather than more crime. A heuristic, stated as one.",
    example: "6 of 7 events are seizures from a special drive, against a usual share of about half, and drug news volume doubled.",
    formula: "enforcement 86% vs usual 50% → FLAG",
    outcome: "flag",
  },
  {
    key: "coverage",
    title: "Coverage",
    icon: "map",
    what: "Measures how much news an area normally gets. Thin areas are marked low data, never safe.",
    example: "An area with far fewer articles than usual is shaded grey on the map, so silence is not read as safety.",
    formula: "articles_8w / median < 0.5 → LOW DATA",
    outcome: "flag",
  },
  {
    key: "freshness",
    title: "Freshness & corrections",
    icon: "replay",
    what: "Checks how recent the newest report is, and whether any supporting report was denied or corrected.",
    example: "A police denial on one supporting report downgrades it and holds the whole alert until a person looks.",
    formula: "denial = true → HOLD",
    outcome: "hold",
  },
  {
    key: "audience",
    title: "Audience",
    icon: "lock",
    what: "Decides who may see it. Police see station level; the public only sees coarse areas in calm words.",
    example: "“Rise in reported incidents in this area”, never “danger zone”. Crimes against children and domestic violence never alert.",
    formula: "view = police · station level",
    outcome: "info",
  },
];

const OUTCOME = {
  pass: { label: "Passes", c: "text-ok ring-ok/30 bg-ok/10" },
  hold: { label: "Holds the alert", c: "text-rose ring-rose/30 bg-rose/10" },
  flag: { label: "Flags for reviewer", c: "text-peach ring-peach/30 bg-peach/10" },
  info: { label: "Sets visibility", c: "text-mute ring-ink/15 bg-ink/5" },
};

const PRINCIPLES: [IconName, string, string][] = [
  ["map", "Area level only", "It never predicts individuals or identifies suspects. Signals stay at station and commissionerate level."],
  ["user", "A person decides", "Every alert carries its evidence and waits for an officer's recorded approval before it reaches anyone."],
  ["lock", "Private by design", "Names are stripped at source. Crimes against children and domestic violence stay aggregate-only."],
];


function EnterButton({ label }: { label: string }) {
  return (
    <ConsoleLink className="group inline-flex items-center gap-2 rounded-full bg-ink px-7 py-3.5 text-sm font-medium text-night hover:bg-peach">
      {label}
      <Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-1" />
    </ConsoleLink>
  );
}

function PassportTour() {
  const [active, setActive] = useState(0);
  const [auto, setAuto] = useState(true);
  useEffect(() => {
    if (!auto) return;
    const id = setTimeout(() => setActive((a) => (a + 1) % PASSPORT.length), 6000);
    return () => clearTimeout(id);
  }, [auto, active]);
  const p = PASSPORT[active];

  return (
    <div className="mt-14 grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14">
      <ol className="border-t border-ink/10" role="tablist" aria-label="Alert Passport checks">
        {PASSPORT.map((c, i) => (
          <li key={c.key} className="relative border-b border-ink/10">
            <button
              role="tab"
              aria-selected={i === active}
              onClick={() => {
                setActive(i);
                setAuto(false);
              }}
              className={`flex w-full items-center gap-5 py-4 text-left transition ${i === active ? "text-ink" : "text-mute hover:text-ink"}`}
            >
              <span className={`font-mono text-xs ${i === active ? "text-gold" : "text-faint"}`}>0{i + 1}</span>
              <span className={`font-display text-2xl transition sm:text-3xl ${i === active ? "translate-x-1" : ""}`}>{c.title}</span>
              <Icon name="arrow" className={`ml-auto h-4 w-4 transition ${i === active ? "text-gold opacity-100" : "opacity-0"}`} />
            </button>
            {i === active && (
              <span
                key={`${active}-${auto}`}
                className={`absolute -bottom-px left-0 h-px w-full bg-gold ${auto ? "tab-progress" : ""}`}
                style={{ "--dur": "6s" } as CSSProperties}
              />
            )}
          </li>
        ))}
      </ol>

      <div key={p.key} className="swap-in relative overflow-hidden rounded-3xl bg-panel/60 p-7 ring-1 ring-ink/10 sm:p-10">
        <Icon name={p.icon} className="pointer-events-none absolute -right-6 -top-6 h-40 w-40 text-ink/[0.04]" />
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-gold">Check 0{active + 1}</span>
          <span className={`rounded-full px-2.5 py-0.5 text-xs ring-1 ${OUTCOME[p.outcome].c}`}>{OUTCOME[p.outcome].label}</span>
        </div>
        <h3 className="mt-5 font-display text-4xl leading-tight sm:text-5xl">{p.title}</h3>
        <p className="mt-4 max-w-xl text-base leading-relaxed text-ink/85">{p.what}</p>
        <div className="mt-8 border-l-2 border-gold/50 pl-5">
          <div className="font-mono text-[11px] uppercase tracking-[0.2em] text-mute">Worked example</div>
          <p className="mt-2 text-sm leading-relaxed text-mute">{p.example}</p>
        </div>
        <div className="mt-6 overflow-x-auto rounded-xl bg-night/70 px-4 py-3 font-mono text-[13px] text-gold ring-1 ring-ink/10">{p.formula}</div>
        <p className="mt-4 text-[11px] text-faint">Illustrative example from the design, not a measured result.</p>
      </div>
    </div>
  );
}

/**
 * Pinned horizontal track: the section is several screens tall, its inner frame sticks to the
 * viewport, and scroll progress slides the row of cards from right to left. Cards near the right
 * edge are tilted, lowered and faded so each one visibly arrives from the right.
 */
function HowTrack() {
  const wrap = useRef<HTMLElement>(null);
  const track = useRef<HTMLOListElement>(null);
  const bar = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    let raf = 0;
    const tick = () => {
      raf = requestAnimationFrame(tick);
      const w = wrap.current;
      const t = track.current;
      if (!w || !t) return;
      const r = w.getBoundingClientRect();
      if (r.bottom < 0 || r.top > innerHeight) return;
      const total = w.offsetHeight - innerHeight;
      const p = Math.min(1, Math.max(0, -r.top / total));
      const dist = Math.max(0, t.scrollWidth - t.parentElement!.clientWidth);
      t.style.transform = `translate3d(${(-p * dist).toFixed(1)}px,0,0)`;
      if (bar.current) bar.current.style.transform = `scaleX(${p.toFixed(4)})`;
      for (const c of Array.from(t.children) as HTMLElement[]) {
        const cr = c.getBoundingClientRect();
        // 0 when the card is in the left two-thirds, rising to 1 as it sits at the right edge
        const d = Math.min(1, Math.max(0, (cr.left - innerWidth * 0.55) / (innerWidth * 0.45)));
        const e = d * d;
        const inner = c.firstElementChild as HTMLElement;
        inner.style.transform = `translate3d(0, ${(e * 60).toFixed(1)}px, 0) rotate(${(e * 7).toFixed(2)}deg) scale(${(1 - e * 0.1).toFixed(3)})`;
        inner.style.opacity = (1 - e * 0.65).toFixed(3);
      }
    };
    tick();
    return () => cancelAnimationFrame(raf);
  }, []);

  return (
    <section id="how" ref={wrap} className="relative scroll-mt-6" style={{ height: `${100 + (STEPS.length + 1) * 38}svh` }}>
      <div className="sticky top-0 flex h-[100svh] flex-col justify-center overflow-hidden py-12">
        <div className="mx-auto grid w-full max-w-7xl gap-6 px-5 sm:px-8 lg:grid-cols-12 lg:items-end">
          <div className="lg:col-span-7">
            <Eyebrow n="01">How it works</Eyebrow>
            <InView as="h2" className="mt-5 font-display text-5xl leading-[0.95] tracking-[-0.015em] sm:text-6xl">
              <Words text="From a news report to a" /> <em className="text-gold"><Words text="reviewed alert" start={6} /></em>
            </InView>
          </div>
          <Reveal delay={200} className="lg:col-span-4 lg:col-start-9">
            <p className="text-base leading-relaxed text-mute">
              Annual reviews report a surge after it has grown for years. Sakshyam reads the news as it happens, merges duplicates, separates rumour from fact, and holds any alert that cannot show its evidence.
            </p>
          </Reveal>
        </div>

        <div className="mt-10 w-full">
          <ol ref={track} className="flex w-max gap-5 pl-5 pr-[30vw] will-change-transform sm:pl-8 lg:pl-[max(2rem,calc((100vw-80rem)/2+2rem))]">
            {STEPS.map(([title, body, tag], i) => (
              <li key={title} className="w-[min(78vw,360px)] shrink-0">
                <div className="group relative flex h-[320px] flex-col overflow-hidden rounded-[6px] bg-panel p-7 shadow-card ring-1 ring-ink/[0.06] transition-[box-shadow] duration-500 will-change-transform hover:ring-gold/40" style={{ transformOrigin: "left bottom" }}>
                  <span aria-hidden className="pointer-events-none absolute -right-2 -top-6 font-display text-[8rem] leading-none text-ink/[0.05] transition duration-700 group-hover:text-gold/15">
                    0{i + 1}
                  </span>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs text-gold">0{i + 1} / 07</span>
                    <span className="h-px w-10 bg-gold/40" />
                  </div>
                  <h3 className="mt-6 font-display text-3xl">{title}</h3>
                  <p className="mt-3 text-sm leading-relaxed text-mute">{body}</p>
                  <div className="mt-auto inline-block w-fit rounded-full px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.12em] text-faint ring-1 ring-ink/10 transition group-hover:text-gold group-hover:ring-gold/30">
                    {tag}
                  </div>
                </div>
              </li>
            ))}
            <li className="w-[min(78vw,360px)] shrink-0">
              <div className="on-photo siren-bg flex h-[320px] flex-col justify-between rounded-[6px] p-7 text-white shadow-card will-change-transform" style={{ transformOrigin: "left bottom" }}>
                <div className="font-mono text-xs text-white/80">What it is not</div>
                <p className="font-display text-3xl leading-tight">It never predicts individuals, identifies suspects or replaces investigation.</p>
              </div>
            </li>
          </ol>
        </div>

        <div className="mx-auto mt-10 flex w-full max-w-7xl items-center gap-4 px-5 sm:px-8">
          <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-faint">Seven stages · one pipeline · every 15 minutes</span>
          <span className="relative h-px flex-1 bg-ink/10">
            <span ref={bar} className="absolute inset-0 origin-left bg-gold" style={{ transform: "scaleX(0)" }} />
          </span>
          <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-faint">Scroll</span>
        </div>
      </div>
    </section>
  );
}

export default function Landing() {
  const t = useT();
  const feed = EVENTS.slice(0, 16);
  return (
    <main className="axiom relative isolate">
      {/* the animated red–blue gradient runs behind the whole landing page */}
      <div aria-hidden className="siren-bg fixed inset-0 -z-10 overflow-hidden">
        <SirenBlobs />
      </div>
      <SmoothScroll />
      {/* thin gold bar that tracks scroll position */}
      <div aria-hidden className="scroll-progress pointer-events-none fixed inset-x-0 top-0 z-50 h-0.5 bg-gold" style={{ transform: "scaleX(0)" }} />

      <SkyHero />

      {/* simulated feed ticker */}
      <div className="px-2 pb-2 sm:px-4 sm:pb-4">
        <div className="overflow-clip rounded-[6px] bg-night">
      <section id="feed" aria-label="Simulated event feed" className="overflow-hidden py-4">
        <div className="flex items-center">
          <div className="z-10 hidden shrink-0 items-center gap-2 bg-night pl-5 pr-6 font-mono text-[11px] uppercase tracking-[0.2em] text-peach sm:flex sm:pl-8">
            <span className="pulse-dot h-1.5 w-1.5 rounded-full bg-peach" /> {DATA_SOURCE.simulated ? "Simulated feed" : `Feed · ${DATA_SOURCE.short}`}
          </div>
          {/* edge fades as overlays: a CSS mask on this very wide animated strip hides it in Chromium */}
          <div className="relative min-w-0 flex-1 overflow-hidden">
            <span aria-hidden className="pointer-events-none absolute inset-y-0 left-0 z-10 w-16 bg-linear-to-r from-night to-transparent" />
            <span aria-hidden className="pointer-events-none absolute inset-y-0 right-0 z-10 w-16 bg-linear-to-l from-night to-transparent" />
            <ul className="marquee flex w-max gap-10">
              {[...feed, ...feed].map((e, i) => (
                <li key={i} className="flex shrink-0 items-center gap-3 text-sm text-ink/80" aria-hidden={i >= feed.length || undefined}>
                  <span className="h-1.5 w-1.5 rounded-full" style={{ background: EVIDENCE_COLOR[e.evidence_label] }} />
                  <span>{e.summary}</span>
                  <span className="font-mono text-[11px] text-faint">
                    {e.police_station} · {e.evidence_label}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
        </div>
      </div>

      {/* how it works: pinned section, cards travel right to left as you scroll */}
      <div className="px-2 pb-2 sm:px-4 sm:pb-4">
        <div className="overflow-clip rounded-[6px] bg-night">
          <HowTrack />
        </div>
      </div>

      {/* merge demo */}
      <div className="px-2 pb-2 sm:px-4 sm:pb-4">
        <div className="overflow-clip rounded-[6px] bg-night">
      <section id="merge" className="scroll-mt-6 border-t border-ink/[0.07] bg-night-2/60">
        <div className="mx-auto max-w-7xl px-5 py-24 sm:px-8 sm:py-32">
          <Eyebrow n="02">Ten copies, one event</Eyebrow>
          <InView as="h2" className="mt-5 max-w-3xl font-display text-5xl leading-[0.95] tracking-[-0.015em] sm:text-6xl">
            <Words text="One crime reported ten times is still" /> <em className="text-gold"><Words text="one crime" start={7} /></em>
          </InView>
          <MergeDemo />
        </div>
      </section>
        </div>
      </div>

      {/* alert passport tour */}
      <div className="px-2 pb-2 sm:px-4 sm:pb-4">
        <div className="overflow-clip rounded-[6px] bg-night">
      <section id="passport" className="scroll-mt-6 border-t border-ink/[0.07]">
        <div className="mx-auto max-w-7xl px-5 py-24 sm:px-8 sm:py-32">
          <div className="grid gap-8 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <Eyebrow n="03">The Alert Passport</Eyebrow>
              <InView as="h2" className="mt-5 font-display text-5xl leading-[0.95] tracking-[-0.015em] sm:text-6xl">
                <Words text="Six checks stand between a rumour and an" /> <em className="text-gold"><Words text="alarm" start={8} /></em>
              </InView>
            </div>
            <Reveal delay={200} className="self-end lg:col-span-4 lg:col-start-9">
              <p className="text-base leading-relaxed text-mute">Every candidate surge carries its own passport. A failed check holds it; a flag sends it to a reviewer with a warning. Pick a check to see how it works.</p>
            </Reveal>
          </div>
          <PassportTour />
        </div>
      </section>
        </div>
      </div>

      {/* surge lab */}
      <div className="px-2 pb-2 sm:px-4 sm:pb-4">
        <div className="overflow-clip rounded-[6px] bg-night">
      <section id="lab" className="scroll-mt-6 border-t border-ink/[0.07]">
        <div className="mx-auto max-w-7xl px-5 py-24 sm:px-8 sm:py-32">
          <div className="grid gap-8 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <Eyebrow n="04">Surge lab</Eyebrow>
              <InView as="h2" className="mt-5 font-display text-5xl leading-[0.95] tracking-[-0.015em] sm:text-6xl">
                <Words text="Is this week a surge, or just" /> <em className="text-gold"><Words text="noise?" start={6} /></em>
              </InView>
            </div>
            <Reveal delay={200} className="self-end lg:col-span-4 lg:col-start-9">
              <p className="text-base leading-relaxed text-mute">Drag the sliders. Sakshyam compares this week with the normal level using a Poisson test, then re-runs it without the biggest outlet to see if the alert rests on one story.</p>
            </Reveal>
          </div>
          <SurgeLab />
        </div>
      </section>
        </div>
      </div>

      {/* areas */}
      <div className="px-2 pb-2 sm:px-4 sm:pb-4">
        <div className="overflow-clip rounded-[6px] bg-night">
      <section id="areas" className="scroll-mt-6 border-y border-ink/[0.07] bg-night-2/60">
        <div className="mx-auto max-w-7xl px-5 py-24 sm:px-8 sm:py-28">
          <Eyebrow n="05">Where it starts</Eyebrow>
          <InView as="h2" className="mt-5 max-w-2xl font-display text-5xl leading-[0.95] tracking-[-0.015em] sm:text-6xl">
            <Words text="Three commissionerates," /> <em className="text-gold"><Words text="one engine" start={2} /></em>
          </InView>
          <div className="mt-14 grid gap-5 md:grid-cols-3">
            {COMMISSIONERATES.map((c, i) => {
              const stations = STATIONS.filter((s) => s.commissionerate === c.id);
              return (
                <Reveal key={c.id} delay={i * 150}>
                <Tilt className="group h-full rounded-3xl bg-panel p-7 shadow-card ring-1 ring-ink/[0.05]">
                  <LandmarkIcon c={c.id} className="h-16 w-16 text-gold transition duration-500 group-hover:-translate-y-1.5 group-hover:scale-105" />
                  <div className="mt-6 font-display text-4xl">{c.id}</div>
                  <div className="mt-1 text-sm text-mute">{LANDMARK_NAME[c.id]}</div>
                  <div className="mt-6 flex items-baseline gap-3">
                    <CountUp to={stations.length} className="font-display text-5xl leading-none" />
                    <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-faint">stations in the demo gazetteer</span>
                  </div>
                  <ul className="mt-5 flex flex-wrap gap-1.5">
                    {stations.map((s) => (
                      <li key={s.id} className="rounded-full px-2.5 py-1 text-[11px] text-mute ring-1 ring-ink/10 transition hover:text-ink hover:ring-gold/40">
                        {s.name.replace(" PS", "")}
                      </li>
                    ))}
                  </ul>
                </Tilt>
                </Reveal>
              );
            })}
          </div>
          <Reveal>
            <p className="mt-12 font-mono text-[11px] uppercase tracking-[0.16em] text-faint">
              Malkajgiri and Future City are config entries for later · a new city is a settings file plus its gazetteer
            </p>
          </Reveal>
        </div>
      </section>
        </div>
      </div>

      {/* principles */}
      <div className="px-2 pb-2 sm:px-4 sm:pb-4">
        <div className="overflow-clip rounded-[6px] bg-night">
      <section id="principles" className="mx-auto max-w-7xl scroll-mt-6 px-5 py-24 text-center sm:px-8 sm:py-32">
        <div className="flex justify-center">
          <Eyebrow n="06">Principles</Eyebrow>
        </div>
        <InView as="p" className="mx-auto mt-8 max-w-4xl font-display text-4xl leading-[1.08] tracking-[-0.01em] sm:text-6xl">
          <Words text="“Crime surges don't wait for annual reports. Sakshyam spots them early and shows the evidence," />{" "}
          <em className="text-gold">
            <Words text="and the doubts.”" start={16} />
          </em>
        </InView>
        <div className="mt-20 grid gap-10 text-left md:grid-cols-3">
          {PRINCIPLES.map(([icon, title, body], i) => (
            <Reveal key={title} delay={i * 150} className="group relative border-t border-ink/10 pt-6">
              <span className="absolute -top-px left-0 h-px w-full origin-left scale-x-0 bg-gold transition-transform duration-500 group-hover:scale-x-100" />
              <span className="flex h-10 w-10 items-center justify-center rounded-full text-gold ring-1 ring-gold/30 transition group-hover:bg-gold group-hover:text-night">
                <Icon name={icon} className="h-4 w-4" />
              </span>
              <div className="mt-5 text-lg font-medium">{title}</div>
              <p className="mt-2 text-sm leading-relaxed text-mute">{body}</p>
            </Reveal>
          ))}
        </div>
        <Reveal className="mt-16">
          <EnterButton label={t("enter")} />
        </Reveal>
      </section>
        </div>
      </div>

      <div className="px-2 pb-2 sm:px-4 sm:pb-4">
        <div className="overflow-clip rounded-[6px] bg-night">
      <footer className="border-t border-ink/[0.07]">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-5 py-8 text-xs text-faint sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <div className="flex items-center gap-3">
            <Logo className="h-7 w-7" />
            <span className="font-display text-lg uppercase tracking-[0.14em] text-ink">Sakshyam</span>
          </div>
          <p className="font-mono text-[11px]">
            Prototype for DATANYX&apos;26 · Team Good Fellas · Events inside the app: {DATA_SOURCE.long} · Map data © OpenStreetMap, © CARTO
          </p>
        </div>
      </footer>
        </div>
      </div>
    </main>
  );
}
