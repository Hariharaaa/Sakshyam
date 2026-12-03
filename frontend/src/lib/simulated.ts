// SIMULATED DATA (offline fallback). Every event, outlet and URL below is generated in the browser.
// Used only when NEXT_PUBLIC_DATA_SOURCE=simulated; the console normally reads real backend data via data.ts.
// Shapes follow the Event JSON in SAKSHYAM_CONTEXT.md section 8.
import { latLngToCell } from "h3-js";
import { ewmaBaselines, poissonTail } from "./stats";

export type Commissionerate = "Hyderabad" | "Cyberabad" | "Warangal";
export type EvidenceLabel = "Unverified" | "Reported" | "Corroborated" | "Officially confirmed" | "Debunked";
export type Precision = "exact" | "locality" | "police_station" | "district";
export type SourceType = "news" | "official_press_note" | "official_statistics";

export interface Source {
  outlet: string;
  url: string;
  published_at: string;
  source_type: SourceType;
}

export interface CrimeEvent {
  event_id: string;
  crime_type: "narcotics";
  kind: "incident" | "enforcement";
  summary: string;
  incident_date: string;
  location_name: string;
  police_station: string;
  station_id: string;
  commissionerate: Commissionerate;
  lat: number;
  lng: number;
  geo_precision: Precision;
  h3_cell: string;
  evidence_label: EvidenceLabel;
  independent_origins: number;
  report_count: number;
  trust_reasons: string[];
  sources: Source[];
  denied: boolean;
  week: number;
}

export const CONFIG = {
  pThreshold: 0.01,
  ewmaAlpha: 0.3,
  h3Res: 8,
  smallCountThreshold: 10, // agree with mentor (open item)
  freshnessDays: 7,
  coverageLowRatio: 0.5,
  now: "2026-11-28",
};

export interface Station {
  id: string;
  name: string;
  commissionerate: Commissionerate;
  lat: number;
  lng: number;
  base: number; // simulated weekly rate
  coverage: number; // simulated news coverage multiplier
  localities: string[];
}

