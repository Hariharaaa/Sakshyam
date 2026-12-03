"use client";
import { useState } from "react";
import { ALERTS, CONFIG, WEEKS, type Alert, type Decision } from "@/lib/data";
import { canReview, saveReview, useSession } from "@/lib/session";
import { useT } from "@/lib/i18n";
import { CHECK_TITLE, Card, EvidenceBadge, LandmarkIcon, PageHeader, StateChip, StatusChip, alertState, fmtDate } from "@/components/ui";
import { Icon } from "@/components/icons";

const TABS = ["Open", "Approved", "Rejected / on hold", "All"] as const;

export default function AlertsPage() {
  const s = useSession()!;
  const o = s.officer!;
  const reviewer = canReview(o.role);
  const visible = ALERTS.filter((a) => (o.role === "sho" ? s.reviews[a.id]?.decision === "approved" : true));

  // The console renders client-side only, so the URL hash (#ALT-...) is readable on first render.
  const [sel, setSel] = useState<string | null>(() => window.location.hash.slice(1) || null);
  const [tab, setTab] = useState<(typeof TABS)[number]>(sel ? "All" : o.role === "sho" ? "Approved" : "Open");

  const list = visible.filter((a) => {
    const d = s.reviews[a.id]?.decision;
    if (tab === "Open") return !d;
    if (tab === "Approved") return d === "approved";
    if (tab === "Rejected / on hold") return d === "rejected" || d === "held";
    return true;
  });
  const current = visible.find((a) => a.id === sel) ?? list[0];

  return (
    <>
      <PageHeader
        title="Alerts & Alert Passport"
        sub={
          o.role === "sho"
            ? "Alerts reach your station only after an analyst approves them."
            : "Every candidate surge carries its Passport. A failed check holds the alert; nothing is sent without a person's decision."
        }
      />
      <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
        <Card className="p-3">
          <div className="flex flex-wrap gap-1 p-1">
            {TABS.map((x) => (
              <button key={x} onClick={() => setTab(x)} className={`rounded-full px-3 py-1 text-xs ${tab === x ? "bg-gold/15 text-gold" : "text-mute hover:text-ink"}`}>
                {x}
              </button>
            ))}
          </div>
          <ul className="mt-1 space-y-1.5">
            {list.map((a) => (
              <li key={a.id}>
                <button
                  onClick={() => setSel(a.id)}
                  className={`w-full rounded-xl p-3 text-left ring-1 transition ${current?.id === a.id ? "bg-gold/[0.07] ring-gold/40" : "ring-transparent hover:bg-ink/[0.03]"}`}
                >
                  <div className="flex items-center gap-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-night/60 text-gold">
                      <LandmarkIcon c={a.station.commissionerate} className="h-5 w-5" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium">{a.station.name}</div>
                      <div className="text-[11px] text-mute">
                        Week of {WEEKS[a.week].label} · {a.observed} vs ~{a.expected.toFixed(1)}
                      </div>
                    </div>
                  </div>
                  <div className="mt-2 flex items-center justify-between">
                    <StateChip a={a} review={s.reviews[a.id]} />
                    <span className="flex gap-0.5">
                      {a.checks
                        .filter((c) => c.status !== "info")
                        .map((c) => (
                          <span key={c.key} title={(CHECK_TITLE[c.key] ?? c.key)} className={`h-1.5 w-4 rounded-full ${c.status === "pass" ? "bg-ok" : c.status === "fail" ? "bg-rose" : "bg-peach"}`} />
                        ))}
                    </span>
                  </div>
                </button>
              </li>
            ))}
            {list.length === 0 && <li className="p-6 text-center text-sm text-mute">Nothing here.</li>}
          </ul>
        </Card>

        {current ? <AlertDetail key={current.id} a={current} reviewer={reviewer} /> : <Card className="p-8 text-sm text-mute">No alerts to show.</Card>}
      </div>
    </>
  );
}

