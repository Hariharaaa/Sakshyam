"use client";
// Small scroll-motion helpers (no animation library). Styles live in globals.css and
// switch off automatically for people who prefer reduced motion.
import { Fragment, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

/** True once the element has scrolled into view (fires once). */
export function useInView<T extends Element>(margin = "0px 0px -12% 0px") {
  const ref = useRef<T>(null);
  const [inView, setInView] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          setInView(true);
          io.disconnect();
        }
      },
      { rootMargin: margin },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [margin]);
  return [ref, inView] as const;
}

/** Fades and lifts its children in when scrolled into view. */
export function Reveal({ children, delay = 0, className = "", y, eager }: { children: ReactNode; delay?: number; className?: string; y?: number; eager?: boolean }) {
  // eager: trigger anywhere on screen (for content near the bottom of the first screen)
  const [ref, inView] = useInView<HTMLDivElement>(eager ? "0px" : undefined);
  return (
    <div ref={ref} data-in={inView || undefined} className={`reveal ${className}`} style={{ "--d": `${delay}ms`, ...(y != null && { "--ry": `${y}px` }) } as CSSProperties}>
      {children}
    </div>
  );
}

/** Splits text into words that rise out of a mask one after another. Parent needs data-in (use inside <Reveal> or <InView>). */
export function Words({ text, delay = 0, start = 0 }: { text: string; delay?: number; start?: number }) {
  return (
    <>
      {text.split(" ").map((w, i) => (
        <Fragment key={i}>
          <span className="word-mask">
            <span className="word" style={{ "--i": start + i, "--d": `${delay}ms` } as CSSProperties}>
              {w}
            </span>
          </span>{" "}
        </Fragment>
      ))}
    </>
  );
}

/** Marks a block as in view without moving it, for word/line animations inside. */
export function InView({ children, className = "", as: Tag = "div" }: { children: ReactNode; className?: string; as?: "div" | "p" | "h1" | "h2" }) {
  const [ref, inView] = useInView<HTMLElement>();
  return (
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    <Tag ref={ref as any} data-in={inView || undefined} className={className}>
      {children}
    </Tag>
  );
}

/** Counts up from 0 to `to` when scrolled into view. */
export function CountUp({ to, duration = 1400, className = "" }: { to: number; duration?: number; className?: string }) {
  const [ref, inView] = useInView<HTMLSpanElement>("0px");
  const [v, setV] = useState(0);
  useEffect(() => {
    if (!inView) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const id = requestAnimationFrame(() => setV(to));
      return () => cancelAnimationFrame(id);
    }
    const start = performance.now();
    let id = 0;
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / duration);
      setV(Math.round(to * (1 - Math.pow(1 - p, 3))));
      if (p < 1) id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [inView, to, duration]);
  return (
    <span ref={ref} className={`tabular-nums ${className}`}>
      {v}
    </span>
  );
}
