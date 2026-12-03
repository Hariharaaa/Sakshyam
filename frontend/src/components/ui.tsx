"use client";
import type { ReactNode } from "react";
import { DATA_SOURCE, type Alert, type CheckStatus, type Commissionerate, type EvidenceLabel, type Review } from "@/lib/data";
import { setLang, useSession } from "@/lib/session";
import { useT } from "@/lib/i18n";
import { Icon } from "./icons";
import { InView } from "./motion";
import { Charminar, CyberTowers, KalaThoranam } from "./landmarks";

export const EVIDENCE_COLOR: Record<EvidenceLabel, string> = {
  Unverified: "#7d8196",
  Reported: "#3d74c2",
  Corroborated: "#2e8558",
  "Officially confirmed": "#a8741f",
  Debunked: "#c0453f",
};
// Brighter evidence colours for the live map only (pins, rings, map filters); badges elsewhere keep EVIDENCE_COLOR
export const MAP_EVIDENCE_COLOR: Record<EvidenceLabel, string> = {
  Unverified: "#6b7280",
  Reported: "#2563eb",
  Corroborated: "#059669",
  "Officially confirmed": "#d97706",
  Debunked: "#dc2626",
};

export function Card({ className = "", children }: { className?: string; children: ReactNode }) {
  return <div className={`rounded-[6px] bg-panel ring-1 ring-ink/[0.07] ${className}`}>{children}</div>;
}

export function EvidenceBadge({ label }: { label: EvidenceLabel }) {
  const t = useT();
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs ring-1 ring-ink/10" style={{ color: EVIDENCE_COLOR[label] }}>
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: EVIDENCE_COLOR[label] }} />
      <span className={label === "Debunked" ? "line-through" : ""}>{t(label)}</span>
    </span>
  );
}

export function SimulatedPill() {
  const t = useT();
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-peach/10 px-2.5 py-1 text-[11px] font-medium uppercase tracking-wide text-peach ring-1 ring-peach/25">
      <Icon name="info" className="h-3 w-3" />
      {DATA_SOURCE.simulated ? t("simulated") : DATA_SOURCE.short}
    </span>
  );
}

const STATUS_STYLE: Record<CheckStatus, { c: string; icon: "check" | "x" | "alert" | "info"; label: string }> = {
  pass: { c: "text-ok bg-ok/10 ring-ok/25", icon: "check", label: "Passed" },
  fail: { c: "text-rose bg-rose/10 ring-rose/25", icon: "x", label: "Failed" },
  flag: { c: "text-peach bg-peach/10 ring-peach/25", icon: "alert", label: "Flagged" },
  info: { c: "text-mute bg-ink/5 ring-ink/10", icon: "info", label: "Info" },
};
export function StatusChip({ status }: { status: CheckStatus }) {
  const s = STATUS_STYLE[status];
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs ring-1 ${s.c}`}>
      <Icon name={s.icon} className="h-3 w-3" />
      {s.label}
    </span>
  );
}

export const CHECK_TITLE: Record<string, string> = {
  origin: "Origin",
  break: "Break-the-alert",
  crackdown: "Crime or crackdown",
  coverage: "Coverage",
  freshness: "Freshness & corrections",
  audience: "Audience",
  police_area: "Police area",
};

/** Combined state of an alert: Passport verdict, overridden by a recorded review. */
export function alertState(a: Alert, review?: Review) {
  if (review?.decision === "approved") return { label: "Approved", c: "text-ok bg-ok/10 ring-ok/25" };
  if (review?.decision === "rejected") return { label: "Rejected", c: "text-faint bg-ink/5 ring-ink/10" };
  if (review?.decision === "held") return { label: "On hold", c: "text-peach bg-peach/10 ring-peach/25" };
  if (a.verdict === "held") return { label: "Held by Passport", c: "text-rose bg-rose/10 ring-rose/25" };
  if (a.verdict === "attention") return { label: "Needs reviewer attention", c: "text-peach bg-peach/10 ring-peach/25" };
  return { label: "Ready for review", c: "text-gold bg-gold/10 ring-gold/25" };
}
export function StateChip({ a, review }: { a: Alert; review?: Review }) {
  const s = alertState(a, review);
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-xs ring-1 ${s.c}`}>{s.label}</span>;
}

export function LandmarkIcon({ c, className = "h-10 w-10" }: { c: Commissionerate; className?: string }) {
  const p = { className, windows: "var(--color-night)", hole: "var(--color-night)" };
  if (c === "Hyderabad") return <Charminar {...p} />;
  if (c === "Cyberabad") return <CyberTowers {...p} />;
  return <KalaThoranam {...p} />;
}

export function LangToggle() {
  const lang = useSession()?.lang ?? "en";
  return (
    <div className="inline-flex rounded-full bg-night/50 p-0.5 text-xs ring-1 ring-ink/10" role="group" aria-label="Language">
      {(["en", "te"] as const).map((l) => (
        <button
          key={l}
          onClick={() => setLang(l)}
          aria-pressed={lang === l}
          className={`rounded-full px-2.5 py-1 transition ${lang === l ? "bg-gold text-night" : "text-mute hover:text-ink"}`}
        >
          {l === "en" ? "EN" : "తెలుగు"}
        </button>
      ))}
    </div>
  );
}

export function PageHeader({ title, sub, right }: { title: string; sub?: string; right?: ReactNode }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="font-display text-4xl leading-none tracking-[-0.01em] text-ink sm:text-5xl">{title}</h1>
        {sub && <p className="mt-3 max-w-2xl text-sm leading-relaxed text-mute">{sub}</p>}
      </div>
      {right}
    </div>
  );
}

export const fmtDate = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export function Sparkline({ values, className = "h-10 w-full" }: { values: number[]; className?: string }) {
  const max = Math.max(1, ...values);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 100},${30 - (v / max) * 26}`).join(" ");
  return (
    <svg viewBox="0 0 100 32" preserveAspectRatio="none" className={className} aria-hidden>
      <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="1.6" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  );
}


/** Editorial section label: "01 —— Title". */
export function Eyebrow({ n, children }: { n: string; children: ReactNode }) {
  return (
    <InView className="flex items-center gap-3 font-mono text-[11px] uppercase tracking-[0.2em] text-mute">
      <span className="text-gold">{n}</span>
      <span className="draw-line h-px w-10 bg-gold/50" />
      {children}
    </InView>
  );
}