function AlertDetail({ a, reviewer }: { a: Alert; reviewer: boolean }) {
  const s = useSession()!;
  const t = useT();
  const review = s.reviews[a.id];
  const [decision, setDecision] = useState<Decision>(a.verdict === "held" ? "held" : "approved");
  const [reason, setReason] = useState("");
  const blocked = decision === "approved" && a.verdict === "held";

  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="text-xs uppercase tracking-wider text-gold">
              {a.station.commissionerate} · {t("narcotics")}
            </div>
            <h2 className="mt-1 font-display text-3xl">Rise in reported incidents near {a.station.name.replace(" PS", "")}</h2>
            <p className="mt-1 text-sm text-mute">
              Week of {fmtDate(WEEKS[a.week].start)}: {a.observed} counted events where about {a.expected.toFixed(1)} is normal. Poisson p ={" "}
              {a.p < 0.001 ? a.p.toExponential(1) : a.p.toFixed(3)} (threshold {CONFIG.pThreshold}).
            </p>
          </div>
          <StateChip a={a} review={review} />
        </div>
      </Card>

      <Card className="p-5">
        <h3 className="font-display text-2xl">Alert Passport</h3>
        <ul className="mt-3 grid gap-3 md:grid-cols-2">
          {a.checks.map((c) => (
            <li key={c.key} className={`rounded-xl p-4 ring-1 ${c.status === "fail" ? "bg-rose/[0.06] ring-rose/20" : c.status === "flag" ? "bg-peach/[0.05] ring-peach/20" : "bg-night/40 ring-ink/[0.06]"}`}>
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">{(CHECK_TITLE[c.key] ?? c.key)}</span>
                <StatusChip status={c.status} />
              </div>
              <p className="mt-2 text-sm text-mute">{c.detail}</p>
            </li>
          ))}
          <li className="rounded-xl bg-night/40 p-4 ring-1 ring-ink/[0.06]">
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium">Review</span>
              <span className={`inline-flex rounded-full px-2 py-0.5 text-xs ring-1 ${alertState(a, review).c}`}>{review ? "Recorded" : "Pending"}</span>
            </div>
            <p className="mt-2 text-sm text-mute">
              {review ? `${review.decision[0].toUpperCase() + review.decision.slice(1)} by ${review.reviewer} on ${fmtDate(review.at)}: “${review.reason}”` : "Waiting for an analyst's decision and reason."}
            </p>
          </li>
        </ul>
      </Card>

      <div className="grid gap-4 xl:grid-cols-[1fr_380px]">
        <Card className="p-5">
          <h3 className="font-display text-2xl">Supporting events ({a.events.length})</h3>
          <ul className="mt-3 divide-y divide-ink/[0.06]">
            {a.events.map((e) => (
              <li key={e.event_id} className="flex flex-wrap items-start justify-between gap-2 py-3">
                <div className="min-w-0">
                  <div className="text-sm">{e.summary}</div>
                  <div className="text-[11px] text-faint">
                    {fmtDate(e.incident_date)} · {e.kind} · {e.report_count} reports, {e.independent_origins} origins · {e.sources.map((x) => x.outlet).join(", ")}
                    {e.denied && <span className="text-rose"> · denial on record</span>}
                  </div>
                </div>
                <EvidenceBadge label={e.evidence_label} />
              </li>
            ))}
          </ul>
        </Card>

        <Card className="p-5">
          <h3 className="font-display text-2xl">Decision</h3>
          {!reviewer ? (
            <p className="mt-2 text-sm text-mute">Only analysts and reviewers can record a decision. You can read the Passport and the evidence.</p>
          ) : review && s.sync?.[a.id]?.state === "saving" ? (
            <p className="mt-2 text-sm text-mute">Recording the decision on the server...</p>
          ) : review ? (
            <p className="mt-2 text-sm text-mute">A decision is recorded. Decisions are kept as a log and are not overwritten here.</p>
          ) : (
            <form
              className="mt-3 space-y-3"
              onSubmit={(ev) => {
                ev.preventDefault();
                saveReview(a.id, { decision, reason: reason.trim(), reviewer: s.officer!.name, at: new Date().toISOString() });
              }}
            >
              <div className="grid grid-cols-3 gap-1.5" role="radiogroup" aria-label="Decision">
                {(["approved", "held", "rejected"] as const).map((d) => (
                  <button
                    type="button"
                    role="radio"
                    aria-checked={decision === d}
                    key={d}
                    onClick={() => setDecision(d)}
                    className={`rounded-lg py-2 text-sm ring-1 ${decision === d ? "bg-gold/15 text-gold ring-gold/40" : "text-mute ring-ink/10"}`}
                  >
                    {d === "approved" ? t("approve") : d === "held" ? t("hold") : t("reject")}
                  </button>
                ))}
              </div>
              <label className="block text-xs text-mute" htmlFor="reason">
                Reason (required, recorded with your name)
              </label>
              <textarea
                id="reason"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                rows={4}
                className="w-full rounded-lg bg-night/60 p-3 text-sm ring-1 ring-ink/10 outline-none focus:ring-gold/50"
                placeholder="e.g. Three independent outlets and a press note agree; forward to the station."
              />
              {s.sync?.[a.id]?.state === "failed" && (
                <p className="flex gap-2 text-xs text-rose">
                  <Icon name="alert" className="h-4 w-4 shrink-0" /> Not recorded: {s.sync[a.id].message}
                </p>
              )}
              {blocked && (
                <p className="flex gap-2 text-xs text-rose">
                  <Icon name="alert" className="h-4 w-4 shrink-0" /> A Passport check failed. Hold or reject it, or wait for more evidence.
                </p>
              )}
              <button
                disabled={reason.trim().length < 10 || blocked}
                className="w-full rounded-full bg-gold py-2.5 text-sm font-medium text-night transition enabled:hover:bg-peach disabled:opacity-40"
              >
                Record decision
              </button>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}
