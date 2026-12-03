"use client";
// Landing hero: white column with a monospace headline on the left, a blue sky on the right
// with an ASCII-dithered cloud and a turning Charminar, a cycling feature card and a scrolling
// strip of commissionerates.
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { LandmarkIcon } from "./ui";
import type { Commissionerate } from "@/lib/data";
import { enterConsole } from "@/lib/session";

// three.js only runs in the browser
export const Badge3D = dynamic(() => import("./Badge3D"), { ssr: false });

const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// cloud shape in scene-relative units: centre x, centre y, radius, weight
const BLOBS: [number, number, number, number][] = [
  [0.5, 0.42, 0.26, 1],
  [0.3, 0.5, 0.2, 0.9],
  [0.7, 0.48, 0.21, 0.9],
  [0.48, 0.2, 0.16, 0.8],
  [0.16, 0.6, 0.14, 0.7],
  [0.86, 0.6, 0.14, 0.7],
  [0.56, 0.66, 0.18, 0.75],
  [0.04, 0.44, 0.17, 0.65],
  [0.96, 0.4, 0.17, 0.65],
  [0.2, 0.28, 0.14, 0.55],
  [0.8, 0.27, 0.15, 0.6],
  [0.78, 0.76, 0.12, 0.45],
];
const RAMP = "-=+*#%$&@";

// small value-noise for the drifting, flickering edges
const hash = (x: number, y: number) => {
  const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453;
  return s - Math.floor(s);
};
const smooth = (t: number) => t * t * (3 - 2 * t);
function noise(x: number, y: number) {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const xf = smooth(x - xi);
  const yf = smooth(y - yi);
  const a = hash(xi, yi);
  const b = hash(xi + 1, yi);
  const c = hash(xi, yi + 1);
  const d = hash(xi + 1, yi + 1);
  return a + (b - a) * xf + (c - a) * yf + (a - b - c + d) * xf * yf;
}

/** Soft cloud ("soft", drawn behind the model) or ASCII contour bands ("ascii", drawn in front), redrawn ~14 times a second. */
export function AsciiCloud({ layer }: { layer: "soft" | "ascii" }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current!;
    const ctx = cv.getContext("2d")!;
    let w = 0;
    let h = 0;
    let dpr = 1;
    const size = () => {
      const r = cv.getBoundingClientRect();
      w = r.width;
      h = r.height;
      dpr = Math.min(2, window.devicePixelRatio || 1);
      cv.width = w * dpr;
      cv.height = h * dpr;
    };
    size();
    const ro = new ResizeObserver(size);
    ro.observe(cv);

    const still = reduced();
    let frame = 0;
    let last = 0;
    const draw = (now: number) => {
      frame = requestAnimationFrame(draw);
      if (now - last < 70 && !still) return;
      last = now;
      const t = now / 1000;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      const m = Math.min(w, h);
      const blobs = BLOBS.map(([x, y, r, k], i) => [(x + Math.sin(t * 0.15 + i) * 0.015) * w, (y + Math.cos(t * 0.12 + i * 2) * 0.012) * h, r * m * 1.15, k] as const);

      if (layer === "soft") {
      // soft photographic cloud
      ctx.filter = "blur(22px)";
      for (const [x, y, r, k] of blobs) {
        const g = ctx.createRadialGradient(x, y, 0, x, y, r);
        g.addColorStop(0, `rgba(255,255,255,${0.86 * k})`);
        g.addColorStop(0.55, `rgba(240,246,255,${0.45 * k})`);
        g.addColorStop(1, "rgba(255,255,255,0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.filter = "none";
      return;
      }

      // ASCII contour bands where the cloud density crosses two levels
      const cw = 7.2;
      const ch = 12;
      ctx.font = `500 11px ${getComputedStyle(cv).getPropertyValue("--ascii-font") || "monospace"}`;
      ctx.textBaseline = "top";
      for (let y = 0; y < h; y += ch) {
        for (let x = 0; x < w; x += cw) {
          let d = 0;
          for (const [bx, by, r, k] of blobs) {
            const dx = (x - bx) / r;
            const dy = (y - by) / r;
            d += k * Math.exp(-(dx * dx + dy * dy) * 1.6);
          }
          d += (noise(x / 38 + t * 0.35, y / 38) - 0.5) * 0.35;
          const band = (lo: number, hi: number) => (d > lo && d < hi ? (d - lo) / (hi - lo) : -1);
          let v = band(0.3, 0.46);
          let a = 0.8;
          if (v < 0) {
            v = band(0.78, 0.9);
            a = 0.55;
          }
          if (v < 0) continue;
          if (hash(Math.floor(x / cw), Math.floor(y / ch) + Math.floor(t * 4)) > 0.93) continue; // flicker
          ctx.fillStyle = `rgba(255,255,255,${a})`;
          ctx.fillText(RAMP[Math.min(RAMP.length - 1, Math.floor(v * RAMP.length))], x, y);
        }
      }
    };
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
    };
  }, [layer]);
  return <canvas ref={ref} aria-hidden className="h-full w-full [--ascii-font:var(--font-geistmono)]" />;
}

