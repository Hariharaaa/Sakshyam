"use client";
import Link from "next/link";
import { ALERTS, COMMISSIONERATES, CURRENT_WEEK, STATIONS, WEEKS, coverage, seriesForStation, stationById } from "@/lib/data";
import { toggleFollow, useSession } from "@/lib/session";
import { useT } from "@/lib/i18n";
import { Card, LandmarkIcon, PageHeader, Sparkline, fmtDate } from "@/components/ui";
import { Icon } from "@/components/icons";

export default function ZonesPage() {
  const s = useSession()!;
  const t = useT();
  const zones = s.followed.map((id) => stationById[id]).filter(Boolean);
  // Only approved alerts ever reach followed zones
  const followedComms = new Set(zones.map((z) => z.commissionerate));
  const feed = ALERTS.filter(
    (a) =>
      (s.followed.includes(a.station.id) || ((a.station as { area_level?: string }).area_level === "commissionerate" && followedComms.has(a.station.commissionerate))) &&
      s.reviews[a.id]?.decision === "approved",
  );

  return (
    <>
      <PageHeader title={t("zones")} sub="Stations you follow. You are notified in-app only when an analyst approves an alert here." />
      <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
        <div className="grid content-start gap-3 sm:grid-cols-2">
          {zones.map((st) => {
            const series = seriesForStation(st.id);
            const cov = coverage(st.id);
            return (
              <Card key={st.id} className="p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-gold/10 text-gold">
                      <LandmarkIcon c={st.commissionerate} className="h-5 w-5" />
                    </span>
                    <div>
                      <div className="font-medium">{st.name}</div>
                      <div className="text-[11px] text-mute">{st.commissionerate}</div>
                    </div>
                  </div>
                  <button onClick={() => toggleFollow(st.id)} className="rounded-full px-2.5 py-1 text-[11px] text-mute ring-1 ring-ink/10 hover:text-ink">
                    Unfollow
                  </button>
                </div>
                <div className="mt-3 flex items-end justify-between gap-3">
                  <div>
                    <div className="font-display text-3xl">{series[CURRENT_WEEK].count}</div>
                    <div className="text-[11px] text-mute">{t("thisWeek")}</div>
                  </div>
                  <div className="w-36 text-gold">
                    <Sparkline values={series.slice(-12).map((p) => p.count)} />
                  </div>
                </div>
                {cov.low && <div className="mt-2 rounded-lg bg-ev-unverified/10 px-2 py-1 text-[11px] text-ev-unverified">Low data: quiet here means unknown, not safe</div>}
              </Card>
            );
          })}
          <Card className="p-4 sm:col-span-2">
            <label className="text-xs text-mute" htmlFor="add-zone">
              Follow another station
            </label>
            <select
              id="add-zone"
              value=""
              onChange={(e) => e.target.value && toggleFollow(e.target.value)}
              className="mt-2 w-full rounded-lg bg-night/60 px-3 py-2 text-sm ring-1 ring-ink/10"
            >
              <option value="">Choose a police station…</option>
              {COMMISSIONERATES.map((c) => (
                <optgroup key={c.id} label={c.id}>
                  {STATIONS.filter((x) => x.commissionerate === c.id && !s.followed.includes(x.id)).map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </Card>
        </div>

        <Card className="p-5">
          <h2 className="font-display text-2xl">Approved alerts</h2>
          <ul className="mt-3 space-y-3">
            {feed.map((a) => (
              <li key={a.id} className="rounded-xl bg-night/40 p-3 ring-1 ring-ink/[0.06]">
                <div className="text-sm font-medium">Rise in reported incidents near {a.station.name.replace(" PS", "")}</div>
                <div className="text-[11px] text-mute">
                  Week of {WEEKS[a.week].label} · approved {fmtDate(s.reviews[a.id].at)}
                </div>
                <p className="mt-2 text-xs text-ink/80">“{s.reviews[a.id].reason}”</p>
                <Link href={`/console/alerts#${a.id}`} className="mt-2 inline-flex items-center gap-1 text-xs text-gold hover:underline">
                  See the Passport <Icon name="arrow" className="h-3 w-3" />
                </Link>
              </li>
            ))}
            {feed.length === 0 && <li className="text-sm text-mute">No approved alerts in your zones yet.</li>}
          </ul>
          <p className="mt-4 text-[11px] text-faint">Telegram delivery is planned; alerts are in-app only for now.</p>
        </Card>
      </div>
    </>
  );
}