// Demo gazetteer. Station list still needs verifying against official sources (open item).
export const STATIONS: Station[] = [
  { id: "charminar", name: "Charminar PS", commissionerate: "Hyderabad", lat: 17.3616, lng: 78.4747, base: 0.8, coverage: 1, localities: ["Charminar", "Laad Bazaar", "Shalibanda"] },
  { id: "abids", name: "Abids PS", commissionerate: "Hyderabad", lat: 17.3924, lng: 78.4737, base: 0.7, coverage: 1.1, localities: ["Abids", "Nampally", "Koti"] },
  { id: "banjara", name: "Banjara Hills PS", commissionerate: "Hyderabad", lat: 17.4126, lng: 78.4482, base: 0.7, coverage: 1.2, localities: ["Banjara Hills", "Road No. 12"] },
  { id: "humayun", name: "Humayun Nagar PS", commissionerate: "Hyderabad", lat: 17.395, lng: 78.44, base: 0.6, coverage: 0.9, localities: ["Mehdipatnam", "Humayun Nagar"] },
  { id: "begumpet", name: "Begumpet PS", commissionerate: "Hyderabad", lat: 17.444, lng: 78.467, base: 0.5, coverage: 1, localities: ["Begumpet", "Prakash Nagar"] },
  { id: "golconda", name: "Golconda PS", commissionerate: "Hyderabad", lat: 17.3833, lng: 78.4011, base: 0.5, coverage: 0.5, localities: ["Golconda", "Langar Houz"] },
  { id: "gachibowli", name: "Gachibowli PS", commissionerate: "Cyberabad", lat: 17.4401, lng: 78.3489, base: 0.7, coverage: 1.3, localities: ["Gachibowli", "Nanakramguda", "Financial District"] },
  { id: "madhapur", name: "Madhapur PS", commissionerate: "Cyberabad", lat: 17.4486, lng: 78.3908, base: 0.7, coverage: 1.3, localities: ["Madhapur", "Hitec City", "Ayyappa Society"] },
  { id: "raidurgam", name: "Raidurgam PS", commissionerate: "Cyberabad", lat: 17.427, lng: 78.381, base: 0.5, coverage: 1, localities: ["Raidurgam", "Khajaguda"] },
  { id: "kukatpally", name: "Kukatpally PS", commissionerate: "Cyberabad", lat: 17.4948, lng: 78.3996, base: 0.7, coverage: 1.1, localities: ["Kukatpally", "KPHB Colony", "Moosapet"] },
  { id: "miyapur", name: "Miyapur PS", commissionerate: "Cyberabad", lat: 17.4968, lng: 78.3614, base: 0.6, coverage: 0.9, localities: ["Miyapur", "Chandanagar"] },
  { id: "shamshabad", name: "Shamshabad PS", commissionerate: "Cyberabad", lat: 17.2403, lng: 78.4294, base: 0.6, coverage: 0.8, localities: ["Shamshabad", "Airport approach road"] },
  { id: "rajendranagar", name: "Rajendranagar PS", commissionerate: "Cyberabad", lat: 17.3209, lng: 78.4019, base: 0.6, coverage: 0.9, localities: ["Rajendranagar", "Attapur"] },
  { id: "hanamkonda", name: "Hanamkonda PS", commissionerate: "Warangal", lat: 18.0072, lng: 79.559, base: 0.6, coverage: 0.8, localities: ["Hanamkonda", "Nakkalagutta"] },
  { id: "subedari", name: "Subedari PS", commissionerate: "Warangal", lat: 18.011, lng: 79.572, base: 0.5, coverage: 0.6, localities: ["Subedari", "Balasamudram"] },
  { id: "kazipet", name: "Kazipet PS", commissionerate: "Warangal", lat: 17.9784, lng: 79.504, base: 0.4, coverage: 0.15, localities: ["Kazipet", "Railway colony"] },
  { id: "mattewada", name: "Mattewada PS", commissionerate: "Warangal", lat: 17.969, lng: 79.596, base: 0.5, coverage: 0.35, localities: ["Mattewada", "Fort road"] },
];
export const stationById = Object.fromEntries(STATIONS.map((s) => [s.id, s])) as Record<string, Station>;

export const COMMISSIONERATES: { id: Commissionerate; landmark: "charminar" | "cyber" | "thoranam"; center: [number, number]; zoom: number }[] = [
  { id: "Hyderabad", landmark: "charminar", center: [78.455, 17.395], zoom: 11.6 },
  { id: "Cyberabad", landmark: "cyber", center: [78.39, 17.4], zoom: 10.6 },
  { id: "Warangal", landmark: "thoranam", center: [79.56, 17.99], zoom: 11.8 },
];

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEK_COUNT = 26;
const FIRST_MONDAY = Date.UTC(2026, 5, 1); // 1 Jun 2026
const DAY = 86_400_000;
export const WEEKS = Array.from({ length: WEEK_COUNT }, (_, i) => {
  const start = new Date(FIRST_MONDAY + i * 7 * DAY);
  return {
    index: i,
    start: start.toISOString().slice(0, 10),
    end: new Date(start.getTime() + 6 * DAY).toISOString().slice(0, 10),
    // built by hand: locale data differs between Node and browsers and would break hydration
    label: `${start.getUTCDate()} ${MONTHS[start.getUTCMonth()]}`,
  };
});
export const CURRENT_WEEK = WEEK_COUNT - 1;

// ---------- generator ----------
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rnd = mulberry32(1702);
const pick = <T,>(a: T[]) => a[Math.floor(rnd() * a.length)];
// Fisher-Yates with the seeded RNG; sort(() => rnd()) depends on the engine's sort and differs between server and browser
const shuffle = <T,>(a: T[]) => {
  const b = [...a];
  for (let i = b.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    [b[i], b[j]] = [b[j], b[i]];
  }
  return b;
};
const poissonSample = (l: number) => {
  let k = 0;
  let p = 1;
  const L = Math.exp(-l);
  do {
    k++;
    p *= rnd();
  } while (p > L);
  return k - 1;
};