// 7×7 pixel Charminar for the logo
const PIXEL = ["1.....1", "1.....1", "11...11", "1111111", "1111111", "11...11", "11...11"];
/** Sakshyam wordmark: Instrument Serif italic (like the headline's italic line) with a red full stop. */
export function Wordmark({ className = "text-[34px]" }: { className?: string }) {
  return (
    <span className={`font-axserif italic leading-none tracking-[-0.02em] ${className}`}>
      Sakshyam<span className="text-[#d81f33]">.</span>
    </span>
  );
}

export function PixelMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <span className={`grid grid-cols-7 gap-[1.5px] ${className}`} aria-hidden>
      {PIXEL.join("").split("").map((c, i) => (
        <span key={i} className={c === "1" ? "bg-[#020b1f]" : ""} />
      ))}
    </span>
  );
}

const FEATURES = [
  { title: "Duplicate stories", text: "Ten copies of one news story are merged and counted once" },
  { title: "Surge detection", text: "Weekly counts tested against a moving baseline for unusual jumps" },
  { title: "Alert Passport", text: "Six evidence checks; a failed check holds the alert" },
  { title: "Human review", text: "An officer approves every alert with a recorded reason" },
];

function Diamonds({ step }: { step: number }) {
  return (
    <span className="grid w-fit grid-cols-3 gap-2" aria-hidden>
      {Array.from({ length: 9 }, (_, i) => (
        <span key={i} className={`h-2.5 w-2.5 rotate-45 transition duration-500 ${(i + step * 2) % 9 === 0 ? "bg-white/30" : "bg-white"}`} />
      ))}
    </span>
  );
}

const AREAS: { name: string; c?: Commissionerate }[] = [
  { name: "Hyderabad", c: "Hyderabad" },
  { name: "Cyberabad", c: "Cyberabad" },
  { name: "Warangal", c: "Warangal" },
  { name: "Malkajgiri · soon" },
  { name: "Future City · soon" },
];

const NAV: [string, string][] = [
  ["how", "How it works"],
  ["merge", "Merge"],
  ["passport", "Passport"],
  ["lab", "Surge lab"],
  ["areas", "Areas"],
];

/** Glide to a section using the page's smooth scroller when it is running. */
export function scrollToSection(id: string) {
  const el = document.getElementById(id);
  if (!el) return;
  const lenis = (window as unknown as { __lenis?: { scrollTo: (t: HTMLElement, o?: { offset?: number }) => void } }).__lenis;
  if (lenis) lenis.scrollTo(el, { offset: -16 });
  else el.scrollIntoView({ behavior: "smooth", block: "start" });
  history.replaceState(null, "", `#${id}`);
}

/** Link to the console: signs in as the demo analyst first if nobody is signed in yet. */
export function ConsoleLink({ className, children, style }: { className: string; children: React.ReactNode; style?: React.CSSProperties }) {
  return (
    <Link href="/console" onClick={() => enterConsole()} data-magnetic className={className} style={style}>
      {children}
    </Link>
  );
}

