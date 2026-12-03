"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { LangToggle } from "@/components/ui";
import { Icon } from "@/components/icons";
import { AsciiCloud, Badge3D, PixelMark, SirenBlobs, Wordmark } from "@/components/sky-hero";
import { OFFICERS, passkeySetup, passkeySignIn, signIn, type Role } from "@/lib/session";
import { passkeyStatus, passkeysSupported } from "@/lib/passkey";
import { useT } from "@/lib/i18n";

const ROLE_INFO: Record<Role, { title: string; can: string[] }> = {
  sho: { title: "Station House Officer", can: ["Own station and followed zones", "Approved alerts only", "Map, trends, event evidence"] },
  analyst: { title: "Analyst / Reviewer", can: ["Full Alert Passports", "Approve, reject or hold with a reason", "Replay and backtest"] },
  commissioner: { title: "Commissioner / ACP", can: ["All commissionerates", "Trends vs official figures", "Protected aggregate views (POCSO, DV)"] },
};

export default function Login() {
  const t = useT();
  const router = useRouter();
  const [sel, setSel] = useState(OFFICERS[0].id);
  // Passkey (Windows Hello fingerprint / face / PIN) state
  const [keys, setKeys] = useState<Record<string, number>>({});
  const [supported, setSupported] = useState(false);
  const [busy, setBusy] = useState<"" | "setup" | "signin">("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => {
    setSupported(passkeysSupported());
    passkeyStatus().then(setKeys);
  }, []);
  const hasKey = (keys[sel] ?? 0) > 0;

  async function doSetup() {
    setBusy("setup");
    setMsg(null);
    try {
      await passkeySetup(sel);
      setKeys(await passkeyStatus());
      setMsg({ ok: true, text: "Fingerprint set up for this profile. You can now sign in with it." });
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message });
    } finally {
      setBusy("");
    }
  }
  async function doSignIn() {
    setBusy("signin");
    setMsg(null);
    try {
      await passkeySignIn(sel);
      router.push("/console");
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message });
      setBusy("");
    }
  }

  return (
    <main className="axiom p-2 sm:p-4 lg:h-[100svh] lg:min-h-[720px]">
      <div className="siren-bg relative isolate grid h-full grid-cols-[minmax(0,1fr)] gap-2 overflow-hidden rounded-[18px] p-2 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.04fr)] lg:grid-rows-[auto_minmax(0,1fr)]">
        <SirenBlobs />

        {/* left top bar */}
        <div className="flex h-14 items-center justify-between rounded-[6px] bg-white px-5">
          <Link href="/" className="text-[#020b1f]">
            <Wordmark />
          </Link>
          <div className="flex items-center gap-3">
            <span className="lg:hidden">
              <LangToggle />
            </span>
            <PixelMark />
          </div>
        </div>

        {/* right bar */}
        <div className="relative z-20 hidden h-14 items-center justify-between rounded-[6px] bg-white/10 pl-6 pr-2 text-white ring-1 ring-white/10 backdrop-blur-sm lg:flex">
          <Link href="/" className="flex items-center gap-2 font-axsans text-[13px] font-semibold">
            <Icon name="arrow" className="h-4 w-4 rotate-180" /> Back to the site
          </Link>
          <div className="on-photo flex items-center gap-2">
            <LangToggle />
          </div>
        </div>

        {/* sign-in form */}
        <div className="flex flex-col overflow-y-auto rounded-[6px] bg-white">
          <div className="mx-auto my-auto w-full max-w-md px-6 py-12">
            <span className="blink3 flex justify-center gap-1.5" aria-hidden>
              <span className="h-2.5 w-2.5 bg-[#020b1f]" />
              <span className="h-2.5 w-2.5 bg-[#020b1f]" />
              <span className="h-2.5 w-2.5 bg-[#020b1f]" />
            </span>
            <h1 className="mt-8 text-center font-axmono text-[clamp(2.2rem,3.6vw,3.4rem)] uppercase leading-[0.98] tracking-[-0.05em] text-[#020b1f]">
              Police
              <span className="block font-axserif text-[1.12em] normal-case italic tracking-[-0.02em]">command</span>
              Sign in
            </h1>
            <p className="mx-auto mt-5 max-w-xs text-center text-[15px] leading-snug text-[#020b1f]/80">Choose a role. Each one sees only the screens and actions it is allowed.</p>

            <div className="mt-6 flex gap-2 rounded-[4px] bg-peach/10 p-3 text-xs text-peach ring-1 ring-peach/25">
              <Icon name="info" className="mt-0.5 h-4 w-4 shrink-0" />
              Fictional officer profiles. Sign in with this laptop's fingerprint (passkey, checked by the server), or use the demo button. Real officer accounts are on the roadmap.
            </div>

            <div className="mt-5 space-y-2.5" role="radiogroup" aria-label="Role">
              {OFFICERS.map((o) => {
                const info = ROLE_INFO[o.role];
                const on = sel === o.id;
                return (
                  <button
                    key={o.id}
                    role="radio"
                    aria-checked={on}
                    onClick={() => setSel(o.id)}
                    className={`w-full rounded-[4px] p-4 text-left ring-1 transition ${on ? "bg-[#020b1f] text-white ring-[#020b1f]" : "bg-white text-[#020b1f] ring-[#020b1f]/12 hover:ring-[#020b1f]/35"}`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className={`font-axmono text-[11px] uppercase tracking-[0.02em] ${on ? "text-white/70" : "text-[#020b1f]/60"}`}>{info.title}</div>
                        <div className="mt-1 font-medium">
                          {o.rank} {o.name}
                        </div>
                        <div className={`text-xs ${on ? "text-white/70" : "text-[#020b1f]/60"}`}>
                          {o.unit} · {o.commissionerate}
                        </div>
                      </div>
                      <span className={`mt-1 h-3 w-3 shrink-0 rotate-45 ${on ? "bg-white" : "ring-1 ring-[#020b1f]/30"}`} />
                    </div>
                    {on && (
                      <ul className="mt-3 flex flex-wrap gap-1.5">
                        {info.can.map((c) => (
                          <li key={c} className="rounded-[3px] bg-white/10 px-2 py-0.5 text-[11px] text-white/85">
                            {c}
                          </li>
                        ))}
                      </ul>
                    )}
                  </button>
                );
              })}
            </div>

            <button
              onClick={() => {
                signIn(sel);
                router.push("/console");
              }}
              data-magnetic
              className="mt-6 w-full rounded-[3px] bg-[#020b1f] px-7 py-4 font-axmono text-[13px] uppercase tracking-[0.02em] text-white transition hover:bg-[#2a6fc4]"
            >
              {t("enter")}
            </button>

            {/* Passkey sign-in: Windows Hello fingerprint, face or PIN on this laptop */}
            <div className="mt-4 rounded-[4px] p-4 ring-1 ring-[#020b1f]/12">
              <div className="flex items-center gap-2 font-axmono text-[11px] uppercase tracking-[0.02em] text-[#020b1f]/70">
                <Icon name="lock" className="h-3.5 w-3.5" /> Fingerprint sign-in (passkey)
              </div>
              {supported ? (
                <div className="mt-3 space-y-2">
                  {hasKey && (
                    <button
                      onClick={doSignIn}
                      disabled={!!busy}
                      className="w-full rounded-[3px] bg-[#2a6fc4] px-5 py-3 font-axmono text-[12px] uppercase tracking-[0.02em] text-white transition hover:bg-[#020b1f] disabled:opacity-50"
                    >
                      {busy === "signin" ? "Touch the fingerprint sensor..." : "Sign in with fingerprint"}
                    </button>
                  )}
                  <button
                    onClick={doSetup}
                    disabled={!!busy}
                    className="w-full rounded-[3px] px-5 py-2.5 text-[13px] text-[#020b1f] ring-1 ring-[#020b1f]/20 transition hover:ring-[#020b1f]/50 disabled:opacity-50"
                  >
                    {busy === "setup" ? "Follow the Windows Hello prompt..." : hasKey ? "Add another fingerprint passkey" : "Set up fingerprint for this profile"}
                  </button>
                  <p className="text-[11px] leading-snug text-[#020b1f]/55">
                    {hasKey
                      ? `${keys[sel]} passkey${keys[sel] === 1 ? "" : "s"} on this laptop for this profile.`
                      : "No passkey yet for this profile. Setting one up works only on this laptop."}
                  </p>
                </div>
              ) : (
                <p className="mt-2 text-[12px] leading-snug text-[#020b1f]/60">
                  Passkeys need a secure page: open the console at http://localhost:3000 on this laptop. On the Wi-Fi address, use the demo sign-in.
                </p>
              )}
              {msg && (
                <p role="status" className={`mt-2 text-[12px] ${msg.ok ? "text-[#2e8558]" : "text-[#c0453f]"}`}>
                  {msg.text}
                </p>
              )}
            </div>
          </div>
        </div>

        {/* badge scene */}
        <div className="relative hidden lg:-mt-16 lg:block">
          <div className="pointer-events-none absolute inset-0 overflow-hidden">
            <div className="absolute inset-0 flex items-center justify-center pb-[10%]">
              <Badge3D className="h-[66%] w-[80%] [filter:drop-shadow(0_28px_34px_rgb(2_11_31/0.35))]" />
            </div>
            <div className="absolute inset-0">
              <AsciiCloud layer="ascii" />
            </div>
          </div>
          <div className="absolute bottom-2 left-2 w-80 rounded-[4px] bg-white/15 p-5 text-white ring-1 ring-white/25 backdrop-blur-md">
            <div className="font-axmono text-[15px] uppercase">Evidence before alarm</div>
            <p className="mt-2 text-[13px] leading-snug text-white/85">Crime surges don&apos;t wait for annual reports. Sakshyam spots them early and shows the evidence, and the doubts.</p>
          </div>
        </div>
      </div>
    </main>
  );
}