// Fictional outlet names: no real publication is cited for made-up stories.
export const OUTLETS = ["Sample Daily", "Demo Times Hyderabad", "Example Telangana News", "Mock Metro Post", "Sample City Express", "Placeholder Herald"];
const PRESS_NOTE = "Police press note (simulated)";

const ENFORCEMENT = [
  (l: string) => `${2 + Math.floor(rnd() * 30)} kg ganja seized near ${l}`,
  (l: string) => `${5 + Math.floor(rnd() * 60)} g MDMA seized in vehicle check at ${l}`,
  (l: string) => `Hash oil consignment seized near ${l}`,
  (l: string) => `Two held with dry ganja near ${l}`,
];
const INCIDENT = [
  (l: string) => `Residents report drug peddling near ${l}`,
  (l: string) => `Drug consumption complaints near a park in ${l}`,
  (l: string) => `Peddling suspected near ${l} bus stop`,
];
const PRECISIONS: Precision[] = ["exact", "locality", "locality", "locality", "police_station", "police_station", "district"];
const LABELS: EvidenceLabel[] = [
  "Unverified", "Unverified", "Reported", "Reported", "Reported", "Reported",
  "Corroborated", "Corroborated", "Corroborated", "Officially confirmed", "Officially confirmed", "Debunked",
];

interface Opts {
  kind?: CrimeEvent["kind"];
  label?: EvidenceLabel;
  outlets?: string[];
  denied?: boolean;
  summary?: string;
}

let seq = 0;
function makeEvent(st: Station, week: number, o: Opts = {}): CrimeEvent {
  const id = `evt_${String(++seq).padStart(4, "0")}`;
  const loc = pick(st.localities);
  const kind = o.kind ?? (rnd() < 0.5 ? "enforcement" : "incident");
  const label = o.label ?? pick(LABELS);
  const maxDay = week === CURRENT_WEEK ? 5 : 6;
  const date = new Date(Date.parse(WEEKS[week].start) + Math.floor(rnd() * (maxDay + 1)) * DAY);
  const precision = pick(PRECISIONS);
  const jitter = precision === "exact" ? 0.004 : precision === "locality" ? 0.008 : 0.002;
  const lat = st.lat + (rnd() - 0.5) * jitter * 2;
  const lng = st.lng + (rnd() - 0.5) * jitter * 2;

  let origins: string[];
  if (o.outlets) origins = o.outlets;
  else if (label === "Corroborated") origins = shuffle(OUTLETS).slice(0, 2 + Math.floor(rnd() * 2));
  else if (label === "Officially confirmed") origins = [PRESS_NOTE, ...(rnd() < 0.6 ? [pick(OUTLETS)] : [])];
  else origins = [pick(OUTLETS)];

  const published = (extra: number) => new Date(date.getTime() + extra * DAY + 9 * 3600_000).toISOString();
  const sources: Source[] = origins.map((outlet, i) => ({
    outlet,
    url: `https://example.com/simulated/${id}/${i}`,
    published_at: published(Math.min(1, i)),
    source_type: outlet === PRESS_NOTE ? "official_press_note" : "news",
  }));
  const copies = label === "Unverified" ? 0 : Math.floor(rnd() * 3 * st.coverage);

  const reasons: string[] = [];
  if (origins.includes(PRESS_NOTE)) reasons.push("Police press note");
  if (origins.length > 1) reasons.push(`${origins.length} independent origins`);
  if (copies) reasons.push(`${copies} syndicated ${copies === 1 ? "copy" : "copies"} counted once`);
  if (label === "Unverified") reasons.push("Single non-official source", "Hedging language (\"allegedly\")");
  if (label === "Reported") reasons.push("Credible outlet, not yet corroborated");
  if (label === "Debunked") reasons.push("Police clarified the claim was false");
  if (o.denied) reasons.push("Police denial on record");

  const summary = o.summary ?? (kind === "enforcement" ? pick(ENFORCEMENT) : pick(INCIDENT))(loc);
  return {
    event_id: id,
    crime_type: "narcotics",
    kind,
    summary,
    incident_date: date.toISOString().slice(0, 10),
    location_name: loc,
    police_station: st.name,
    station_id: st.id,
    commissionerate: st.commissionerate,
    lat,
    lng,
    geo_precision: precision,
    h3_cell: latLngToCell(lat, lng, CONFIG.h3Res),
    evidence_label: label,
    independent_origins: origins.length,
    report_count: origins.length + copies,
    trust_reasons: reasons,
    sources,
    denied: !!o.denied,
    week,
  };
}