/** Text that rolls up to a copy of itself on hover. */
function Roll({ children }: { children: string }) {
  return (
    <span className="relative block h-[1.25em] overflow-hidden leading-[1.25em]">
      <span className="block transition-transform duration-500 ease-[cubic-bezier(0.65,0,0.35,1)] group-hover:-translate-y-full">{children}</span>
      <span aria-hidden className="absolute left-0 top-full block transition-transform duration-500 ease-[cubic-bezier(0.65,0,0.35,1)] group-hover:-translate-y-full">
        {children}
      </span>
    </span>
  );
}

/**
 * Playful glass nav: a springy pill follows the hovered link and rests on the section in view,
 * link text rolls on hover, and Login goes straight to the console.
 */
function NavBar() {
  const box = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState<string | null>(null);
  const [hover, setHover] = useState<string | null>(null);
  const [pill, setPill] = useState<{ x: number; w: number } | null>(null);

  // scroll-spy: the section crossing the middle of the screen is "active"
  useEffect(() => {
    const els = NAV.map(([id]) => document.getElementById(id)).filter(Boolean) as HTMLElement[];
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setActive(e.target.id);
      },
      { rootMargin: "-45% 0px -50% 0px" },
    );
    els.forEach((el) => io.observe(el));
    // back at the hero: no section is active
    const top = () => window.scrollY < window.innerHeight * 0.6 && setActive(null);
    window.addEventListener("scroll", top, { passive: true });
    return () => {
      io.disconnect();
      window.removeEventListener("scroll", top);
    };
  }, []);

  const target = hover ?? active;
  useEffect(() => {
    const el = target ? box.current?.querySelector<HTMLElement>(`[data-id="${target}"]`) : null;
    const id = requestAnimationFrame(() => setPill(el ? { x: el.offsetLeft, w: el.offsetWidth } : null));
    return () => cancelAnimationFrame(id);
  }, [target]);

  return (
    <nav className="relative z-20 hidden h-14 items-center justify-between rounded-[6px] bg-white/10 pl-2 pr-2 ring-1 ring-white/10 backdrop-blur-sm lg:flex">
      <div ref={box} className="relative flex items-center font-axsans text-[13px] font-semibold text-white" onMouseLeave={() => setHover(null)}>
        <span
          aria-hidden
          className="pointer-events-none absolute top-1/2 h-9 -translate-y-1/2 rounded-[4px] bg-white/20 ring-1 ring-white/30 transition-[left,width,opacity] duration-500 ease-[cubic-bezier(0.34,1.56,0.64,1)]"
          style={{ left: pill?.x ?? 0, width: pill?.w ?? 0, opacity: pill ? 1 : 0 }}
        />
        {NAV.map(([id, label]) => (
          <a
            key={id}
            href={`#${id}`}
            data-id={id}
            onMouseEnter={() => setHover(id)}
            onFocus={() => setHover(id)}
            onBlur={() => setHover(null)}
            onClick={(e) => {
              e.preventDefault();
              scrollToSection(id);
            }}
            aria-current={active === id ? "true" : undefined}
            className="group relative z-10 flex items-center gap-1.5 rounded-[4px] px-4 py-2 transition active:scale-95"
          >
            <Roll>{label}</Roll>
          </a>
        ))}
      </div>
      <ConsoleLink className="group flex items-center gap-2 rounded-[4px] bg-white py-2.5 pl-5 pr-3 font-axsans text-[13px] font-semibold text-[#020b1f] shadow-[0_6px_20px_-8px_rgb(2_11_31/0.6)] hover:bg-[#eaf2fd] active:scale-95">
        <Roll>Login / Sign in</Roll>
        <span className="relative flex h-6 w-6 items-center justify-center overflow-hidden rounded-[3px] bg-[#020b1f] text-white">
          <span className="transition-transform duration-500 ease-[cubic-bezier(0.65,0,0.35,1)] group-hover:translate-x-6">→</span>
          <span aria-hidden className="absolute -translate-x-6 transition-transform duration-500 ease-[cubic-bezier(0.65,0,0.35,1)] group-hover:translate-x-0">→</span>
        </span>
      </ConsoleLink>
    </nav>
  );
}

