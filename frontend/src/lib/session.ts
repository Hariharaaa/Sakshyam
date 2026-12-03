"use client";
// Demo session: role, language, followed zones and review decisions, kept in localStorage.
// This is NOT real authentication. Role checks here only hide screens; real login and
// server-side access control are on the roadmap.
import { useSyncExternalStore } from "react";
import { DATA_SOURCE, REVIEW_FIXTURES, type Review } from "./data";
import { registerPasskey, revokeSession, signInWithPasskey } from "./passkey";

export type Role = "sho" | "analyst" | "commissioner";
export type Lang = "en" | "te";

export interface Officer {
  id: string;
  role: Role;
  name: string;
  rank: string;
  unit: string;
  stationId: string | null;
  commissionerate: "Hyderabad" | "Cyberabad" | "Warangal";
  defaultZones: string[];
}

// Fictional demo profiles. Not real officers.
export const OFFICERS: Officer[] = [
  { id: "sho-demo", role: "sho", name: "S. Ravi Kumar", rank: "Inspector", unit: "SHO, Gachibowli PS", stationId: "gachibowli", commissionerate: "Cyberabad", defaultZones: ["gachibowli", "madhapur", "raidurgam"] },
  { id: "analyst-demo", role: "analyst", name: "N. Ayesha", rank: "Crime Analyst", unit: "Cyberabad Command & Control Centre", stationId: null, commissionerate: "Cyberabad", defaultZones: ["gachibowli", "madhapur", "kukatpally", "hanamkonda"] },
  { id: "cp-demo", role: "commissioner", name: "D. Prakash Rao", rank: "Addl. Commissioner (Crimes)", unit: "Commissionerate HQ", stationId: null, commissionerate: "Hyderabad", defaultZones: ["charminar", "gachibowli", "hanamkonda"] },
];

export type PageKey = "dashboard" | "map" | "alerts" | "zones" | "trends" | "replay" | "protected";
export const ACCESS: Record<PageKey, Role[]> = {
  dashboard: ["sho", "analyst", "commissioner"],
  map: ["sho", "analyst", "commissioner"],
  alerts: ["sho", "analyst", "commissioner"],
  zones: ["sho", "analyst", "commissioner"],
  trends: ["sho", "analyst", "commissioner"],
  replay: ["analyst", "commissioner"],
  protected: ["sho", "analyst", "commissioner"], // official figures: no sensitive data, every role
};
export const canReview = (r: Role) => r === "analyst";

interface State {
  officerId: string | null;
  lang: Lang;
  followed: string[];
  reviews: Record<string, Review>;
  sync: Record<string, ReviewSync>;
  /** Passkey (fingerprint) session from the backend; null for the demo sign-in. */
  auth: { token: string; officerId: string; expiresAt: string } | null;
}
const KEY = DATA_SOURCE.simulated ? "sakshyam.demo.v1" : "sakshyam.live.v1";
// Separate storage per data source, so simulated-demo decisions never mix with real ones.
const DEFAULT: State = { officerId: null, lang: "en", followed: [], reviews: REVIEW_FIXTURES, sync: {}, auth: null };

let cache: State | null = null;
const listeners = new Set<() => void>();

function read(): State {
  if (cache) return cache;
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    // Live data: the server (reviews table) is the record of decisions, so local copies are not trusted.
    const auth = saved.auth && Date.parse(saved.auth.expiresAt) > Date.now() ? saved.auth : null; // drop expired sessions
    cache = { ...DEFAULT, ...saved, auth, sync: {}, reviews: DATA_SOURCE.simulated ? { ...REVIEW_FIXTURES, ...saved.reviews } : { ...REVIEW_FIXTURES } };
    if (typeof window !== "undefined") queueMicrotask(refreshReviews);
  } catch {
    cache = DEFAULT;
  }
  return cache!;
}

export function update(patch: Partial<State> | ((s: State) => Partial<State>)) {
  const cur = read();
  cache = { ...cur, ...(typeof patch === "function" ? patch(cur) : patch) };
  try {
    localStorage.setItem(KEY, JSON.stringify(cache));
  } catch {
    /* private mode: keep in memory only */
  }
  listeners.forEach((l) => l());
}

const subscribe = (l: () => void) => {
  listeners.add(l);
  return () => listeners.delete(l);
};

/** null during server render and the first hydration pass. */
export function useSession() {
  const s = useSyncExternalStore(subscribe, read, () => null);
  if (!s) return null;
  const officer = OFFICERS.find((o) => o.id === s.officerId) ?? null;
  return { ...s, officer };
}

