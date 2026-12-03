// Hand-drawn silhouettes of Hyderabad and Warangal landmarks (no external images).
// Each landmark is an <svg> with its own viewBox so it can be placed anywhere.
import type { SVGProps } from "react";

type LandmarkProps = SVGProps<SVGSVGElement> & { windows?: string; hole?: string };

const range = (n: number) => Array.from({ length: n }, (_, i) => i);

function Minaret({ dx, windows }: { dx: number; windows: string }) {
  return (
    <g transform={`translate(${dx} 0)`}>
      <rect x="23" y="1" width="2" height="12" />
      <circle cx="24" cy="4" r="1.8" />
      <path d="M15 32 C15 23 19.5 16 24 12 C28.5 16 33 23 33 32 Z" />
      <rect x="16" y="32" width="16" height="8" />
      <rect x="11" y="40" width="26" height="4" rx="1" />
      <rect x="15" y="44" width="18" height="22" />
      <rect x="10" y="66" width="28" height="5" rx="1" />
      <rect x="14" y="71" width="20" height="22" />
      <rect x="9" y="93" width="30" height="5" rx="1" />
      <rect x="13" y="98" width="22" height="16" />
      <rect x="6" y="112" width="36" height="148" />
      <g fill={windows}>
        <path d="M21.5 61 V55 Q24 51 26.5 55 V61 Z" opacity="0.5" />
        <path d="M21 88 V81 Q24 77 27 81 V88 Z" opacity="0.5" />
        <path d="M18 160 V148 Q24 140 30 148 V160 Z" opacity="0.55" />
        <path d="M18 222 V208 Q24 200 30 208 V222 Z" opacity="0.4" />
      </g>
    </g>
  );
}

export function Charminar({ windows = "#f3c48f", hole = "#3d2d52", ...p }: LandmarkProps) {
  return (
    <svg viewBox="0 0 200 260" fill="currentColor" aria-hidden {...p}>
      {/* rooftop mosque dome and small minarets */}
      <rect x="99" y="56" width="2" height="10" />
      <path d="M88 86 C88 76 94 70 100 66 C106 70 112 76 112 86 Z" />
      <rect x="79" y="68" width="5" height="18" />
      <rect x="116" y="68" width="5" height="18" />
      <circle cx="81.5" cy="67" r="3" />
      <circle cx="118.5" cy="67" r="3" />
      {range(15).map((i) => (
        <rect key={i} x={44 + i * 8} y="81" width="4" height="6" />
      ))}
      <rect x="42" y="86" width="116" height="6" />
      <rect x="42" y="92" width="116" height="28" />
      <rect x="2" y="118" width="196" height="7" rx="1" />
      <rect x="42" y="125" width="116" height="135" />
      <Minaret dx={0} windows={windows} />
      <Minaret dx={152} windows={windows} />
      <g fill={windows}>
        {range(8).map((i) => {
          const x = 47.5 + i * 13.5;
          return <path key={i} d={`M${x} 116 V105 Q${x + 4.5} 97 ${x + 9} 105 V116 Z`} opacity="0.7" />;
        })}
        <circle cx="100" cy="136" r="5.5" opacity="0.85" />
        <circle cx="72" cy="140" r="3" opacity="0.4" />
        <circle cx="128" cy="140" r="3" opacity="0.4" />
      </g>
      <path d="M66 260 V198 C66 172 84 158 100 148 C116 158 134 172 134 198 V260 Z" fill={hole} />
    </svg>
  );
}

export function CyberTowers({ windows = "#f3c48f", ...p }: LandmarkProps) {
  return (
    <svg viewBox="0 0 260 190" fill="currentColor" aria-hidden {...p}>
      <rect x="0" y="70" width="30" height="120" />
      <path d="M36 190 V78 C36 44 224 44 224 78 V190 Z" />
      <rect x="230" y="30" width="30" height="160" />
      <rect x="244" y="10" width="2" height="20" />
      <g fill={windows}>
        {range(13).map((i) => (
          <rect key={i} x="42" y={84 + i * 8} width="176" height="1.6" opacity="0.28" />
        ))}
        {range(9).map((i) =>
          [6, 16].map((x) => <rect key={`${i}-${x}`} x={x} y={80 + i * 12} width="6" height="4" opacity="0.35" />),
        )}
        {range(13).map((i) =>
          [236, 248].map((x) => <rect key={`${i}-${x}`} x={x} y={40 + i * 11} width="6" height="4" opacity="0.35" />),
        )}
      </g>
    </svg>
  );
}

export function KalaThoranam({ windows = "#f3c48f", ...p }: LandmarkProps) {
  return (
    <svg viewBox="0 0 140 200" fill="currentColor" aria-hidden {...p}>
      <path d="M42 42 C52 26 62 16 70 4 C78 16 88 26 98 42 Z" />
      <rect x="18" y="34" width="104" height="8" />
      <rect x="6" y="40" width="128" height="12" rx="1" />
      <path d="M6 52 C-2 42 -1 26 8 22 C12 30 14 40 22 52 Z" />
      <path d="M134 52 C142 42 141 26 132 22 C128 30 126 40 118 52 Z" />
      <rect x="8" y="52" width="30" height="10" />
      <rect x="102" y="52" width="30" height="10" />
      <rect x="13" y="62" width="20" height="124" />
      <rect x="107" y="62" width="20" height="124" />
      <rect x="6" y="186" width="34" height="14" />
      <rect x="100" y="186" width="34" height="14" />
      <g fill={windows} opacity="0.3">
        {[84, 120, 156].map((y) => (
          <g key={y}>
            <rect x="13" y={y} width="20" height="2" />
            <rect x="107" y={y} width="20" height="2" />
          </g>
        ))}
        <circle cx="70" cy="30" r="3" />
      </g>
    </svg>
  );
}

/** Small brand mark: Charminar in a rounded tile. */
export function Logo({ className = "h-9 w-9" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center justify-center rounded-xl bg-gold/15 ring-1 ring-gold/30 ${className}`}>
      <Charminar className="h-[70%] w-[70%] text-gold" windows="var(--color-night)" hole="var(--color-night)" />
    </span>
  );
}

