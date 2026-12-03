"use client";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";
import type { GeoJSONSource, Map as MLMap, StyleSpecification } from "maplibre-gl";
import { cellToLatLng } from "h3-js";
import { countable, type CrimeEvent, type Station } from "@/lib/data";
import { MAP_EVIDENCE_COLOR } from "./ui";

const STYLE = "https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json";
// Used when the street basemap can't be fetched (venue Wi-Fi, blockers): events still render on a plain background.
const OFFLINE_STYLE: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": "#f6f3ee" } }],
};

async function loadStyle(): Promise<StyleSpecification | null> {
  try {
    const r = await fetch(STYLE, { signal: AbortSignal.timeout(6000) });
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}
const PRECISION_PX = { exact: 5, locality: 10, police_station: 16, district: 26 };

// Location pins, one image per evidence colour (drawn once on a canvas; tip = the event's point).
const PIN_W = 26;
const PIN_H = 34;
const PIN_DPR = 2;
function pinImage(color: string) {
  const c = document.createElement("canvas");
  c.width = PIN_W * PIN_DPR;
  c.height = PIN_H * PIN_DPR;
  const g = c.getContext("2d")!;
  g.scale(PIN_DPR, PIN_DPR);
  const cx = PIN_W / 2, cy = 11.5, r = 10, tip = PIN_H - 1.5;
  g.beginPath();
  g.moveTo(cx, tip);
  g.bezierCurveTo(cx - 3, tip - 8, cx - r, cy + 7, cx - r, cy);
  g.arc(cx, cy, r, Math.PI, 0);
  g.bezierCurveTo(cx + r, cy + 7, cx + 3, tip - 8, cx, tip);
  g.closePath();
  g.fillStyle = color;
  g.fill();
  g.lineWidth = 1.5;
  g.strokeStyle = "#1b1d2e";
  g.stroke();
  g.beginPath();
  g.arc(cx, cy, 3.8, 0, Math.PI * 2);
  g.fillStyle = "#ffffff";
  g.fill();
  const img = g.getImageData(0, 0, c.width, c.height);
  return { width: c.width, height: c.height, data: new Uint8Array(img.data.buffer) };
}

type FC = GeoJSON.FeatureCollection;

// Closed ring of [lng, lat] points approximating a circle of `km` radius (flat-earth, fine at city scale)
function circleRing(lat: number, lng: number, km: number, n = 48): [number, number][] {
  const dLng = km / (111.32 * Math.cos((lat * Math.PI) / 180));
  const dLat = km / 110.57;
  return Array.from({ length: n + 1 }, (_, i) => {
    const a = (2 * Math.PI * i) / n;
    return [lng + dLng * Math.cos(a), lat + dLat * Math.sin(a)];
  });
}

export type ColourBy = "evidence" | "area" | "kind";
const AREA_COLOR: Record<string, string> = { Hyderabad: "#6b4fbb", Cyberabad: "#0e8a8c", Warangal: "#d4673a" };
const KIND_COLOR: Record<string, string> = { incident: "#d0428a", enforcement: "#2f62d0" };
export const COLOUR_KEYS: Record<ColourBy, { label: string; color: string }[]> = {
  evidence: Object.entries(MAP_EVIDENCE_COLOR).map(([label, color]) => ({ label, color })),
  area: Object.entries(AREA_COLOR).map(([label, color]) => ({ label, color })),
  kind: [{ label: "Incident", color: KIND_COLOR.incident }, { label: "Enforcement (raid, seizure)", color: KIND_COLOR.enforcement }],
};
const ALL_PIN_COLOURS = [...new Set([...Object.values(MAP_EVIDENCE_COLOR), ...Object.values(AREA_COLOR), ...Object.values(KIND_COLOR)])];

function toGeo(events: CrimeEvent[], lowData: Station[], selected: string | null) {
  const ev: FC = {
    type: "FeatureCollection",
    features: events.map((e) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [e.lng, e.lat] },
      properties: {
        id: e.event_id,
        color: MAP_EVIDENCE_COLOR[e.evidence_label],
        color_evidence: MAP_EVIDENCE_COLOR[e.evidence_label],
        color_area: AREA_COLOR[e.commissionerate] ?? "#7d8196",
        color_kind: KIND_COLOR[e.kind] ?? "#7d8196",
        pin_evidence: `pin-${MAP_EVIDENCE_COLOR[e.evidence_label]}`,
        pin_area: `pin-${AREA_COLOR[e.commissionerate] ?? "#7d8196"}`,
        pin_kind: `pin-${KIND_COLOR[e.kind] ?? "#7d8196"}`,
        prec: e.geo_precision,
        r: PRECISION_PX[e.geo_precision],
        sel: e.event_id === selected ? 1 : 0,
      },
    })),
  };
  const counts = new Map<string, number>();
  events.filter(countable).forEach((e) => counts.set(e.h3_cell, (counts.get(e.h3_cell) ?? 0) + 1));
  const hex: FC = {
    type: "FeatureCollection",
    features: [...counts].map(([cell, count]) => {
      // One circle per area cell, centred on it; area grows with the count (bigger = more counted events)
      const [lat, lng] = cellToLatLng(cell);
      return { type: "Feature", geometry: { type: "Polygon", coordinates: [circleRing(lat, lng, 0.35 * Math.sqrt(count))] }, properties: { count } };
    }),
  };
  const low: FC = {
    type: "FeatureCollection",
    features: lowData.map((s) => ({ type: "Feature", geometry: { type: "Point", coordinates: [s.lng, s.lat] }, properties: { name: s.name } })),
  };
  return { ev, hex, low };
}