// Designed scenarios so every Passport outcome appears in the demo.
type Scenario = { station: string; week: number; events: Opts[] };
const SCENARIOS: Scenario[] = [
  // Clean surge: many independent origins, mixed incident/enforcement -> ready for review
  { station: "gachibowli", week: CURRENT_WEEK, events: [
    { label: "Corroborated", kind: "incident" }, { label: "Officially confirmed", kind: "enforcement" },
    { label: "Reported", kind: "incident", outlets: ["Sample Daily"] }, { label: "Corroborated", kind: "enforcement" },
    { label: "Reported", kind: "incident", outlets: ["Placeholder Herald"] }, { label: "Officially confirmed", kind: "enforcement" },
  ] },
  { station: "gachibowli", week: CURRENT_WEEK - 1, events: [{ label: "Reported", kind: "incident" }, { label: "Corroborated", kind: "incident" }] },
  // One outlet's series -> origin + break-the-alert fail
  { station: "madhapur", week: CURRENT_WEEK, events: Array.from({ length: 5 }, (_, i) => ({
    label: "Reported" as const, kind: i % 2 ? "incident" as const : "enforcement" as const, outlets: ["Mock Metro Post"],
  })) },
  // Special drive -> crime-or-crackdown flag
  { station: "hanamkonda", week: CURRENT_WEEK, events: Array.from({ length: 6 }, (_, i) => ({
    label: "Officially confirmed" as const, kind: "enforcement" as const,
    outlets: [PRESS_NOTE, OUTLETS[i % OUTLETS.length]],
    summary: `Special drive: ganja seized near ${i % 2 ? "Hanamkonda" : "Nakkalagutta"}`,
  })) },
  // Denial on a supporting report -> freshness/corrections fail
  { station: "kukatpally", week: CURRENT_WEEK, events: [
    { label: "Corroborated", kind: "incident" }, { label: "Reported", kind: "incident", outlets: ["Sample City Express"] },
    { label: "Corroborated", kind: "enforcement" }, { label: "Reported", kind: "incident", denied: true, outlets: ["Demo Times Hyderabad"] },
    { label: "Officially confirmed", kind: "enforcement" },
  ] },
  // Past alerts for the replay and followed zones
  { station: "shamshabad", week: 14, events: [
    { label: "Officially confirmed", kind: "enforcement" }, { label: "Corroborated", kind: "incident" },
    { label: "Corroborated", kind: "enforcement" }, { label: "Officially confirmed", kind: "enforcement" },
    { label: "Reported", kind: "incident", outlets: ["Sample Daily"] }, { label: "Corroborated", kind: "incident" },
  ] },
  { station: "rajendranagar", week: 19, events: Array.from({ length: 5 }, () => ({
    label: "Reported" as const, kind: "incident" as const, outlets: ["Placeholder Herald"],
  })) },
];

export const EVENTS: CrimeEvent[] = [];
for (const st of STATIONS) {
  for (let w = 0; w < WEEK_COUNT; w++) {
    const n = Math.min(3, poissonSample(st.base * 1.15));
    for (let i = 0; i < n; i++) EVENTS.push(makeEvent(st, w));
  }
}
for (const sc of SCENARIOS) for (const o of sc.events) EVENTS.push(makeEvent(stationById[sc.station], sc.week, o));
EVENTS.sort((a, b) => b.incident_date.localeCompare(a.incident_date));

