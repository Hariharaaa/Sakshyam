"use client";
// 3D metal shield badge (three.js). The body is an extruded, bevelled shield with a raised rim;
// the face artwork (Charminar emblem, lettering, crossed bow and arrows) is drawn on a canvas and used
// as a relief (bump) map plus a patina colour map, so it reads as stamped metal.
// Red and blue lights orbit the badge like police lights.
import { useEffect, useRef } from "react";
import type { BufferGeometry, Material, Mesh, Path } from "three";

// Text on the badge (the top panel shows a small Charminar emblem).
const LINE1 = "HYDERABAD";
const LINE2 = "POLICE";

/** Shield outline: two raised top corners, curved sides, pointed bottom. */
function outline<P extends Path>(s: P, k: number): P {
  const p = (x: number, y: number) => [x * k, y * k] as const;
  s.moveTo(...p(-0.98, 1.08));
  s.quadraticCurveTo(...p(-0.55, 1.26), ...p(-0.42, 1.2));
  s.quadraticCurveTo(...p(0, 1.02), ...p(0.42, 1.2));
  s.quadraticCurveTo(...p(0.55, 1.26), ...p(0.98, 1.08));
  s.quadraticCurveTo(...p(0.9, 0.86), ...p(0.98, 0.62));
  s.bezierCurveTo(...p(1.12, 0.2), ...p(0.92, -0.55), ...p(0.38, -0.92));
  s.quadraticCurveTo(...p(0.12, -1.08), ...p(0, -1.25));
  s.quadraticCurveTo(...p(-0.12, -1.08), ...p(-0.38, -0.92));
  s.bezierCurveTo(...p(-0.92, -0.55), ...p(-1.12, 0.2), ...p(-0.98, 0.62));
  s.quadraticCurveTo(...p(-0.9, 0.86), ...p(-0.98, 1.08));
  return s;
}

