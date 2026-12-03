"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { PixelMark, SirenBlobs, Wordmark } from "@/components/sky-hero";
import { Icon, type IconName } from "@/components/icons";
import { LangToggle } from "@/components/ui";
import { ALERTS, CURRENT_WEEK, DATA_SOURCE } from "@/lib/data";
import { ACCESS, signOut, useSession, type PageKey } from "@/lib/session";
import { useT } from "@/lib/i18n";

// Ordered by how often an officer needs them during a shift.
const NAV: { key: PageKey; href: string; icon: IconName }[] = [
  { key: "dashboard", href: "/console", icon: "dashboard" },
  { key: "map", href: "/console/map", icon: "map" },
  { key: "alerts", href: "/console/alerts", icon: "shield" },
  { key: "zones", href: "/console/zones", icon: "bookmark" },
  { key: "trends", href: "/console/trends", icon: "chart" },
  { key: "replay", href: "/console/replay", icon: "replay" },
  { key: "protected", href: "/console/protected", icon: "calendar" },
];

const ROLE_LABEL = { sho: "SHO", analyst: "Analyst", commissioner: "Commissioner" };

export default function ConsoleShell({ children }: { children: ReactNode }) {
  const s = useSession();
  const path = usePathname();
  const router = useRouter();
  const t = useT();

  useEffect(() => {
    if (s && !s.officer) router.replace("/login");
  }, [s, router]);

  if (!s?.officer) return <div className="grid min-h-[100svh] place-items-center text-sm text-mute">Loading…</div>;

  const o = s.officer;
  const nav = NAV.filter((n) => ACCESS[n.key].includes(o.role));
  const current = [...NAV].reverse().find((n) => path === n.href || path.startsWith(n.href + "/"));
  const allowed = !current || ACCESS[current.key].includes(o.role);
  const isActive = (href: string) => current?.href === href;
  // SHOs only ever see approved alerts, so their badge counts those
  const openAlerts = ALERTS.filter((a) => a.week === CURRENT_WEEK && (o.role === "sho" ? s.reviews[a.id]?.decision === "approved" : !s.reviews[a.id])).length;
  const initials = o.name
    .split(" ")
    .map((w) => w[0])
    .join("")
    .slice(-2);

  return (
    <div className="console axiom relative isolate min-h-[100svh] p-2 sm:p-3">
      {/* same animated red–blue frame as the landing page, fixed behind the app */}
      <div aria-hidden className="siren-bg fixed inset-0 -z-10 overflow-hidden">
        <SirenBlobs />
      </div>

      <div className="flex gap-2">
        <aside className="sticky top-3 hidden h-[calc(100svh-1.5rem)] w-64 shrink-0 flex-col overflow-y-auto rounded-[6px] bg-white p-5 lg:flex">
          <Link href="/" className="flex items-center justify-between">
            <Wordmark className="text-[31px] text-[#020b1f]" />
            <PixelMark />
          </Link>
          <div className="mt-1 font-axmono text-[10px] uppercase tracking-[0.04em] text-[#020b1f]/50">Police console</div>

          <div className="mt-8 font-axmono text-[11px] uppercase text-[#020b1f]/50">Menu</div>
          <nav className="mt-2 flex flex-col gap-1">
            {nav.map((n) => (
              <Link
                key={n.key}
                href={n.href}
                className={`flex items-center gap-3 rounded-[4px] px-3 py-2.5 text-[14px] transition ${isActive(n.href) ? "bg-[#020b1f] font-medium text-white" : "text-[#020b1f]/70 hover:bg-[#020b1f]/[0.05] hover:text-[#020b1f]"}`}
              >
                <Icon name={n.icon} className="h-[17px] w-[17px]" />
                {t(n.key)}
                {n.key === "alerts" && openAlerts > 0 && (
                  <span className={`ml-auto rounded-[3px] px-1.5 py-0.5 font-axmono text-[10px] ${isActive(n.href) ? "bg-white text-[#020b1f]" : "bg-[#d81f33] text-white"}`}>{openAlerts}</span>
                )}
              </Link>
            ))}
          </nav>

          <div className="mt-8 font-axmono text-[11px] uppercase text-[#020b1f]/50">General</div>
          <div className="mt-2 flex flex-col gap-1 text-[14px] text-[#020b1f]/70">
            <div className="flex items-center justify-between rounded-[4px] px-3 py-2">
              <span className="flex items-center gap-3">
                <Icon name="lang" className="h-[17px] w-[17px]" /> Language
              </span>
              <LangToggle />
            </div>
            <Link href="/login" className="flex items-center gap-3 rounded-[4px] px-3 py-2.5 transition hover:bg-[#020b1f]/[0.05] hover:text-[#020b1f]">
              <Icon name="user" className="h-[17px] w-[17px]" />
              Switch role
            </Link>
            <button
              onClick={() => {
                signOut();
                router.push("/");
              }}
              className="flex items-center gap-3 rounded-[4px] px-3 py-2.5 text-left transition hover:bg-[#020b1f]/[0.05] hover:text-[#020b1f]"
            >
              <Icon name="logout" className="h-[17px] w-[17px]" />
              {t("signOut")}
            </button>
          </div>

          {/* map card in the siren style */}
          <Link href="/console/map" className="siren-bg group relative isolate mt-auto block overflow-hidden rounded-[4px] p-4 pt-20 text-white">
            <SirenBlobs />
            <div className="font-axmono text-[13px] uppercase">Live safety map</div>
            <div className="mt-1 text-xs text-white/80">Narcotics · three commissionerates</div>
            <span className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-[3px] bg-white py-2 font-axmono text-[11px] uppercase text-[#020b1f]">
              Open map <Icon name="upright" className="h-3.5 w-3.5 transition group-hover:rotate-45" />
            </span>
          </Link>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col gap-2">
          <header className="on-photo sticky top-2 z-30 rounded-[6px] bg-white/10 text-white ring-1 ring-white/15 backdrop-blur-md sm:top-3">
            <div className="flex h-14 items-center justify-between gap-3 px-4 sm:px-5">
              <Link href="/console" className="flex items-center gap-2 lg:hidden">
                <Wordmark className="text-[27px]" />
              </Link>
              <div className="hidden items-center gap-2 font-axsans text-[13px] font-semibold lg:flex">
                <Icon name="map" className="h-4 w-4" />
                {o.commissionerate} Commissionerate · {t("narcotics")}
              </div>
              <div className="flex items-center gap-2 sm:gap-3">
                <span className="hidden rounded-[3px] bg-white/15 px-2.5 py-1 font-axmono text-[10px] uppercase tracking-[0.04em] md:inline-flex" title={DATA_SOURCE.long}>{DATA_SOURCE.simulated ? t("simulated") : DATA_SOURCE.short}</span>
                <span className="lg:hidden">
                  <LangToggle />
                </span>
                <Link href="/console/alerts" aria-label={`${openAlerts} alerts`} className="relative flex h-9 w-9 items-center justify-center rounded-[4px] bg-white/15 transition hover:bg-white/25">
                  <Icon name="bell" className="h-[17px] w-[17px]" />
                  {openAlerts > 0 && <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-[#ff2d3d]" />}
                </Link>
                <div className="flex items-center gap-3 border-l border-white/20 pl-3">
                  <span className="flex h-9 w-9 items-center justify-center rounded-[4px] bg-white font-axmono text-xs text-[#020b1f]">{initials}</span>
                  <div className="hidden leading-tight sm:block">
                    <div className="text-sm font-medium">{o.name}</div>
                    <div className="text-xs text-white/75">
                      {ROLE_LABEL[o.role]} · {o.unit}
                    </div>
                  </div>
                </div>
              </div>
            </div>
            <nav className="flex gap-1 overflow-x-auto px-3 pb-2 lg:hidden">
              {nav.map((n) => (
                <Link
                  key={n.key}
                  href={n.href}
                  className={`flex shrink-0 items-center gap-1.5 rounded-[3px] px-3 py-1.5 text-xs ${isActive(n.href) ? "bg-white text-[#020b1f]" : "text-white/80"}`}
                >
                  <Icon name={n.icon} className="h-3.5 w-3.5" />
                  {t(n.key)}
                </Link>
              ))}
            </nav>
          </header>
          <main className="min-h-[calc(100svh-6rem)] rounded-[6px] bg-night px-3 py-6 sm:px-6">
            {allowed ? (
              children
            ) : (
              <div className="mx-auto mt-20 max-w-md text-center">
                <Icon name="lock" className="mx-auto h-8 w-8 text-faint" />
                <p className="mt-3 text-mute">{t("noAccess")}</p>
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}