/** Unverified and debunked events are shown but never counted toward an alert. */
export const countable = (e: CrimeEvent) => e.evidence_label !== "Unverified" && e.evidence_label !== "Debunked";

// ---------- weekly series ----------
export interface WeekPoint {
  week: number;
  label: string;
  count: number;
  baseline: number | null;
  p: number | null;
  surge: boolean;
}

function seriesFor(filter: (e: CrimeEvent) => boolean): WeekPoint[] {
  const counts = WEEKS.map((w) => EVENTS.filter((e) => e.week === w.index && countable(e) && filter(e)).length);
  const base = ewmaBaselines(counts, CONFIG.ewmaAlpha);
  return WEEKS.map((w, i) => {
    const p = base[i] == null ? null : poissonTail(counts[i], base[i]!);
    return { week: i, label: w.label, count: counts[i], baseline: base[i], p, surge: p != null && p < CONFIG.pThreshold };
  });
}
const stationSeries = Object.fromEntries(STATIONS.map((s) => [s.id, seriesFor((e) => e.station_id === s.id)]));
export const seriesForStation = (id: string) => stationSeries[id];
export const seriesForCommissionerate = (c: Commissionerate) => seriesFor((e) => e.commissionerate === c);

// ---------- coverage (low data, never "safe") ----------
const articles8w = Object.fromEntries(
  STATIONS.map((s) => [s.id, EVENTS.filter((e) => e.station_id === s.id && e.week > CURRENT_WEEK - 8).reduce((a, e) => a + e.report_count, 0)]),
);
const sortedArticles = Object.values(articles8w).sort((a, b) => a - b);
const medianArticles = sortedArticles[Math.floor(sortedArticles.length / 2)];
export const coverage = (stationId: string) => {
  const ratio = articles8w[stationId] / medianArticles;
  return { articles: articles8w[stationId], ratio, low: ratio < CONFIG.coverageLowRatio };
};

// ---------- alerts + Alert Passport ----------
export type CheckStatus = "pass" | "fail" | "flag" | "info";
export interface PassportCheck {
  key: "origin" | "break" | "crackdown" | "coverage" | "freshness" | "audience" | "police_area";
  status: CheckStatus;
  detail: string;
}
export interface Alert {
  id: string;
  station: Station;
  week: number;
  observed: number;
  expected: number;
  p: number;
  events: CrimeEvent[];
  checks: PassportCheck[];
  verdict: "ready" | "attention" | "held";
}

const fmtP = (p: number) => (p < 0.001 ? "p < 0.001" : `p = ${p.toFixed(3)}`);

