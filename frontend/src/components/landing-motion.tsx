"use client";
// Landing-page motion: smooth inertia scroll and parallax. Skipped for people who prefer reduced motion.
import "lenis/dist/lenis.css";
import Lenis from "lenis";
import { useEffect } from "react";

const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Smooth scroll + parallax for elements with data-speed (moves relative to their parent). */
export function SmoothScroll() {
  useEffect(() => {
    if (reduced()) return;
    const lenis = new Lenis({ lerp: 0.09, anchors: { offset: -16 }, autoRaf: true });
    // shared so nav buttons can glide to sections with the same smoothing
    (window as unknown as { __lenis?: Lenis }).__lenis = lenis;
    const parallax = () => {
      const vh = window.innerHeight;
      document.querySelectorAll<HTMLElement>("[data-speed]").forEach((el) => {
        // measure the parent so the element's own transform never feeds back into the maths
        const r = (el.parentElement ?? el).getBoundingClientRect();
        if (r.bottom < -200 || r.top > vh + 200) return;
        const offset = (r.top + r.height / 2 - vh / 2) * Number(el.dataset.speed);
        el.style.transform = `translate3d(0, ${offset.toFixed(1)}px, 0)`;
      });
    };
    parallax();
    const off = lenis.on("scroll", parallax);
    window.addEventListener("resize", parallax);
    return () => {
      off();
      window.removeEventListener("resize", parallax);
      lenis.destroy();
      delete (window as unknown as { __lenis?: Lenis }).__lenis;
    };
  }, []);
  return null;
}