/** Drifting red and blue glows; place inside a positioned `.siren-bg` element. */
export function SirenBlobs() {
  return (
    <>
      <span aria-hidden className="siren-blob-red pointer-events-none absolute -z-10 h-[70%] w-[55%] rounded-full bg-[#ff2d3d] opacity-70 blur-[90px]" />
      <span aria-hidden className="siren-blob-blue pointer-events-none absolute -z-10 h-[75%] w-[60%] rounded-full bg-[#1f5bff] opacity-75 blur-[90px]" />
    </>
  );
}

function FeatureSlide({ k, className }: { k: number; className: string }) {
  const f = FEATURES[k];
  return (
    <div className={`absolute inset-0 flex flex-col justify-between p-5 ${className}`}>
      <Diamonds step={k} />
      <div>
        <div className="slide-child font-axmono text-[15px] uppercase tracking-[-0.01em]">{f.title}</div>
        <p className="slide-child mt-2 font-axsans text-[13px] leading-snug text-white/85">{f.text}</p>
      </div>
    </div>
  );
}

export function SkyHero() {
  // carousel: the current card slides out to the left while the next slides in from the right
  const [slide, setSlide] = useState<{ i: number; prev: number | null; dir: 1 | -1 }>({ i: 0, prev: null, dir: 1 });
  const [auto, setAuto] = useState(true);
  const step = (d: 1 | -1) => setSlide(({ i: n }) => ({ i: (n + d + FEATURES.length) % FEATURES.length, prev: n, dir: d }));
  useEffect(() => {
    if (!auto) return;
    const id = setTimeout(() => step(1), 3400);
    return () => clearTimeout(id);
  }, [auto, slide.i]);
  const go = (d: 1 | -1) => {
    setAuto(false);
    step(d);
  };
  const i = slide.i;

  return (
    <section className="p-2 sm:p-4 lg:h-[100svh] lg:min-h-[680px]">
      <div
        className="relative isolate grid h-full grid-cols-[minmax(0,1fr)] gap-2 overflow-hidden rounded-[18px] p-2 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.04fr)] lg:grid-rows-[auto_minmax(0,1fr)]"
      >
        {/* left top bar */}
        <div className="flex h-14 items-center justify-between rounded-[6px] bg-white px-5">
          <Link href="/" className="text-[#020b1f]">
            <Wordmark />
          </Link>
          <div className="flex items-center gap-3">
            <ConsoleLink className="rounded-[4px] bg-[#020b1f] px-3 py-2 font-axmono text-[11px] uppercase text-white lg:hidden">Login</ConsoleLink>
            <PixelMark />
          </div>
        </div>

        {/* right nav bar */}
        <NavBar />

        {/* left white column */}
        <div className="flex min-h-[78svh] flex-col rounded-[6px] bg-white lg:min-h-0">
          <div className="flex flex-1 flex-col items-center justify-center px-6 py-16 text-center">
            <span className="blink3 flex gap-1.5" aria-hidden>
              <span className="h-2.5 w-2.5 bg-[#020b1f]" />
              <span className="h-2.5 w-2.5 bg-[#020b1f]" />
              <span className="h-2.5 w-2.5 bg-[#020b1f]" />
            </span>
            <h1 className="mt-10 font-axmono text-[clamp(2.3rem,4.6vw,4.4rem)] font-normal uppercase leading-[0.98] tracking-[-0.05em] text-[#020b1f]">
              <span className="mask-line" style={{ display: "block" }}>
                <span className="intro-rise block">The evidence</span>
              </span>
              <span className="mask-line" style={{ display: "block" }}>
                <span className="intro-rise block font-axserif text-[1.12em] normal-case italic leading-[0.95] tracking-[-0.02em]" style={{ animationDelay: "120ms" }}>
                  behind every
                </span>
              </span>
              <span className="mask-line" style={{ display: "block" }}>
                <span className="intro-rise block" style={{ animationDelay: "240ms" }}>
                  Crime alert
                </span>
              </span>
            </h1>
            <p className="card-in mt-8 max-w-sm font-axsans text-[15px] leading-snug text-[#020b1f]/85" style={{ animationDelay: "380ms" }}>
              An early-warning system that turns crime news into evidence-checked, reviewed alerts for the police units of Hyderabad
            </p>
            <ConsoleLink className="card-in mt-10 rounded-[3px] bg-[#020b1f] px-7 py-4 font-axmono text-[13px] uppercase tracking-[0.02em] text-white hover:bg-[#2a6fc4]" style={{ animationDelay: "500ms" }}>
              Enter command centre
            </ConsoleLink>
          </div>
          <div className="border-t border-[#020b1f]/10 px-6 py-6 text-center">
            <div className="font-axmono text-[12px] uppercase tracking-[0.02em] text-[#020b1f]/80">Built for the commissionerates of</div>
            <div className="relative mx-auto mt-4 max-w-md overflow-hidden">
              <span aria-hidden className="pointer-events-none absolute inset-y-0 left-0 z-10 w-12 bg-linear-to-r from-white to-transparent" />
              <span aria-hidden className="pointer-events-none absolute inset-y-0 right-0 z-10 w-12 bg-linear-to-l from-white to-transparent" />
              <ul className="marquee-fast flex w-max gap-10">
                {[...AREAS, ...AREAS].map((a, k) => (
                  <li key={k} className="flex shrink-0 items-center gap-2 font-axsans text-lg font-semibold tracking-[-0.02em] text-[#020b1f]/35" aria-hidden={k >= AREAS.length || undefined}>
                    {a.c && <LandmarkIcon c={a.c} className="h-5 w-5" />}
                    {a.name}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>

        {/* right sky scene */}
        <div className="relative min-h-[70svh] lg:-mt-16 lg:min-h-0">
          <div className="pointer-events-none absolute inset-0 overflow-hidden">
            <div className="absolute inset-0 flex items-center justify-center pb-[8%]">
              <Badge3D className="h-[72%] w-[84%] [filter:drop-shadow(0_28px_34px_rgb(2_11_31/0.35))]" />
            </div>
            <div className="absolute inset-0">
              <AsciiCloud layer="ascii" />
            </div>
          </div>

          <div className="absolute bottom-2 left-2 h-48 w-64 overflow-hidden rounded-[4px] bg-white/15 text-white ring-1 ring-white/25 backdrop-blur-md sm:w-72" aria-live="polite">
            {slide.prev !== null && (
              <FeatureSlide key={`out-${slide.prev}-${i}`} k={slide.prev} className={slide.dir > 0 ? "slide-out-left" : "slide-out-right"} />
            )}
            <FeatureSlide key={`in-${i}`} k={i} className={slide.prev === null ? "" : slide.dir > 0 ? "slide-in-right" : "slide-in-left"} />
            {/* progress segments, like story indicators */}
            <div className="absolute inset-x-5 top-4 flex justify-end gap-1">
              {FEATURES.map((_, n) => (
                <span key={n} className="h-[3px] w-5 overflow-hidden rounded-full bg-white/25">
                  {n === i && <span key={`p-${i}-${auto}`} className={`block h-full bg-white ${auto ? "slide-progress" : "w-full"}`} />}
                  {n < i && <span className="block h-full w-full bg-white/70" />}
                </span>
              ))}
            </div>
          </div>
          <div className="absolute bottom-2 right-2 flex gap-1">
            <button onClick={() => go(-1)} aria-label="Previous feature" className="flex h-10 w-10 items-center justify-center rounded-[3px] bg-white/20 text-white transition hover:bg-white/30">
              ←
            </button>
            <button onClick={() => go(1)} aria-label="Next feature" className="flex h-10 w-10 items-center justify-center rounded-[3px] bg-white/20 text-white transition hover:bg-white/30">
              →
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