function passport(st: Station, week: number, evs: CrimeEvent[], lambda: number): PassportCheck[] {
  const th = CONFIG.pThreshold;
  const originSet = new Set(evs.flatMap((e) => e.sources.map((s) => s.outlet)));
  const totalOrigins = evs.reduce((a, e) => a + e.independent_origins, 0);
  const reports = evs.reduce((a, e) => a + e.report_count, 0);

  // break-the-alert: drop the biggest news outlet (an event survives if another origin
  // still supports it), and separately drop the biggest event
  const byOutlet = new Map<string, number>();
  evs.forEach((e) => e.sources.forEach((s) => s.source_type === "news" && byOutlet.set(s.outlet, (byOutlet.get(s.outlet) ?? 0) + 1)));
  const topOutlet = [...byOutlet.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "none";
  const withoutOutlet = evs.filter((e) => e.sources.some((s) => s.outlet !== topOutlet)).length;
  const p1 = poissonTail(withoutOutlet, lambda);
  const p2 = poissonTail(evs.length - 1, lambda);

  // crime or crackdown: enforcement share vs this station's usual share
  // usual share from this station's history, or city-wide when the station has too little history
  const stationPrior = EVENTS.filter((e) => e.station_id === st.id && e.week < week && countable(e));
  const prior = stationPrior.length >= 8 ? stationPrior : EVENTS.filter((e) => e.week < week && countable(e));
  const baseShare = prior.filter((e) => e.kind === "enforcement").length / prior.length;
  const share = evs.filter((e) => e.kind === "enforcement").length / evs.length;
  const crackdown = share >= 0.75 && share - baseShare >= 0.25;

  const cov = coverage(st.id);
  const asOf = week === CURRENT_WEEK ? Date.parse(CONFIG.now) : Date.parse(WEEKS[week].end) + DAY;
  const newest = Math.max(...evs.flatMap((e) => e.sources.map((s) => Date.parse(s.published_at))));
  const ageDays = Math.max(0, Math.round((asOf - newest) / DAY));
  const denials = evs.filter((e) => e.denied).length;

  return [
    {
      key: "origin",
      status: originSet.size >= 3 ? "pass" : originSet.size === 2 ? "flag" : "fail",
      detail: `${evs.length} events from ${reports} reports; ${originSet.size} distinct origin${originSet.size === 1 ? "" : "s"} (${totalOrigins} independent origins counted, copies counted once).`,
    },
    {
      key: "break",
      status: p1 < th && p2 < th ? "pass" : "fail",
      detail: `Without "${topOutlet}": ${withoutOutlet} events, ${fmtP(p1)}. Without the largest event: ${evs.length - 1} events, ${fmtP(p2)}. Both must stay below ${th}.`,
    },
    {
      key: "crackdown",
      status: crackdown ? "flag" : "pass",
      detail: `${Math.round(share * 100)}% enforcement (raids, seizures) vs usual ${Math.round(baseShare * 100)}%. ${crackdown ? "May reflect a police drive or media attention, not a real rise. Heuristic, not proof." : "Within the usual mix."}`,
    },
    {
      key: "coverage",
      status: cov.low ? "flag" : "pass",
      detail: cov.low
        ? `Low data: ${cov.articles} articles in 8 weeks (${Math.round(cov.ratio * 100)}% of the typical area). Quiet here means unknown, not safe.`
        : `${cov.articles} articles in 8 weeks (${Math.round(cov.ratio * 100)}% of the typical area). Normal coverage.`,
    },
    {
      key: "freshness",
      status: denials ? "fail" : ageDays > CONFIG.freshnessDays ? "flag" : "pass",
      detail: denials
        ? `${denials} supporting report has a police denial on record; it is downgraded and the alert is held.`
        : `Newest supporting report is ${ageDays} day${ageDays === 1 ? "" : "s"} old. No denials or corrections.`,
    },
    {
      key: "audience",
      status: "info",
      detail: "Police view at station level. Public view only at commissionerate level, calm wording. Sensitive categories never alert.",
    },
  ];
}

export const ALERTS: Alert[] = [];
for (const st of STATIONS) {
  for (const pt of stationSeries[st.id]) {
    if (!pt.surge) continue;
    const evs = EVENTS.filter((e) => e.station_id === st.id && e.week === pt.week && countable(e));
    const checks = passport(st, pt.week, evs, pt.baseline!);
    const verdict = checks.some((c) => c.status === "fail") ? "held" : checks.some((c) => c.status === "flag") ? "attention" : "ready";
    ALERTS.push({ id: `ALT-${st.id}-${pt.week}`, station: st, week: pt.week, observed: pt.count, expected: pt.baseline!, p: pt.p!, events: evs, checks, verdict });
  }
}
ALERTS.sort((a, b) => b.week - a.week || a.p - b.p);

// ---------- reviews ----------
export type Decision = "approved" | "rejected" | "held";
export interface Review {
  decision: Decision;
  reason: string;
  reviewer: string;
  at: string;
}
// Simulated past decisions so the replay and followed zones have history.
export const REVIEW_FIXTURES: Record<string, Review> = {
  "ALT-shamshabad-14": { decision: "approved", reason: "Two press notes and three independent outlets agree; forwarded to the station for a patrol review.", reviewer: "Analyst (demo)", at: "2026-09-15T10:30:00Z" },
  "ALT-rajendranagar-19": { decision: "rejected", reason: "Every report traces back to one outlet's series; no corroboration. Rejected until a second origin appears.", reviewer: "Analyst (demo)", at: "2026-10-20T08:10:00Z" },
};

// ---------- official figures (verified, from SAKSHYAM_CONTEXT.md) ----------
export const OFFICIAL = {
  telangana: { label: "Telangana narcotics cases", from: { period: "2023-24", value: 2026 }, to: { period: "2025-26", value: 2960 }, change: "+46.10%", source: "https://www.newkerala.com/news/a/crime-rate-telangana-up-715-pc-narcotics-cases-886.htm", verified: false },
  cyberabad: { label: "Cyberabad NDPS cases", period: "2025", value: 575, change: "+36.6%", source: "Cyberabad Police annual report 2025", verified: false },
};

// ---------- protected data (illustrative only; offline fallback) ----------
// Same shape the backend sends; small counts are already withheld (null + hidden) as the server does.
export interface ProtectedData {
  threshold: number;
  periods: string[];
  categories: Record<string, { title: string; rows: { area: Commissionerate; values: (number | null)[]; hidden: boolean[] }[] }>;
  is_mock: boolean;
  verified: boolean;
  sources: string[];
  label: string;
  note: string;
}
const ILLUSTRATIVE: Record<string, Record<Commissionerate, number[]>> = {
  pocso: { Hyderabad: [212, 236, 251], Cyberabad: [188, 205, 231], Warangal: [41, 9, 47] },
  domestic_violence: { Hyderabad: [640, 702, 688], Cyberabad: [590, 611, 655], Warangal: [122, 131, 7] },
};
const withhold = (v: number) => (v < CONFIG.smallCountThreshold ? null : v);
export const PROTECTED: ProtectedData = {
  threshold: CONFIG.smallCountThreshold,
  periods: ["2023-24", "2024-25", "2025-26"],
  categories: Object.fromEntries(
    Object.entries(ILLUSTRATIVE).map(([cat, areas]) => [
      cat,
      {
        title: cat === "pocso" ? "POCSO cases" : "Domestic violence cases",
        rows: (Object.entries(areas) as [Commissionerate, number[]][]).map(([area, vals]) => ({
          area,
          values: vals.map(withhold),
          hidden: vals.map((v) => v < CONFIG.smallCountThreshold),
        })),
      },
    ]),
  ),
  is_mock: true,
  verified: false,
  sources: ["Illustrative figures (frontend fallback)"],
  label: "Illustrative figures, not official",
  note: "Counts below the threshold are withheld.",
};

// ---------- official yearly figures (offline fallback; same shape as the backend's OFFICIAL_TABLE) ----------
export interface OfficialRow { area: string; values: (number | null)[]; is_mock: boolean; verified: boolean; change: string | null; source: string; source_url: string | null }
export interface OfficialTable { periods: string[]; categories: Record<string, { title: string; rows: OfficialRow[] }>; note: string }
export const OFFICIAL_TABLE: OfficialTable = {
  periods: ["2023-24", "2024-25", "2025-26"],
  categories: {
    narcotics: { title: "Narcotics cases", rows: [
      { area: "Telangana", values: [2026, null, 2960], is_mock: false, verified: false, change: "+46%", source: "Telangana three-year crime review (as reported)", source_url: null },
    ] },
    organised_crime: { title: "Organised crime cases", rows: [
      { area: "Telangana", values: [25, null, 451], is_mock: false, verified: false, change: "+1704%", source: "Telangana three-year crime review (as reported)", source_url: null },
    ] },
  },
  note: "Offline fallback: statewide figures from the context document, pending verification.",
};
