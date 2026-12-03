"use client";
import dynamic from "next/dynamic";
import { useMemo, useState } from "react";
import { COMMISSIONERATES, CURRENT_WEEK, DATA_SOURCE, EVENTS, STATIONS, coverage, stationById, type Commissionerate, type CrimeEvent, type EvidenceLabel } from "@/lib/data";
import { toggleFollow, useSession } from "@/lib/session";
import { useT } from "@/lib/i18n";
import { Card, EVIDENCE_COLOR, MAP_EVIDENCE_COLOR, EvidenceBadge, LandmarkIcon, fmtDate } from "@/components/ui";
import { Icon } from "@/components/icons";

const EventMap = dynamic(() => import("@/components/EventMap"), { ssr: false, loading: () => <div className="h-full w-full animate-pulse bg-panel" /> });

const LABELS: EvidenceLabel[] = ["Reported", "Corroborated", "Officially confirmed", "Debunked"];
const PERIODS = [
  { w: 1, label: "This week" },
  { w: 4, label: "4 weeks" },
  { w: 12, label: "12 weeks" },
  { w: 26, label: "26 weeks" },
];
const PRECISION_TEXT = { exact: "Exact spot", locality: "Locality", police_station: "Police station area", district: "District only" };

export default function MapPage() {
  const s = useSession()!;
  const o = s.officer!;
  const t = useT();
  const home = o.stationId ? stationById[o.stationId] : null;
  const homeC = COMMISSIONERATES.find((c) => c.id === o.commissionerate)!;

  const [area, setArea] = useState<Commissionerate | "All">(o.role === "commissioner" ? "All" : o.commissionerate);
  const [period, setPeriod] = useState(4);
  const [labels, setLabels] = useState<Set<EvidenceLabel>>(new Set(LABELS));
  const [showUnverified, setShowUnverified] = useState(false);
  const [kinds, setKinds] = useState(new Set(["incident", "enforcement"]));
  const [selected, setSelected] = useState<string | null>(null);
  const [view, setView] = useState<{ center: [number, number]; zoom: number }>(
    home ? { center: [home.lng, home.lat], zoom: 12.6 } : { center: homeC.center, zoom: homeC.zoom },
  );

  const events = useMemo(
    () =>
      EVENTS.filter(
        (e) =>
          e.week > CURRENT_WEEK - period &&
          (area === "All" || e.commissionerate === area) &&
          (labels.has(e.evidence_label) || (showUnverified && e.evidence_label === "Unverified")) &&
          kinds.has(e.kind),
      ),
    [area, period, labels, showUnverified, kinds],
  );
  const lowData = useMemo(() => STATIONS.filter((st) => coverage(st.id).low && (area === "All" || st.commissionerate === area)), [area]);
  const ev = selected ? EVENTS.find((e) => e.event_id === selected) : null;

  const toggle = <T,>(set: Set<T>, v: T, fn: (s: Set<T>) => void) => {
    const n = new Set(set);
    if (n.has(v)) n.delete(v);
    else n.add(v);
    fn(n);
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[230px_1fr] xl:h-[calc(100svh-7rem)] xl:grid-cols-[250px_1fr_340px]">
      {/* filters */}
      <Card className="space-y-5 overflow-y-auto p-4 text-sm lg:h-[60svh] xl:h-auto">
        <div>
          <div className="mb-2 text-xs uppercase tracking-wider text-mute">Crime type</div>
          <select className="w-full rounded-lg bg-night/60 px-3 py-2 ring-1 ring-ink/10" defaultValue="narcotics" aria-label="Crime type">
            <option value="narcotics">{t("narcotics")}</option>
            <option disabled>Cyber fraud (later)</option>
            <option disabled>Theft / burglary (later)</option>
          </select>
        </div>
        <div>
          <div className="mb-2 text-xs uppercase tracking-wider text-mute">Area</div>
          <div className="grid gap-1.5">
            {(["All", ...COMMISSIONERATES.map((c) => c.id)] as const).map((a) => (
              <button
                key={a}
                onClick={() => {
                  setArea(a);
                  const c = COMMISSIONERATES.find((x) => x.id === a);
                  setView(c ? { center: c.center, zoom: c.zoom } : { center: [78.9, 17.65], zoom: 8.3 });
                }}
                className={`flex items-center gap-2 rounded-lg px-3 py-2 text-left ring-1 transition ${area === a ? "bg-gold/10 text-gold ring-gold/30" : "text-mute ring-ink/10 hover:text-ink"}`}
              >
                {a !== "All" ? <LandmarkIcon c={a} className="h-5 w-5" /> : <Icon name="map" />}
                {a === "All" ? "All three" : a}
              </button>
            ))}
          </div>
        </div>
        <div>
          <div className="mb-2 text-xs uppercase tracking-wider text-mute">Period</div>
          <div className="grid grid-cols-2 gap-1.5">
            {PERIODS.map((p) => (
              <button key={p.w} onClick={() => setPeriod(p.w)} className={`rounded-lg px-2 py-1.5 text-xs ring-1 ${period === p.w ? "bg-gold/10 text-gold ring-gold/30" : "text-mute ring-ink/10"}`}>
                {p.label}
              </button>
            ))}
          </div>
        </div>
        <div>
          <div className="mb-2 text-xs uppercase tracking-wider text-mute">Evidence</div>
          <div className="space-y-1.5">
            {LABELS.map((l) => (
              <label key={l} className="flex cursor-pointer items-center gap-2">
                <input type="checkbox" checked={labels.has(l)} onChange={() => toggle(labels, l, setLabels)} className="accent-[#a8741f]" />
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: MAP_EVIDENCE_COLOR[l] }} />
                <span className={l === "Debunked" ? "line-through" : ""}>{t(l)}</span>
              </label>
            ))}
            <label className="flex cursor-pointer items-center gap-2 border-t border-ink/[0.07] pt-2">
              <input type="checkbox" checked={showUnverified} onChange={(e) => setShowUnverified(e.target.checked)} className="accent-[#a8741f]" />
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: MAP_EVIDENCE_COLOR.Unverified }} />
              Show unverified
            </label>
            <p className="text-[11px] text-faint">Unverified reports never count toward an alert.</p>
          </div>
        </div>
        <div>
          <div className="mb-2 text-xs uppercase tracking-wider text-mute">Kind</div>
          {(["incident", "enforcement"] as const).map((k) => (
            <label key={k} className="flex cursor-pointer items-center gap-2 py-0.5">
              <input type="checkbox" checked={kinds.has(k)} onChange={() => toggle(kinds, k, setKinds)} className="accent-[#a8741f]" />
              {k === "incident" ? "Incidents" : "Enforcement (raids, seizures)"}
            </label>
          ))}
        </div>
      </Card>

      {/* map */}
      <Card className="relative order-first h-[60svh] overflow-hidden lg:order-none xl:h-auto">
        <EventMap events={events} lowData={lowData} selected={selected} onSelect={setSelected} view={view} />
        <div className="pointer-events-none absolute bottom-3 left-3 rounded-xl bg-night/85 px-3 py-2 text-[11px] text-mute ring-1 ring-ink/10 backdrop-blur">
          <div className="text-ink">{events.length} events shown</div>
          <div>Pin colour = chosen on the map (evidence, area or kind) · Ring size = location precision (faded pin = station or district level) · Amber circles = counted events (bigger circle = more events)</div>
          <div className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full bg-ev-unverified/30 ring-1 ring-ev-unverified" /> Low data (not “safe”)
          </div>
        </div>
      </Card>

      {/* detail */}
      <Card className="overflow-y-auto p-4 lg:col-span-2 xl:col-span-1">{ev ? <EventCard e={ev} followed={s.followed.includes(ev.station_id)} onClose={() => setSelected(null)} /> : <Hint />}</Card>
    </div>
  );
}

