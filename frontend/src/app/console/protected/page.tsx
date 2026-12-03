"use client";
import { OFFICIAL_TABLE } from "@/lib/data";
import { Card, PageHeader } from "@/components/ui";
import { Icon } from "@/components/icons";

// Official yearly totals for narcotics and organised crime, from the backend (GET /ui/data -> OFFICIAL_TABLE).
// Statewide rows: Telangana three-year crime review (as reported), pending verification.
// Commissionerate rows: MOCK until verified official figures arrive. Every row is labelled.
const T = OFFICIAL_TABLE;
const ACCENT: Record<string, { bar: string; soft: string; text: string }> = {
  narcotics: { bar: "#2f62d0", soft: "rgba(47,98,208,0.10)", text: "#2f62d0" },
  organised_crime: { bar: "#6b4fbb", soft: "rgba(107,79,187,0.10)", text: "#6b4fbb" },
};

function Bars({ values, color }: { values: (number | null)[]; color: string }) {
  const max = Math.max(1, ...values.map((v) => v ?? 0));
  return (
    <div className="flex h-10 items-end gap-1" aria-hidden>
      {values.map((v, i) => (
        <div key={i} className="w-3 rounded-sm" style={{ height: v == null ? 3 : `${Math.max(6, (v / max) * 100)}%`, background: v == null ? "#d6d3cd" : color, opacity: v == null ? 1 : 0.4 + (0.6 * (i + 1)) / values.length }} />
      ))}
    </div>
  );
}

export default function OfficialFiguresPage() {
  return (
    <>
      <PageHeader
        title="Official figures"
        sub="Yearly official totals for narcotics and organised crime, by area. Kept separate from the news-derived counts on the map, so the two can be compared but never mixed."
      />

      <div className="mb-4 flex gap-2 rounded-xl bg-peach/10 p-3 text-xs text-peach ring-1 ring-peach/25">
        <Icon name="info" className="h-4 w-4 shrink-0" />
        Telangana rows: from news coverage of the official three-year review, pending verification. Commissionerate rows: MOCK (made-up) until verified figures are loaded.
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {Object.entries(T.categories).map(([k, c]) => {
          const a = ACCENT[k] ?? ACCENT.narcotics;
          return (
            <Card key={k} className="p-5">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-display text-2xl" style={{ color: a.text }}>{c.title}</h2>
              </div>
              <table className="mt-4 w-full text-sm">
                <thead className="text-left text-xs text-faint">
                  <tr>
                    <th className="pb-2 font-normal">Area</th>
                    {T.periods.map((y) => (
                      <th key={y} className="pb-2 text-right font-normal">{y}</th>
                    ))}
                    <th className="pb-2 text-right font-normal">Change</th>
                    <th className="pb-2 pl-4 font-normal">Trend</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink/[0.06]">
                  {c.rows.map((r) => (
                    <tr key={r.area} style={r.area === "Telangana" ? { background: a.soft } : undefined}>
                      <td className="py-2.5 pl-1">
                        <div className={r.area === "Telangana" ? "font-medium" : ""}>{r.area}</div>
                        <span className={`mt-0.5 inline-block rounded px-1.5 text-[10px] uppercase tracking-wide ${r.is_mock ? "bg-peach/15 text-peach" : "bg-ok/10 text-ok"}`}>
                          {r.is_mock ? "Mock" : r.verified ? "Official" : "Official · pending check"}
                        </span>
                      </td>
                      {r.values.map((v, i) => (
                        <td key={i} className="text-right tabular-nums">
                          {v == null ? <span className="text-faint" title="No figure for this year">n/a</span> : v.toLocaleString("en-IN")}
                        </td>
                      ))}
                      <td className="text-right font-medium tabular-nums" style={{ color: a.text }}>{r.change ?? "—"}</td>
                      <td className="pl-4">
                        <Bars values={r.values} color={a.bar} />
                      </td>
                    </tr>
                  ))}
                  {c.rows.length === 0 && (
                    <tr>
                      <td colSpan={T.periods.length + 3} className="py-3 text-mute">No figures loaded yet.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </Card>
          );
        })}
      </div>

      <Card className="mt-4 p-5 text-sm text-mute">
        <h2 className="font-display text-2xl text-ink">How to read this</h2>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {[
            "Official figures are entered with their source and period; they are never added to news-derived counts.",
            "\"Pending check\" means the number comes from news coverage of an official review and still needs confirming against the original release.",
            "Mock rows are made up for the demo and are labelled on every row.",
            "Change compares the first and last year shown; a large jump from a small base (organised crime) is real but should be read with care.",
          ].map((x) => (
            <li key={x} className="flex gap-2">
              <Icon name="info" className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold" />
              {x}
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-faint">
          Sources:{" "}
          {[...new Set(Object.values(T.categories).flatMap((c) => c.rows.map((r) => r.source)))].join("; ") || "none loaded"}
        </p>
      </Card>
    </>
  );
}