export default function EventMap({
  events,
  lowData,
  selected,
  onSelect,
  view,
}: {
  events: CrimeEvent[];
  lowData: Station[];
  selected: string | null;
  onSelect: (id: string | null) => void;
  view: { center: [number, number]; zoom: number };
}) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<MLMap | null>(null);
  const [ready, setReady] = useState(false);
  const [offline, setOffline] = useState(false);
  const [threeD, setThreeD] = useState(false);
  const [colourBy, setColourBy] = useState<ColourBy>("evidence");
  const selectRef = useRef(onSelect);
  useEffect(() => {
    selectRef.current = onSelect;
  });

  useEffect(() => {
    let m: MLMap | undefined;
    let cancelled = false;
    Promise.all([import("maplibre-gl"), loadStyle()]).then(([ml, style]) => {
      if (cancelled || !el.current) return;
      setOffline(!style);
      ml.setWorkerUrl("/maplibre-gl-worker.mjs"); // bundlers can't resolve the worker; served from /public (copied on postinstall)
      m = new ml.Map({ container: el.current, style: style ?? OFFLINE_STYLE, center: view.center, zoom: view.zoom, attributionControl: { compact: true } });
      m.addControl(new ml.NavigationControl({ showCompass: true, visualizePitch: true }), "top-right"); // compass resets north + tilt
      m.on("error", (e) => console.warn(e.error)); // a failed tile must not break the event layers
      m.on("load", () => {
        const empty: FC = { type: "FeatureCollection", features: [] };
        m!.addSource("low", { type: "geojson", data: empty });
        m!.addSource("hex", { type: "geojson", data: empty });
        m!.addSource("ev", { type: "geojson", data: empty });
        m!.addLayer({
          id: "low",
          type: "circle",
          source: "low",
          paint: {
            "circle-radius": ["interpolate", ["exponential", 2], ["zoom"], 10, 22, 14, 350],
            "circle-color": "#8b8fa6",
            "circle-opacity": 0.1,
            "circle-stroke-color": "#8b8fa6",
            "circle-stroke-opacity": 0.45,
            "circle-stroke-width": 1,
          },
        });
        // 3D mode: each area circle becomes a column whose height = counted events (hidden in 2D)
        m!.addLayer({
          id: "hex-3d",
          type: "fill-extrusion",
          source: "hex",
          layout: { visibility: "none" },
          paint: {
            "fill-extrusion-color": ["interpolate", ["linear"], ["get", "count"], 1, "#d9b36a", 8, "#8a5a12"],
            "fill-extrusion-height": ["*", ["get", "count"], 350],
            "fill-extrusion-base": 0,
            "fill-extrusion-opacity": 0.75,
          },
        });
        m!.addLayer({ id: "hex", type: "fill", source: "hex", paint: { "fill-color": "#a8741f", "fill-opacity": ["interpolate", ["linear"], ["get", "count"], 1, 0.07, 8, 0.42] } });
        m!.addLayer({ id: "hex-line", type: "line", source: "hex", paint: { "line-color": "#a8741f", "line-opacity": 0.25, "line-width": 0.8 } });
        m!.addLayer({
          id: "ev-halo",
          type: "circle",
          source: "ev",
          paint: {
            "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, ["*", 0.45, ["get", "r"]], 14, ["*", 1.6, ["get", "r"]]],
            "circle-color": ["get", "color"],
            "circle-opacity": 0.14,
            "circle-stroke-color": ["get", "color"],
            "circle-stroke-opacity": 0.55,
            "circle-stroke-width": 1,
          },
        });
        // Pins on top of the precision ring (ev-halo). Station- and district-level points get a fainter pin so
        // they never read as an exact spot.
        for (const color of ALL_PIN_COLOURS) {
          if (!m!.hasImage(`pin-${color}`)) m!.addImage(`pin-${color}`, pinImage(color), { pixelRatio: PIN_DPR });
        }
        m!.addLayer({
          id: "ev-pin",
          type: "symbol",
          source: "ev",
          layout: {
            "icon-image": ["get", "pin_evidence"],
            "icon-anchor": "bottom",
            "icon-allow-overlap": true,
            "icon-ignore-placement": true,
            // zoom must be the top-level input; the selected pin is drawn larger at every zoom
            "icon-size": ["interpolate", ["linear"], ["zoom"],
              9, ["case", ["==", ["get", "sel"], 1], 0.95, 0.7],
              13, ["case", ["==", ["get", "sel"], 1], 1.3, 1]],
            "symbol-sort-key": ["get", "sel"],
          },
          paint: {
            "icon-opacity": ["match", ["get", "prec"], "district", 0.5, "police_station", 0.75, 1],
          },
        });
        for (const id of ["ev-pin", "ev-halo"]) {
          m!.on("mouseenter", id, () => (m!.getCanvas().style.cursor = "pointer"));
          m!.on("mouseleave", id, () => (m!.getCanvas().style.cursor = ""));
        }
        m!.on("click", (e) => {
          const f = m!.queryRenderedFeatures(e.point, { layers: ["ev-pin", "ev-halo"] })[0];
          selectRef.current((f?.properties?.id as string) ?? null);
        });
        map.current = m!;
        setReady(true);
      });
    });
    return () => {
      cancelled = true;
      m?.remove();
      map.current = null;
    };
    // map is created once; later view changes use flyTo below
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!ready || !map.current) return;
    const g = toGeo(events, lowData, selected);
    (map.current.getSource("ev") as GeoJSONSource).setData(g.ev);
    (map.current.getSource("hex") as GeoJSONSource).setData(g.hex);
    (map.current.getSource("low") as GeoJSONSource).setData(g.low);
  }, [ready, events, lowData, selected]);

  // Colour pins (and their precision rings) by evidence, police area or kind
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    m.setLayoutProperty("ev-pin", "icon-image", ["get", `pin_${colourBy}`]);
    m.setPaintProperty("ev-halo", "circle-color", ["get", `color_${colourBy}`]);
    m.setPaintProperty("ev-halo", "circle-stroke-color", ["get", `color_${colourBy}`]);
  }, [ready, colourBy]);

  // 2D/3D toggle: tilt the camera and swap flat circles for columns (pins stay clickable on top)
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    m.setLayoutProperty("hex-3d", "visibility", threeD ? "visible" : "none");
    m.setLayoutProperty("hex", "visibility", threeD ? "none" : "visible");
    m.setLayoutProperty("hex-line", "visibility", threeD ? "none" : "visible");
    m.easeTo({ pitch: threeD ? 55 : 0, bearing: threeD ? -20 : 0, duration: 900 });
  }, [ready, threeD]);

  useEffect(() => {
    if (ready) map.current?.flyTo({ center: view.center, zoom: view.zoom, duration: 1200 });
  }, [ready, view]);

  return (
    <div className="relative h-full w-full">
      <div ref={el} className="h-full w-full" />
      {ready && (
        <div className="absolute right-12 top-3 flex flex-col items-end gap-1">
          <button
            type="button"
            onClick={() => setThreeD((v) => !v)}
            aria-pressed={threeD}
            className="rounded-lg bg-night/85 px-3 py-1.5 text-xs font-medium text-ink ring-1 ring-ink/15 transition hover:bg-night"
          >
            {threeD ? "Back to 2D" : "View in 3D"}
          </button>
          <div className="flex overflow-hidden rounded-lg bg-night/85 text-[11px] ring-1 ring-ink/15" role="radiogroup" aria-label="Colour pins by">
            <span className="px-2 py-1 text-mute">Colour by</span>
            {(["evidence", "area", "kind"] as const).map((k) => (
              <button
                key={k}
                type="button"
                role="radio"
                aria-checked={colourBy === k}
                onClick={() => setColourBy(k)}
                className={`px-2 py-1 capitalize transition ${colourBy === k ? "bg-gold/20 text-ink" : "text-mute hover:text-ink"}`}
              >
                {k}
              </button>
            ))}
          </div>
          <div className="rounded-lg bg-night/80 px-2 py-1.5 text-[10px] ring-1 ring-ink/10">
            {COLOUR_KEYS[colourBy].map((x) => (
              <div key={x.label} className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full" style={{ background: x.color }} />
                <span className="text-mute">{x.label}</span>
              </div>
            ))}
          </div>
          {threeD && (
            <span className="rounded-md bg-night/75 px-2 py-1 text-[10px] text-mute">
              Column height = counted events · right-drag or two-finger drag to tilt and rotate
            </span>
          )}
        </div>
      )}
      {offline && (
        <div className="absolute left-3 top-3 rounded-lg bg-night/85 px-3 py-1.5 text-[11px] text-peach ring-1 ring-peach/25">
          Street map unavailable offline. Events are shown on a plain background.
        </div>
      )}
    </div>
  );
}