/** Face artwork in badge units → canvas. Draws raised parts in `fg` over `bg`. */
function drawFace(ctx: CanvasRenderingContext2D, W: number, H: number, bg: string, fg: string, grain: boolean) {
  // badge units: x ∈ [-1.1, 1.1], y ∈ [-1.3, 1.3]
  const X = (x: number) => ((x + 1.1) / 2.2) * W;
  const Y = (y: number) => ((1.3 - y) / 2.6) * H;
  const U = W / 2.2;
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);
  if (grain) {
    for (let i = 0; i < 26000; i++) {
      const v = Math.random() * 40;
      ctx.fillStyle = `rgba(${v},${v},${v},0.08)`;
      ctx.fillRect(Math.random() * W, Math.random() * H, 2, 2);
    }
  }
  ctx.fillStyle = fg;
  ctx.strokeStyle = fg;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";

  // Layout in badge units, everything centred on x = 0. The stamped face (outline × 0.9) spans
  // y ≈ 0.92 (top centre) to −1.12 (tip); its half-width is ~0.88 at y 0.5 and ~0.68 at y −0.46.
  const rect = (x0: number, y0: number, x1: number, y1: number) => ctx.fillRect(X(x0), Y(y1), (x1 - x0) * U, (y1 - y0) * U);

  // top panel: framed Charminar emblem
  ctx.lineWidth = 0.03 * U;
  ctx.strokeRect(X(-0.19), Y(0.865), 0.38 * U, 0.27 * U);
  const b = 0.625;
  for (const sx of [-1, 1]) {
    rect(sx * 0.115 - 0.024, b, sx * 0.115 + 0.024, 0.79); // minaret shaft
    rect(sx * 0.115 - 0.034, 0.705, sx * 0.115 + 0.034, 0.715); // balcony
    rect(sx * 0.115 - 0.032, 0.765, sx * 0.115 + 0.032, 0.775); // balcony
    ctx.beginPath();
    ctx.arc(X(sx * 0.115), Y(0.805), 0.028 * U, 0, Math.PI * 2); // dome
    ctx.fill();
    rect(sx * 0.115 - 0.004, 0.83, sx * 0.115 + 0.004, 0.85); // finial
  }
  rect(-0.09, b, 0.09, 0.72); // body
  rect(-0.08, 0.72, 0.08, 0.742); // gallery
  ctx.beginPath();
  ctx.arc(X(0), Y(0.752), 0.03 * U, Math.PI, 0); // roof dome
  ctx.fill();
  ctx.fillStyle = bg; // arch opening
  ctx.beginPath();
  ctx.moveTo(X(-0.042), Y(b));
  ctx.lineTo(X(-0.042), Y(0.665));
  ctx.quadraticCurveTo(X(-0.04), Y(0.7), X(0), Y(0.705));
  ctx.quadraticCurveTo(X(0.04), Y(0.7), X(0.042), Y(0.665));
  ctx.lineTo(X(0.042), Y(b));
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = fg;

  // divider under the top panel
  ctx.lineWidth = 0.045 * U;
  ctx.beginPath();
  ctx.moveTo(X(-0.82), Y(0.53));
  ctx.lineTo(X(0.82), Y(0.53));
  ctx.stroke();

  // lettering
  ctx.font = `700 ${0.235 * U}px Georgia, "Times New Roman", serif`;
  ctx.fillText(LINE1, X(0), Y(0.34), 1.5 * U);
  ctx.font = `700 ${0.27 * U}px Georgia, "Times New Roman", serif`;
  ctx.fillText(LINE2, X(0), Y(-0.47), 1.12 * U);

  // crossed arrows (emblem centred around y ≈ −0.05)
  const arrow = (x0: number, y0: number, x1: number, y1: number) => {
    ctx.lineWidth = 0.032 * U;
    ctx.beginPath();
    ctx.moveTo(X(x0), Y(y0));
    ctx.lineTo(X(x1), Y(y1));
    ctx.stroke();
    const a = Math.atan2(Y(y1) - Y(y0), X(x1) - X(x0));
    const L = 0.12 * U;
    ctx.beginPath();
    ctx.moveTo(X(x1), Y(y1));
    ctx.lineTo(X(x1) - L * Math.cos(a - 0.45), Y(y1) - L * Math.sin(a - 0.45));
    ctx.lineTo(X(x1) - L * Math.cos(a + 0.45), Y(y1) - L * Math.sin(a + 0.45));
    ctx.closePath();
    ctx.fill();
    ctx.lineWidth = 0.02 * U;
    for (let i = 0; i < 4; i++) {
      const t = 0.03 + i * 0.045;
      const fx = X(x0) + (X(x1) - X(x0)) * t;
      const fy = Y(y0) + (Y(y1) - Y(y0)) * t;
      for (const s of [-1, 1]) {
        ctx.beginPath();
        ctx.moveTo(fx, fy);
        ctx.lineTo(fx + 0.075 * U * Math.cos(a + s * 2.4), fy + 0.075 * U * Math.sin(a + s * 2.4));
        ctx.stroke();
      }
    }
  };
  arrow(-0.6, -0.25, 0.58, 0.13);
  arrow(0.6, -0.25, -0.58, 0.13);

  // bow and string
  ctx.lineWidth = 0.042 * U;
  ctx.beginPath();
  ctx.moveTo(X(-0.66), Y(-0.1));
  ctx.quadraticCurveTo(X(0), Y(0.22), X(0.66), Y(-0.1));
  ctx.stroke();
  ctx.lineWidth = 0.013 * U;
  ctx.beginPath();
  ctx.moveTo(X(-0.66), Y(-0.1));
  ctx.lineTo(X(0.66), Y(-0.1));
  ctx.stroke();
}