function Hint() {
  return (
    <div className="text-sm text-mute">
      <h2 className="font-display text-2xl text-ink">Event evidence</h2>
      <p className="mt-2">Select a pin on the map to see what happened, how sure we are, and every source behind it.</p>
      <ul className="mt-4 space-y-2">
        {(Object.keys(EVIDENCE_COLOR) as EvidenceLabel[]).map((l) => (
          <li key={l} className="flex items-center justify-between gap-2">
            <EvidenceBadge label={l} />
            <span className="text-right text-[11px] text-faint">
              {l === "Unverified" && "Single non-official source or hedging"}
              {l === "Reported" && "Credible outlet"}
              {l === "Corroborated" && "2+ independent origins"}
              {l === "Officially confirmed" && "Press note, FIR or arrest"}
              {l === "Debunked" && "Denied or proven false"}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function EventCard({ e, followed, onClose }: { e: CrimeEvent; followed: boolean; onClose: () => void }) {
  const t = useT();
  return (
    <div>
      <div className="flex items-start justify-between gap-2">
        <EvidenceBadge label={e.evidence_label} />
        <button onClick={onClose} aria-label="Close" className="rounded-md p-1 text-mute hover:text-ink">
          <Icon name="x" />
        </button>
      </div>
      <h2 className="mt-3 font-display text-2xl leading-tight">{e.summary}</h2>
      <div className="mt-1 text-xs text-mute">
        {fmtDate(e.incident_date)} · {e.kind === "enforcement" ? "Enforcement" : "Incident"} · {DATA_SOURCE.short}
      </div>

      <div className="mt-4 rounded-xl bg-night/50 p-3 text-center ring-1 ring-ink/[0.07]">
        <div className="font-display text-xl">
          {e.report_count} report{e.report_count === 1 ? "" : "s"}, {e.independent_origins} independent source{e.independent_origins === 1 ? "" : "s"}
        </div>
        <div className="text-[11px] text-faint">Copies of the same story are counted once</div>
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
        <div>
          <dt className="text-[11px] text-faint">Location</dt>
          <dd>{e.location_name}</dd>
        </div>
        <div>
          <dt className="text-[11px] text-faint">Precision</dt>
          <dd>{PRECISION_TEXT[e.geo_precision]}</dd>
        </div>
        <div>
          <dt className="text-[11px] text-faint">Police station</dt>
          <dd>{e.police_station}</dd>
        </div>
        <div>
          <dt className="text-[11px] text-faint">H3 cell</dt>
          <dd className="truncate font-mono text-xs">{e.h3_cell}</dd>
        </div>
      </dl>

      <div className="mt-4">
        <div className="text-xs uppercase tracking-wider text-mute">Why this label</div>
        <ul className="mt-2 space-y-1 text-sm">
          {e.trust_reasons.map((r) => (
            <li key={r} className="flex gap-2">
              <Icon name="check" className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold" />
              {r}
            </li>
          ))}
        </ul>
      </div>

      <div className="mt-4">
        <div className="text-xs uppercase tracking-wider text-mute">Sources</div>
        <ul className="mt-2 space-y-2">
          {e.sources.map((src) => (
            <li key={src.url}>
              <a href={src.url} target="_blank" rel="noreferrer" className="flex items-center justify-between gap-2 rounded-lg bg-night/40 px-3 py-2 text-sm ring-1 ring-ink/[0.06] hover:ring-gold/30">
                <span>
                  {src.outlet}
                  <span className="block text-[11px] text-faint">
                    {src.source_type === "official_press_note" ? "Official press note" : "News"} · {fmtDate(src.published_at)}
                  </span>
                </span>
                <Icon name="external" className="h-3.5 w-3.5 text-mute" />
              </a>
            </li>
          ))}
        </ul>
      </div>

      <button
        onClick={() => toggleFollow(e.station_id)}
        className={`mt-5 w-full rounded-full py-2.5 text-sm ring-1 transition ${followed ? "bg-gold/10 text-gold ring-gold/30" : "bg-gold text-night ring-gold"}`}
      >
        {followed ? `${t("following")} · ${e.police_station}` : `${t("follow")} · ${e.police_station}`}
      </button>
      <p className="mt-3 text-[11px] text-faint">No names of accused, victims or relatives are stored. Summaries are news-derived, not official.</p>
    </div>
  );
}