export function signIn(officerId: string) {
  const o = OFFICERS.find((x) => x.id === officerId)!;
  // Demo sign-in: end any fingerprint session first, so decisions are never sent under another officer's identity.
  const a = read().auth;
  if (a) void revokeSession(a.token);
  update({ officerId, followed: o.defaultZones, auth: null });
}
export function signOut() {
  const a = read().auth;
  if (a) void revokeSession(a.token); // end the server session too
  update({ officerId: null, auth: null });
}

/** Sign in with this laptop's passkey (Windows Hello fingerprint / face / PIN). */
export async function passkeySignIn(officerId: string) {
  const s = await signInWithPasskey(officerId);
  const o = OFFICERS.find((x) => x.id === officerId)!;
  update({ officerId, followed: o.defaultZones, auth: { token: s.token, officerId, expiresAt: s.expires_at } });
}

export const passkeySetup = (officerId: string) => registerPasskey(officerId);
/** "Login" on the website: keep the current demo officer, or sign in as the analyst (sees the most). */
export function enterConsole() {
  if (!read().officerId) signIn("analyst-demo");
}
export const setLang = (lang: Lang) => update({ lang });
export const toggleFollow = (stationId: string) =>
  update((s) => ({ followed: s.followed.includes(stationId) ? s.followed.filter((x) => x !== stationId) : [...s.followed, stationId] }));
// ---------- reviews: recorded on the backend (reviews table, append-only), mirrored here ----------
// The reviewer token is a demo-level shared secret: anything in NEXT_PUBLIC_* is visible in the browser.
// Real login and server-side roles are roadmap.
const API = process.env.NEXT_PUBLIC_SAKSHYAM_API ?? "http://localhost:8000";
const REVIEWER_TOKEN = process.env.NEXT_PUBLIC_REVIEWER_TOKEN ?? "";
const TO_API = { approved: "approve", rejected: "reject", held: "hold" } as const;

export type ReviewSync = { state: "saving" | "saved" | "failed"; message?: string };

export function saveReview(alertId: string, r: Review) {
  if (DATA_SOURCE.simulated) {
    update((s) => ({ reviews: { ...s.reviews, [alertId]: r } }));
    return;
  }
  const o = OFFICERS.find((x) => x.id === read().officerId);
  // Role label, not a personal name: the backend never stores officers' names.
  const reviewer = o ? `${o.rank}, ${o.unit} (demo)` : "Reviewer (demo)";
  update((s) => ({ reviews: { ...s.reviews, [alertId]: { ...r, reviewer } }, sync: { ...s.sync, [alertId]: { state: "saving" } } }));
  fetch(`${API}/alerts/${encodeURIComponent(alertId)}/review?view=police`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(read().auth ? { Authorization: `Bearer ${read().auth!.token}` } : REVIEWER_TOKEN ? { "X-Reviewer-Token": REVIEWER_TOKEN } : {}),
    },
    body: JSON.stringify({ decision: TO_API[r.decision], reason: r.reason, reviewer }),
  })
    .then(async (res) => {
      if (res.ok) {
        update((s) => ({ sync: { ...s.sync, [alertId]: { state: "saved" } } }));
        return;
      }
      const body = await res.json().catch(() => ({}));
      let message = typeof body.detail === "string" ? body.detail : `HTTP ${res.status}`;
      if (res.status === 401 && read().auth) {
        // Fingerprint session expired or was signed out elsewhere: drop it and say so plainly.
        update({ auth: null });
        message = "Your fingerprint session has expired. Sign in again with your fingerprint.";
      }
      // Not recorded on the server: take the local decision back so the screen never shows an unsaved decision.
      update((s) => {
        const rest = { ...s.reviews };
        delete rest[alertId];
        return { reviews: rest, sync: { ...s.sync, [alertId]: { state: "failed", message } } };
      });
    })
    .catch(() => {
      update((s) => {
        const rest = { ...s.reviews };
        delete rest[alertId];
        return { reviews: rest, sync: { ...s.sync, [alertId]: { state: "failed", message: "Backend not reachable; decision not recorded." } } };
      });
    });
}

/** Load decisions already recorded on the server (other reviewers, earlier sessions). */
export function refreshReviews() {
  if (DATA_SOURCE.simulated) return;
  fetch(`${API}/ui/reviews`)
    .then((res) => (res.ok ? res.json() : null))
    .then((server: Record<string, Review> | null) => {
      if (server) update((s) => ({ reviews: { ...s.reviews, ...server } }));
    })
    .catch(() => {
      /* offline: keep the reviews from live-data.json */
    });
}