export default function Badge3D({ className = "" }: { className?: string }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let disposed = false;
    let cleanup = () => {};
    Promise.all([import("three"), import("three/addons/environments/RoomEnvironment.js")]).then(([T, { RoomEnvironment }]) => {
      const el = host.current;
      if (disposed || !el) return;

      const renderer = new T.WebGLRenderer({ alpha: true, antialias: true });
      renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
      renderer.outputColorSpace = T.SRGBColorSpace;
      renderer.toneMapping = T.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.0;
      el.appendChild(renderer.domElement);
      renderer.domElement.style.width = "100%";
      renderer.domElement.style.height = "100%";

      const scene = new T.Scene();
      const pmrem = new T.PMREMGenerator(renderer);
      const env = pmrem.fromScene(new RoomEnvironment(), 0.03).texture;
      scene.environment = env;

      const camera = new T.PerspectiveCamera(30, 1, 0.1, 100);
      camera.position.set(0, 0, 7.2);

      scene.add(new T.AmbientLight(0xffffff, 0.25));
      const key = new T.DirectionalLight(0xffffff, 2.2);
      key.position.set(3, 4, 6);
      scene.add(key);
      // siren lights orbiting the badge
      const red = new T.PointLight(0xff2a3a, 40, 12, 2);
      const blue = new T.PointLight(0x2f6bff, 40, 12, 2);
      scene.add(red, blue);

      // ---- face textures (relief + patina colour) ----
      const W = 1024;
      const H = Math.round((W * 2.6) / 2.2);
      const mk = (bg: string, fg: string, grain: boolean) => {
        const c = document.createElement("canvas");
        c.width = W;
        c.height = H;
        drawFace(c.getContext("2d")!, W, H, bg, fg, grain);
        return c;
      };
      const relief = new T.CanvasTexture(mk("#000", "#fff", false));
      const colour = new T.CanvasTexture(mk("#5f656e", "#f1f3f6", true));
      colour.colorSpace = T.SRGBColorSpace;
      const rough = new T.CanvasTexture(mk("#b3b3b3", "#4d4d4d", true));
      [relief, colour, rough].forEach((t) => (t.anisotropy = 8));

      const metal = new T.MeshStandardMaterial({ color: 0xc9ced6, metalness: 1, roughness: 0.32, envMapIntensity: 1.1 });
      const face = new T.MeshStandardMaterial({ color: 0xffffff, map: colour, metalness: 1, roughness: 1, roughnessMap: rough, bumpMap: relief, bumpScale: 12, envMapIntensity: 1 });
      const back = new T.MeshStandardMaterial({ color: 0x8d939c, metalness: 1, roughness: 0.55 });
      const mats: Material[] = [metal, face, back];

      const g = new T.Group();
      const add = (geo: BufferGeometry, mat: Material | Material[], z = 0) => {
        const m = new T.Mesh(geo, mat);
        m.position.z = z;
        g.add(m);
        return m;
      };

      // body: bevelled shield plate
      const body = new T.ExtrudeGeometry(outline(new T.Shape(), 1), { depth: 0.16, bevelEnabled: true, bevelThickness: 0.07, bevelSize: 0.06, bevelSegments: 8, curveSegments: 64 });
      body.translate(0, 0, -0.08);
      add(body, [back, metal]);

      // stamped face, slightly inset, with UVs mapped to the artwork
      const faceGeo = new T.ShapeGeometry(outline(new T.Shape(), 0.9), 64);
      const pos = faceGeo.attributes.position;
      const uv = faceGeo.attributes.uv;
      for (let i = 0; i < pos.count; i++) uv.setXY(i, (pos.getX(i) + 1.1) / 2.2, (pos.getY(i) + 1.3) / 2.6);
      add(faceGeo, face, 0.152);

      // raised rim between the plate edge and the face
      const rimShape = outline(new T.Shape(), 0.985);
      rimShape.holes.push(outline(new T.Path(), 0.9));
      const rim = new T.ExtrudeGeometry(rimShape, { depth: 0.05, bevelEnabled: true, bevelThickness: 0.025, bevelSize: 0.02, bevelSegments: 4, curveSegments: 64 });
      add(rim, metal, 0.12);

      g.rotation.x = -0.08;
      scene.add(g);

      const size = () => {
        const w = el.clientWidth || 1;
        const h = el.clientHeight || 1;
        renderer.setSize(w, h, false);
        camera.aspect = w / h;
        camera.position.z = camera.aspect < 0.85 ? 7.2 / Math.max(0.5, camera.aspect / 0.85) : 7.2;
        camera.updateProjectionMatrix();
      };
      size();
      const ro = new ResizeObserver(size);
      ro.observe(el);

      let visible = true;
      const io = new IntersectionObserver(([e]) => (visible = e.isIntersecting));
      io.observe(el);
      const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

      let frame = 0;
      const t0 = performance.now();
      const loop = (now: number) => {
        frame = requestAnimationFrame(loop);
        if (!visible) return;
        const t = still ? 1.2 : (now - t0) / 1000;
        g.rotation.y = Math.sin(t * 0.7) * 0.6;
        g.position.y = Math.sin(t * 1.1) * 0.06;
        red.position.set(Math.cos(t * 1.6) * 3.2, 1.4, Math.sin(t * 1.6) * 3.2 + 1.5);
        blue.position.set(Math.cos(t * 1.6 + Math.PI) * 3.2, -1.0, Math.sin(t * 1.6 + Math.PI) * 3.2 + 1.5);
        renderer.render(scene, camera);
      };
      frame = requestAnimationFrame(loop);

      cleanup = () => {
        cancelAnimationFrame(frame);
        ro.disconnect();
        io.disconnect();
        scene.traverse((o) => (o as Mesh).geometry?.dispose());
        mats.forEach((m) => m.dispose());
        [relief, colour, rough, env].forEach((t) => t.dispose());
        pmrem.dispose();
        renderer.dispose();
        renderer.domElement.remove();
      };
    });
    return () => {
      disposed = true;
      cleanup();
    };
  }, []);

  return <div ref={host} aria-label="3D Hyderabad Police badge" role="img" className={className} />;
}
