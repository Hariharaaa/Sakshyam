// Console data: REAL backend data by default, simulated generator only as an offline fallback.
//
// Source of truth: the Sakshyam backend's GET /ui/data, which returns these exact exports built from the
// trust pipeline's events and alerts (Supabase), the reviews table and official figures.
// `npm run sync-data` saves that response to ./live-data.json (also the offline backup for the demo).
// Set NEXT_PUBLIC_DATA_SOURCE=simulated to fall back to the in-browser generator in ./simulated.ts.
//
// Every record carries its data_label (MOCK, replayed_news, replayed_official, live). Screens show
// DATA_SOURCE.short instead of a fixed "Simulated" pill, so the label always matches the data.
import live from "./live-data.json";
import * as sim from "./simulated";

export type {
  Commissionerate, EvidenceLabel, Precision, SourceType, Source, CrimeEvent, Station, WeekPoint,
  CheckStatus, PassportCheck, Alert, Decision, Review, ProtectedData, OfficialTable, OfficialRow,
} from "./simulated";
import type { Alert, Commissionerate, CrimeEvent, OfficialTable, ProtectedData, Review, Station, WeekPoint } from "./simulated";

interface LiveData {
  meta: { dataset: string; data_labels: string[]; data_label_text: string[]; show_mock_banner: boolean;
          generated_at: string; map_attribution: string; alert_level: string[] };
  CONFIG: typeof sim.CONFIG;
  STATIONS: Station[];
  COMMISSIONERATES: typeof sim.COMMISSIONERATES;
  WEEKS: typeof sim.WEEKS;
  CURRENT_WEEK: number;
  EVENTS: CrimeEvent[];
  SERIES: { stations: Record<string, Omit<WeekPoint, "label">[] & WeekPoint[]>; commissionerates: Record<string, WeekPoint[]> };
  COVERAGE: Record<string, { articles: number; ratio: number; low: boolean }>;
  ALERTS: Alert[];
  REVIEWS: Record<string, Review>;
  OFFICIAL: typeof sim.OFFICIAL;
  PROTECTED?: ProtectedData;
  OFFICIAL_TABLE?: OfficialTable;
}

const LIVE = live as unknown as Partial<LiveData>;
const useSimulated = process.env.NEXT_PUBLIC_DATA_SOURCE === "simulated" || !LIVE.EVENTS;
const D = LIVE as LiveData;

/** What the data on screen is. Use `short` wherever the console used to say "Simulated data". */
export const DATA_SOURCE = useSimulated
  ? { simulated: true, isMock: true, short: "Simulated data", long: "Simulated in the browser (offline fallback)", generatedAt: null as string | null, attribution: "" }
  : {
      simulated: false,
      isMock: D.meta.show_mock_banner,
      short: D.meta.data_labels.length === 1 ? shortLabel(D.meta.data_labels[0]) : "Mixed data",
      long: D.meta.data_label_text.join(" + "),
      generatedAt: D.meta.generated_at,
      attribution: D.meta.map_attribution,
    };

function shortLabel(l: string) {
  return ({ MOCK: "MOCK data", replayed_news: "Replayed news", replayed_official: "Replayed official", live: "Live news" } as Record<string, string>)[l] ?? l;
}

export const API_BASE = process.env.NEXT_PUBLIC_SAKSHYAM_API ?? "http://localhost:8000";

export const CONFIG = useSimulated ? sim.CONFIG : D.CONFIG;
export const STATIONS: Station[] = useSimulated ? sim.STATIONS : D.STATIONS;
export const stationById = Object.fromEntries(STATIONS.map((s) => [s.id, s])) as Record<string, Station>;
export const COMMISSIONERATES = useSimulated ? sim.COMMISSIONERATES : D.COMMISSIONERATES;
export const WEEKS = useSimulated ? sim.WEEKS : D.WEEKS;
export const CURRENT_WEEK = useSimulated ? sim.CURRENT_WEEK : D.CURRENT_WEEK;
export const OUTLETS = sim.OUTLETS;
export const EVENTS: CrimeEvent[] = useSimulated ? sim.EVENTS : D.EVENTS;

/** Unverified and debunked events are shown but never counted toward an alert. */
export const countable = sim.countable;

const emptySeries = (): WeekPoint[] =>
  WEEKS.map((w) => ({ week: w.index, label: w.label, count: 0, baseline: null, p: null, surge: false }));
export const seriesForStation = (id: string): WeekPoint[] =>
  useSimulated ? sim.seriesForStation(id) : (D.SERIES.stations[id] as WeekPoint[]) ?? emptySeries();
export const seriesForCommissionerate = (c: Commissionerate): WeekPoint[] =>
  useSimulated ? sim.seriesForCommissionerate(c) : D.SERIES.commissionerates[c] ?? emptySeries();

/** Low data, never "safe". */
export const coverage = (stationId: string) =>
  useSimulated ? sim.coverage(stationId) : D.COVERAGE[stationId] ?? { articles: 0, ratio: 0, low: true };

export const ALERTS: Alert[] = useSimulated ? sim.ALERTS : D.ALERTS;
/** Decisions already recorded on the server (reviews table). The session merges these with local ones. */
export const REVIEW_FIXTURES: Record<string, Review> = useSimulated ? sim.REVIEW_FIXTURES : D.REVIEWS ?? {};
export const OFFICIAL = useSimulated ? sim.OFFICIAL : { ...sim.OFFICIAL, ...D.OFFICIAL };

/** POCSO / domestic violence: official aggregates only. Small counts arrive from the server as null. */
export const PROTECTED: ProtectedData = useSimulated || !D.PROTECTED ? sim.PROTECTED : D.PROTECTED;

/** Official yearly totals for narcotics and organised crime (state: real, pending verification; areas: MOCK). */
export const OFFICIAL_TABLE: OfficialTable = useSimulated || !D.OFFICIAL_TABLE ? sim.OFFICIAL_TABLE : D.OFFICIAL_TABLE;
