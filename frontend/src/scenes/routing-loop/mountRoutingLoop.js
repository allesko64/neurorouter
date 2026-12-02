/**
 * Silent looping film: "One request, three roads"
 * Built with the papercraft kit (paperkit-2d / paperkit-3d).
 *
 * v3 – 3D pass
 *  - every sign / label is now a real lit 3D paper slab (thickness, kraft edges,
 *    standing foot, cast + receive shadows) instead of a flat unlit plane
 *  - text stays on flat canvas faces, so it can never mirror
 *  - courier POST / REQUEST labels are slabs too
 *  - (all v2 clarity fixes kept: zoomed out, low blur, no overlaps, smooth walk)
 */
import * as THREE from "three";
import * as P2 from "./lib/paperkit-2d.js";
import {
  makeCard,
  boxFold,
  crossCard,
  hinge,
  paperTextures,
  paperLights,
  PaperPost,
  enableSoftShadows,
  fitShadow,
} from "./lib/paperkit-3d.js";
import { glideSchedule, polarCameraPos, smootherstep } from "./lib/paper-motion.js";
import { C } from "./palette.js";

const DURATION = 18;
const HERO_H = 3.8;

/* ------------------------------------------------------------------ */
/* small helpers                                                       */
/* ------------------------------------------------------------------ */
const FONT = '"Space Grotesk", "Inter", system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif';

function lerp(a, b, t) {
  return a + (b - a) * t;
}
function lerp3(a, b, t) {
  return [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
}
function clamp01(t) {
  return Math.max(0, Math.min(1, t));
}
function lerpAngle(a, b, t) {
  const d = ((((b - a + Math.PI) % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2)) - Math.PI;
  return a + d * t;
}
function rect(w, h) {
  return P2.shape.rect(w, h);
}
function mound(rnd, w, h, lobes = 6) {
  return P2.roughen(P2.shape.mound(rnd, { w, h, lobes, depth: 0.18 }), rnd);
}

/* ---- text helpers: always fit, always contrast ---- */
function hexToRgb(c) {
  if (typeof c !== "string" || c[0] !== "#") return null;
  let h = c.slice(1);
  if (h.length === 3) h = h.split("").map((x) => x + x).join("");
  if (h.length !== 6) return null;
  const n = parseInt(h, 16);
  if (Number.isNaN(n)) return null;
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function relLum(c) {
  const rgb = hexToRgb(c);
  if (!rgb) return null;
  const f = (v) => {
    v /= 255;
    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]);
}
/** keep `ink` if it contrasts with `bg`, otherwise fall back to near-black / white */
function readableInk(bg, ink) {
  const lb = relLum(bg);
  if (lb == null) return ink;
  const li = relLum(ink);
  if (li != null) {
    const hi = Math.max(lb, li) + 0.05;
    const lo = Math.min(lb, li) + 0.05;
    if (hi / lo >= 4.5) return ink;
  }
  return lb > 0.4 ? "#0b1220" : "#ffffff";
}

// Glyph flip for text drawn through the kit's y-up canvas (used by paintSign only).
const TEXT_FLIP_Y = true;

function drawFit(g, str, x, y, size, maxW, weight = 800) {
  const m = g.getTransform();
  const sc = Math.hypot(m.a, m.b) || 1;
  g.save();
  g.translate(x, y);
  g.scale(1 / sc, (TEXT_FLIP_Y ? -1 : 1) / sc);
  let px = Math.max(8, size * sc);
  const limit = maxW * sc;
  g.font = `${weight} ${px}px ${FONT}`;
  const w = g.measureText(str).width;
  if (w > limit) {
    px = Math.max(6, px * (limit / w));
    g.font = `${weight} ${px}px ${FONT}`;
  }
  g.fillText(str, 0, 0);
  g.restore();
}

/* ------------------------------------------------------------------ */
/* paint recipes                                                       */
/* ------------------------------------------------------------------ */
function paintFill(col, opts = {}) {
  return (P) => {
    P.gradient(P2.shade(col, 0.14), P2.shade(col, -0.14), 0.45);
    P.felt(0.4);
    if (opts.stripe) P.marks("stripe", { color: P2.shade(col, -0.32), alpha: 0.42, size: 0.08 });
    if (opts.dots) P.marks("dot", { color: P2.shade(col, 0.35), alpha: 0.35, size: 0.03, density: 0.35 });
    if (opts.brick) P.marks("brick", { color: P2.shade(col, -0.35), alpha: 0.35, size: 0.07 });
    P.innerShade(P2.shade(col, -0.5), { alpha: 0.34, blurPx: 6 });
  };
}

function paintWall(col) {
  return (P) => {
    P.gradient(P2.shade(col, 0.12), P2.shade(col, -0.1), 0.5);
    P.marks("brick", { color: P2.shade(col, -0.32), alpha: 0.38, size: 0.07 });
    P.marks("dot", { color: P2.shade(col, 0.28), alpha: 0.25, size: 0.025, density: 0.25 });
    P.innerShade(P2.shade(col, -0.42), { alpha: 0.3, blurPx: 7 });
  };
}

function paintRoof(col) {
  return (P) => {
    P.gradient(P2.shade(col, 0.2), P2.shade(col, -0.16), 0.45);
    P.marks("scallop", { color: P2.shade(col, -0.28), alpha: 0.5, size: 0.1 });
    P.innerShade(P2.shade(col, -0.48), { alpha: 0.36, blurPx: 6 });
  };
}

function paintBush(col, berry = C.accentSoft) {
  return (P) => {
    P.gradient(P2.shade(col, 0.16), P2.shade(col, -0.16), 0.4);
    P.marks("scallop", { color: P2.shade(col, -0.26), alpha: 0.45, size: 0.12 });
    P.marks("dot", { color: berry, alpha: 0.45, size: 0.05, density: 0.35 });
    P.innerShade(P2.shade(col, -0.48), { alpha: 0.36, blurPx: 6 });
  };
}

function paintTree(leaf, trunk) {
  return (P) => {
    const { box } = P;
    P.fill(leaf);
    P.draw((g) => {
      g.fillStyle = trunk;
      g.fillRect(box.x0 + box.w * 0.38, box.y0, box.w * 0.24, box.h * 0.35);
    });
    P.marks("leaf", { color: P2.shade(leaf, -0.25), alpha: 0.45, size: 0.1, density: 0.8 });
    P.marks("dot", { color: P2.shade(leaf, 0.35), alpha: 0.35, size: 0.04, density: 0.3 });
    P.innerShade(P2.shade(leaf, -0.5), { alpha: 0.35, blurPx: 6 });
  };
}

/**
 * Flat canvas label (plain 2D canvas, never mirrored).
 * Used as the printed face of the 3D slabs below.
 */
function drawLabelCanvas(w, h, bg, lines, frameInk, px = 160, paintRows = null) {
  const W = Math.max(64, Math.round(w * px));
  const H = Math.max(64, Math.round(h * px));
  const c = document.createElement("canvas");
  c.width = W;
  c.height = H;
  const g = c.getContext("2d");
  const text = readableInk(bg, frameInk);

  g.fillStyle = frameInk;
  g.fillRect(0, 0, W, H);
  g.fillStyle = bg;
  const m = Math.round(Math.min(W, H) * 0.055);
  g.fillRect(m, m, W - 2 * m, H - 2 * m);

  if (paintRows) {
    paintRows(g, W, H, text);
  } else {
    g.fillStyle = text;
    g.textAlign = "center";
    g.textBaseline = "middle";
    const n = lines.length;
    lines.forEach((line, i) => {
      let size = H * (n === 1 ? 0.36 : i === 0 ? 0.26 : 0.18);
      g.font = `800 ${size}px ${FONT}`;
      const maxW = W * 0.82;
      const tw = g.measureText(line).width;
      if (tw > maxW) {
        size *= maxW / tw;
        g.font = `800 ${size}px ${FONT}`;
      }
      const y = n === 1 ? H * 0.5 : H * (0.36 + i * 0.28);
      g.fillText(line, W / 2, y);
    });
  }
  return c;
}

/**
 * A real 3D paper slab: thick box, kraft edges, printed front + back,
 * lit by the scene lights (a little emissive so the print stays crisp),
 * optionally standing on a small paper foot.
 * Origin = bottom centre (foot:true) or centre (foot:false).
 */
function labelSlab(w, h, canvas, { depth = 0.14, foot = true } = {}) {
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;

  const face = new THREE.MeshStandardMaterial({
    map: tex,
    emissive: new THREE.Color(0xffffff),
    emissiveMap: tex,
    emissiveIntensity: 0.32,
    roughness: 0.92,
    metalness: 0,
  });
  const edge = new THREE.MeshStandardMaterial({
    color: new THREE.Color(C.kraft),
    roughness: 0.96,
    metalness: 0,
  });

  const group = new THREE.Group();
  const footH = foot ? Math.min(0.5, Math.max(0.3, h * 0.16)) : 0;

  const geo = new THREE.BoxGeometry(w, h, depth);
  if (foot) geo.translate(0, footH + h / 2, 0);
  // BoxGeometry order: +x, -x, +y, -y, +z (front), -z (back)
  const slab = new THREE.Mesh(geo, [edge, edge, edge, edge, face, face]);
  slab.castShadow = true;
  slab.receiveShadow = true;
  group.add(slab);

  if (foot) {
    const plate = new THREE.Mesh(new THREE.BoxGeometry(Math.min(w * 0.8, 2.4), 0.09, 1.0), edge);
    plate.position.set(0, 0.045, 0);
    plate.castShadow = true;
    plate.receiveShadow = true;
    group.add(plate);
    for (const sx of [-0.28, 0.28]) {
      const leg = new THREE.Mesh(new THREE.BoxGeometry(0.16, footH + 0.04, 0.12), edge);
      leg.position.set(w * sx, (footH + 0.04) / 2 + 0.09, 0);
      leg.castShadow = true;
      leg.receiveShadow = true;
      group.add(leg);
    }
  }
  return group;
}

/** Legacy paint for rare makeCard uses. Prefer labelSlab for readable type. */
function paintSign(bg, lines, ink = C.ink) {
  const text = readableInk(bg, ink);
  return (P) => {
    const { box } = P;
    P.fill(bg);
    P.felt(0.15);
    P.draw((g) => {
      const cx = box.x0 + box.w * 0.5;
      g.fillStyle = ink;
      g.fillRect(box.x0 + box.w * 0.035, box.y0 + box.h * 0.05, box.w * 0.93, box.h * 0.9);
      g.fillStyle = bg;
      g.fillRect(box.x0 + box.w * 0.075, box.y0 + box.h * 0.1, box.w * 0.85, box.h * 0.8);
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.fillStyle = text;
      const n = lines.length;
      const maxW = box.w * 0.8;
      lines.forEach((line, i) => {
        const base = box.h * (n === 1 ? 0.4 : i === 0 ? 0.3 : 0.26);
        const y = n === 1 ? box.y0 + box.h * 0.5 : box.y0 + box.h * (0.35 + i * 0.32);
        drawFit(g, line, cx, y, base, maxW, i === 0 ? 800 : 700);
      });
    });
    P.innerShade(P2.shade(bg, -0.35), { alpha: 0.16, blurPx: 4 });
  };
}

/* ------------------------------------------------------------------ */
/* layout curves (shared by the printed ground, the courier and props) */
/* ------------------------------------------------------------------ */
const CURVE_A = { p0: [0, 14], c: [0.3, 7.2], p1: [0, 2.4] }; // entrance road
const CURVE_B = { p0: [0, 2.4], c: [-4.7, 0.0], p1: [-9.4, -4.8] }; // route 1 (courier)
const CURVE_C = { p0: [0, 2.4], c: [0.2, -2.2], p1: [0.1, -6.2] }; // route 2
const CURVE_D = { p0: [0, 2.4], c: [4.7, 0.0], p1: [9.4, -4.8] }; // route 3

function bez(s, t) {
  const u = 1 - t;
  return [
    u * u * s.p0[0] + 2 * u * t * s.c[0] + t * t * s.p1[0],
    u * u * s.p0[1] + 2 * u * t * s.c[1] + t * t * s.p1[1],
  ];
}
function bezTan(s, t) {
  const u = 1 - t;
  return [
    2 * u * (s.c[0] - s.p0[0]) + 2 * t * (s.p1[0] - s.c[0]),
    2 * u * (s.c[1] - s.p0[1]) + 2 * t * (s.p1[1] - s.c[1]),
  ];
}
/** point on route-1 curve, pushed sideways: off>0 = far side (up-screen), off<0 = near side */
function onB(t, off) {
  const [x, z] = bez(CURVE_B, t);
  const [dx, dz] = bezTan(CURVE_B, t);
  const L = Math.hypot(dx, dz) || 1;
  return [x + (-dz / L) * off, z + (dx / L) * off];
}

/** every position that matters, defined once so nothing collides */
const LAY = {
  gateZ: 10.4,
  flagDiff: [-3.5, 7.7],
  flagRisk: [3.5, 7.7],
  board: [6.6, 5.7],
  why: [6.9, 1.3],
  lab: [-7.2, 9.2],
  forkL: [-3.3, 3.8],
  forkM: [0.6, -1.4],
  forkR: [3.3, 3.8],
  cottage: [-9.6, -8.4],
  library: [0.1, -9.2],
  tower: [9.6, -8.4],
  receipt: [-5.4, -10.4],
  print: [-13.4, -8.2],
  samples: [0.4, 0.6, 0.8].map((t) => onB(t, 3.2)),
  scale: onB(0.55, -3.4),
  passGate: onB(0.93, -3.8),
  bridge: bez(CURVE_B, 0.5),
};

/* ------------------------------------------------------------------ */
/**
 * @param {HTMLElement} container
 * @param {{ dpr?: number }} [opts]
 */
export function mountRoutingLoop(container, opts = {}) {
  const width = () => Math.max(1, container.clientWidth);
  const height = () => Math.max(1, container.clientHeight);
  const dprCap = opts.dpr ?? 2;

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: false,
    powerPreference: "high-performance",
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, dprCap));
  renderer.setSize(width(), height(), false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  container.appendChild(renderer.domElement);
  Object.assign(renderer.domElement.style, {
    display: "block",
    width: "100%",
    height: "100%",
  });

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(C.ground);

  const camera = new THREE.PerspectiveCamera(26, width() / height(), 0.35, 160);
  const paper = paperTextures(renderer, {
    color: "#f0f7ff",
    seed: 41,
    size: 512,
    unitsPerTile: 5.5,
  });

  const lights = paperLights(scene, {
    key: "#fff1d6",
    keyIntensity: 2.7,
    keyDir: [-0.7, 1.0, 0.55],
    fill: "#dbeafe",
    fillIntensity: 1.2,
    fillDir: [0.55, 0.5, 1.0],
    sky: "#e0f2fe",
    ground: "#64748b",
    skyIntensity: 0.55,
    target: new THREE.Vector3(0, 0, 0),
    shadowExtent: 30,
    mapSize: 2048,
    distance: 60,
  });
  enableSoftShadows(lights.key, { softness: 0.22, maxPenumbra: 0.8 });

  // Gentle depth-of-field + haze: the whole stage stays readable.
  const post = new PaperPost(renderer, scene, camera, {
    focusBand: 0.6,
    ramp: 0.5,
    maxBlur: 3,
    haze: C.haze,
    hazeStart: 34,
    hazeEnd: 95,
    hazeAmount: 0.06,
    aoTint: C.shadow,
    shadowTint: C.shadow,
    grain: 0.005,
  });

  const world = new THREE.Group();
  scene.add(world);
  const hinges = [];
  /** @type {{ hinge: any, x: number, z: number }[]} */
  const billboards = [];

  const cardOpts = (seed = 1, extra = {}) => ({
    paper,
    thickness: 0.08,
    edgeWidth: 0.055,
    pxPerUnit: 96,
    seed,
    ...extra,
  });

  function placeCard(pts, paint, {
    x = 0, z = 0, yaw = 0, open = 1, delay = 0, seed = 1,
    parent = world, px = 96, billboard = false, bothSides = false,
  } = {}) {
    const mesh = makeCard(pts, {
      ...cardOpts(seed, { pxPerUnit: px }),
      paint,
      back: bothSides || billboard ? paint : "kraft",
    });
    const h = hinge(mesh, {
      at: new THREE.Vector3(x, 0, z),
      yaw,
      open,
      delay,
      size: 0.35,
    });
    parent.add(h.group);
    hinges.push(h);
    if (billboard) billboards.push({ hinge: h, x, z });
    return h;
  }

  function placeNode(node, { x = 0, z = 0, yaw = 0, open = 1, delay = 0, parent = world } = {}) {
    const h = hinge(node, {
      at: new THREE.Vector3(x, 0, z),
      yaw,
      open,
      delay,
      size: 0.4,
    });
    parent.add(h.group);
    hinges.push(h);
    return h;
  }

  /** Readable camera-facing 3D paper sign (thick lit slab on a foot). */
  function sign(w, h, bg, lines, ink, [x, z], _seed, extra = {}) {
    const open = extra.open ?? 1;
    const canvas = extra.canvas || drawLabelCanvas(w, h, bg, lines, ink, extra.px || 180);
    const slab = labelSlab(w, h, canvas, { depth: extra.depth ?? 0.14, foot: extra.foot ?? true });
    const hng = hinge(slab, {
      at: new THREE.Vector3(x, 0, z),
      yaw: 0,
      open,
      size: 0.4,
    });
    world.add(hng.group);
    hinges.push(hng);
    billboards.push({ hinge: hng, x, z });
    return hng;
  }

  /* ---------------- keep-clear zones for scenery ---------------- */
  const zones = [];
  const reserve = ([x, z], r) => zones.push([x, z, r]);
  const curvePts = [CURVE_A, CURVE_B, CURVE_C, CURVE_D].flatMap((cv) =>
    Array.from({ length: 31 }, (_, i) => bez(cv, i / 30)),
  );
  function nearPath(x, z) {
    let m = 1e9;
    for (const p of curvePts) m = Math.min(m, Math.hypot(x - p[0], z - p[1]));
    return m;
  }
  function free(x, z, pad = 0) {
    if (nearPath(x, z) < 2.9 + pad * 0.5) return false;
    for (const [zx, zz, zr] of zones) if (Math.hypot(x - zx, z - zz) < zr + pad) return false;
    return true;
  }
  reserve(LAY.flagDiff, 2.6);
  reserve(LAY.flagRisk, 2.6);
  reserve(LAY.board, 3.2);
  reserve(LAY.why, 2.6);
  reserve(LAY.lab, 3.8);
  reserve(LAY.forkL, 2.4);
  reserve(LAY.forkM, 2.4);
  reserve(LAY.forkR, 2.4);
  reserve(LAY.cottage, 3.4);
  reserve(LAY.library, 3.6);
  reserve(LAY.tower, 3.4);
  reserve(LAY.receipt, 3.2);
  reserve(LAY.print, 2.4);
  LAY.samples.forEach((p) => reserve(p, 2.2));
  reserve(LAY.scale, 2.4);
  reserve(LAY.passGate, 2.6);
  reserve([0, LAY.gateZ], 4.2);

  /* ---------------- printed ground (sharp) ---------------- */
  const GW = 2600;
  const GH = 2000;
  const ppu = GW / 52; // 50 px per world unit
  const groundGeo = new THREE.PlaneGeometry(52, 40);
  const groundCanvas = document.createElement("canvas");
  groundCanvas.width = GW;
  groundCanvas.height = GH;
  {
    const g = groundCanvas.getContext("2d");
    const X = (x) => (x + 26) * ppu;
    const Z = (z) => (z + 20) * ppu;
    const k = ppu / 24.6;
    const grnd = P2.rng(77);
    g.fillStyle = C.ground;
    g.fillRect(0, 0, GW, GH);
    for (let i = 0; i < 28; i++) {
      const cx = grnd() * GW;
      const cy = grnd() * GH;
      const r = (60 + grnd() * 160) * k;
      const col = grnd() < 0.55 ? C.wash : C.washWarm;
      const grd = g.createRadialGradient(cx, cy, 0, cx, cy, r);
      grd.addColorStop(0, P2.rgba(col, 0.7));
      grd.addColorStop(1, P2.rgba(col, 0));
      g.fillStyle = grd;
      g.beginPath();
      g.arc(cx, cy, r, 0, 7);
      g.fill();
    }
    // soft kraft pools under each house
    for (const [p, pr] of [
      [LAY.cottage, 5.2],
      [LAY.library, 5.0],
      [LAY.tower, 4.8],
      [LAY.lab, 4.2],
    ]) {
      const grd = g.createRadialGradient(X(p[0]), Z(p[1]), 0, X(p[0]), Z(p[1]), pr * ppu);
      grd.addColorStop(0, P2.rgba(C.kraft, 0.6));
      grd.addColorStop(1, P2.rgba(C.kraft, 0));
      g.fillStyle = grd;
      g.beginPath();
      g.arc(X(p[0]), Z(p[1]), pr * ppu, 0, 7);
      g.fill();
    }

    const strokeCurve = (cv) => {
      g.beginPath();
      g.moveTo(X(cv.p0[0]), Z(cv.p0[1]));
      g.quadraticCurveTo(X(cv.c[0]), Z(cv.c[1]), X(cv.p1[0]), Z(cv.p1[1]));
      g.stroke();
    };
    g.strokeStyle = C.path;
    g.lineWidth = 2.8 * ppu;
    g.lineCap = "round";
    g.lineJoin = "round";
    [CURVE_A, CURVE_B, CURVE_C, CURVE_D].forEach(strokeCurve);

    // road edges on the entrance
    g.strokeStyle = P2.rgba(C.pathEdge, 0.75);
    g.lineWidth = 0.35 * ppu;
    for (const sd of [-1.5, 1.5]) {
      g.beginPath();
      g.moveTo(X(sd), Z(14));
      g.quadraticCurveTo(X(sd + 0.3), Z(7.2), X(sd * 0.4), Z(2.4));
      g.stroke();
    }
    // dashed centre line
    g.setLineDash([0.5 * ppu, 0.45 * ppu]);
    g.strokeStyle = P2.rgba(C.accentSoft, 0.6);
    g.lineWidth = 0.12 * ppu;
    g.beginPath();
    g.moveTo(X(0), Z(13.6));
    g.quadraticCurveTo(X(0.3), Z(7.2), X(0), Z(2.6));
    g.stroke();
    g.setLineDash([]);

    // pebbles along the roads
    for (let i = 0; i < 520; i++) {
      const cv = [CURVE_A, CURVE_A, CURVE_B, CURVE_C, CURVE_D][Math.floor(grnd() * 5)];
      const [px, pz] = bez(cv, grnd());
      const x = px + (grnd() - 0.5) * 2.4;
      const z = pz + (grnd() - 0.5) * 2.4;
      g.fillStyle = grnd() < 0.5 ? P2.rgba(C.pathEdge, 0.4) : P2.rgba("#ffffff", 0.75);
      g.beginPath();
      g.ellipse(X(x), Z(z), (1.1 + grnd() * 2) * k, (0.7 + grnd()) * k, grnd() * 3, 0, 7);
      g.fill();
    }
    // tiny grass ticks (only where it is actually grass)
    for (let i = 0; i < 700; i++) {
      const x = (grnd() - 0.5) * 48;
      const z = (grnd() - 0.5) * 36;
      if (nearPath(x, z) < 1.8) continue;
      g.strokeStyle = P2.rgba(C.bushB, 0.35);
      g.lineWidth = 1.2 * k;
      g.beginPath();
      g.moveTo(X(x), Z(z));
      g.lineTo(X(x + (grnd() - 0.5) * 0.3), Z(z) - (3 + grnd() * 5) * k);
      g.stroke();
    }
  }
  const groundTex = new THREE.CanvasTexture(groundCanvas);
  groundTex.colorSpace = THREE.SRGBColorSpace;
  groundTex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy?.() ?? 4);
  const groundMat = new THREE.MeshStandardMaterial({ map: groundTex, roughness: 0.95, metalness: 0 });
  const ground = new THREE.Mesh(groundGeo, groundMat);
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  world.add(ground);

  const rnd = P2.rng(201);

  /* ---------------- scenery (never on roads, signs or houses) ---------------- */
  for (let i = 0, placed = 0; i < 160 && placed < 34; i++) {
    const x = (rnd() - 0.5) * 38;
    const z = (rnd() - 0.5) * 30;
    const w = 1.4 + rnd() * 1.8;
    if (!free(x, z, w * 0.5)) continue;
    placed++;
    placeCard(mound(rnd, w, w * (0.4 + rnd() * 0.2), 5 + (i % 4)), paintBush(rnd() < 0.5 ? C.bush : C.bushB), {
      x, z, yaw: (rnd() - 0.5) * 0.9, open: 1, seed: 40 + i,
    });
  }

  // background hill sails
  for (let i = 0; i < 7; i++) {
    const x = -19 + i * 6.4;
    const z = -16 - (i % 2) * 1.4;
    const h = 4.5 + (i % 3) * 0.8;
    placeCard(
      P2.roughen([[-3, 0], [3, 0], [2.2, h], [0, h + 0.8], [-2.2, h]], rnd),
      paintFill(P2.shade(C.wash, -0.08 + i * 0.02)),
      { x, z, yaw: 0.1, open: 1, seed: 90 + i },
    );
  }

  function tree(x, z, scale = 1, seed = 100) {
    const h = 4.2 * scale;
    const w = 3.2 * scale;
    const pts = mound(rnd, w, h, 7);
    const node = crossCard(pts, {
      ...cardOpts(seed),
      paint: paintTree(rnd() < 0.5 ? "#5b7c9a" : "#3d5a80", C.ink),
    });
    placeNode(node, { x, z, yaw: (rnd() - 0.5) * 0.4, open: 1 });
  }

  /** decorative ring; "back" clusters only use the area behind/beside a house */
  function cluster(cx, cz, items, { full = false } = {}) {
    items.forEach((kind, i) => {
      const n = items.length;
      const a = full ? (i / n) * Math.PI * 2 + 0.35 : Math.PI * (1.05 + 0.9 * (i / Math.max(1, n - 1)));
      const r = (full ? 3.2 : 4.5) + (i % 3) * 0.7;
      const x = cx + Math.cos(a) * r;
      const z = cz + Math.sin(a) * r * 0.8;
      if (!free(x, z, 0.8)) return;
      if (kind === "bush") {
        placeCard(mound(rnd, 2.3, 1.25, 6), paintBush(C.bushB, C.flowerB), { x, z, yaw: a, seed: 200 + i, open: 1 });
      } else if (kind === "flower") {
        placeCard(mound(rnd, 1.7, 1.0, 8), paintBush(C.flower, "#ffffff"), { x, z, yaw: a, seed: 220 + i, open: 1 });
      } else if (kind === "lamp") {
        placeCard(rect(0.4, 3.0), (P) => {
          const { box } = P;
          P.fill(C.ink);
          P.draw((g) => {
            g.fillStyle = C.accentSoft;
            g.beginPath();
            g.arc(box.x0 + box.w * 0.5, box.y0 + box.h * 0.82, box.w * 0.42, 0, 7);
            g.fill();
          });
        }, { x, z, yaw: 0, seed: 240 + i, open: 1, px: 80, bothSides: true });
      } else if (kind === "fence") {
        placeCard(rect(2.6, 1.2), paintFill(C.fence, { stripe: true }), { x, z, yaw: a + Math.PI / 2, seed: 260 + i, open: 1 });
      } else if (kind === "crate") {
        placeCard(rect(1.3, 1.1), paintFill(C.kraft, { stripe: true }), { x, z, yaw: a, seed: 280 + i, open: 1 });
      } else if (kind === "bench") {
        placeCard(rect(2.0, 0.95), paintFill(C.wood, { stripe: true }), { x, z, yaw: a, seed: 300 + i, open: 1 });
      } else if (kind === "rock") {
        placeCard(mound(rnd, 1.5, 1.0, 4), paintFill(C.stone, { dots: true }), { x, z, yaw: a, seed: 320 + i, open: 1 });
      } else if (kind === "barrel") {
        placeCard(rect(1.0, 1.35), paintFill(C.wood, { stripe: true }), { x, z, yaw: a, seed: 330 + i, open: 1 });
      } else if (kind === "post") {
        placeCard(rect(0.35, 2.2), paintFill(C.ink), { x, z, yaw: 0, seed: 340 + i, open: 1, bothSides: true });
      }
    });
  }

  cluster(LAY.cottage[0], LAY.cottage[1], ["bush", "flower", "fence", "lamp", "bench", "flower", "rock", "barrel", "bush", "post"]);
  cluster(LAY.library[0], LAY.library[1], ["crate", "bush", "lamp", "fence", "crate", "bench", "rock", "barrel", "flower", "post"]);
  cluster(LAY.tower[0], LAY.tower[1], ["rock", "lamp", "bush", "fence", "rock", "flower", "barrel", "post", "bush", "bench"]);
  cluster(12.2, 9.0, ["bush", "flower", "lamp", "rock", "bush", "crate"], { full: true });

  tree(-15.5, -5.5, 1.1, 101);
  tree(-14.5, -12.5, 0.95, 102);
  tree(-3.2, -13.4, 0.9, 104);
  tree(3.8, -12.2, 1.15, 103);
  tree(7.8, -12.0, 1.0, 106);
  tree(13.8, -4.6, 1.05, 105);
  tree(-15.5, 3.5, 0.85, 107);
  tree(15.0, 2.0, 0.9, 108);

  // path lamps: only where they don't touch signs or the gate
  for (const [x, z] of [[-2.2, 12.6], [2.2, 12.6], [-2.2, 5.6], [2.2, 5.6]]) {
    placeCard(rect(0.35, 2.7), (P) => {
      const { box } = P;
      P.fill(C.ink);
      P.draw((g) => {
        g.fillStyle = C.accentSoft;
        g.fillRect(box.x0 + box.w * 0.1, box.y0 + box.h * 0.75, box.w * 0.8, box.h * 0.18);
      });
    }, { x, z, yaw: 0, seed: 350 + Math.abs(x * 3 + z), open: 1, bothSides: true, px: 70 });
  }

  /* ---------------- fork signposts ---------------- */
  sign(2.8, 2.2, "#ffffff", ["← 1", "cheap"], C.roofCottage, LAY.forkL, 360);
  sign(2.8, 2.2, "#ffffff", ["↑ 2", "mid"], C.roofLibrary, LAY.forkM, 361);
  sign(2.8, 2.2, "#ffffff", ["3 →", "large"], C.roofTower, LAY.forkR, 362);

  /* ---------------- entrance gate ---------------- */
  const gateL = makeCard(rect(0.45, 3.6), { ...cardOpts(11), paint: paintFill(C.ink) });
  gateL.position.set(-1.9, 0, 0);
  const gateR = makeCard(rect(0.45, 3.6), { ...cardOpts(12), paint: paintFill(C.ink) });
  gateR.position.set(1.9, 0, 0);
  const gateBeam = makeCard(rect(4.6, 1.1), {
    ...cardOpts(13),
    paint: paintFill(C.accent),
  });
  gateBeam.position.set(0, 3.45, 0.06);
  const gateGroup = new THREE.Group();
  gateGroup.add(gateL, gateR, gateBeam);
  const gateHinge = placeNode(gateGroup, { x: 0, z: LAY.gateZ, yaw: 0, open: 1 });
  // 3D readable labels (slabs with a foot)
  sign(3.2, 1.0, C.accent, ["NEURO"], "#ffffff", [0, LAY.gateZ + 0.9], 13);
  const doorHinge = sign(2.6, 2.4, "#ffffff", ["ENTER"], C.accent, [0, LAY.gateZ - 0.45], 14, {
    open: 0.12,
  });

  /* ---------------- signals lab ---------------- */
  const lab = boxFold({
    ...cardOpts(20),
    w: 4.6,
    d: 3.2,
    wallH: 2.9,
    paints: {
      front: (P) => {
        paintWall(C.wall)(P);
        const { box } = P;
        P.draw((g) => {
          g.fillStyle = C.window;
          g.fillRect(box.x0 + box.w * 0.14, box.y0 + box.h * 0.4, box.w * 0.24, box.h * 0.32);
          g.fillRect(box.x0 + box.w * 0.62, box.y0 + box.h * 0.4, box.w * 0.24, box.h * 0.32);
          g.fillStyle = C.accent;
          g.fillRect(box.x0 + box.w * 0.12, box.y0 + box.h * 0.74, box.w * 0.76, box.h * 0.22);
        });
      },
      gable: paintWall(P2.shade(C.wall, -0.05)),
      roof: paintRoof(C.roofLibrary),
    },
  });
  const labHinge = placeNode(lab, { x: LAY.lab[0], z: LAY.lab[1], yaw: 0.2, open: 1 });

  const flagDiffH = sign(3.0, 2.4, C.flagDiff, ["Difficulty", "LOW"], C.ink, LAY.flagDiff, 21, { open: 0 });
  const flagRiskH = sign(3.0, 2.4, C.flagRisk, ["Risk", "LOW"], "#ffffff", LAY.flagRisk, 22, { open: 0 });

  const boardCanvas = drawLabelCanvas(3.8, 3.2, "#ffffff", [], C.accent, 190, (g, W, H) => {
    g.fillStyle = C.accent;
    g.fillRect(0, H * 0.82, W, H * 0.18);
    g.fillStyle = "#ffffff";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.font = `800 ${H * 0.1}px ${FONT}`;
    g.fillText("DECISION", W / 2, H * 0.91);

    const rows = [
      { t: "1  cheap · fast", pick: true },
      { t: "2  balanced", pick: false },
      { t: "3  powerful", pick: false },
    ];
    rows.forEach((row, i) => {
      const y = H * (0.08 + i * 0.24);
      g.fillStyle = row.pick ? C.accentSoft : "#e2e8f0";
      g.fillRect(W * 0.06, y, W * 0.88, H * 0.2);
      g.fillStyle = C.ink;
      g.textAlign = "left";
      g.font = `${row.pick ? 800 : 700} ${H * 0.095}px ${FONT}`;
      g.fillText(row.t, W * 0.1, y + H * 0.1);
      if (row.pick) {
        g.fillStyle = C.accent;
        g.textAlign = "right";
        g.font = `800 ${H * 0.085}px ${FONT}`;
        g.fillText("PICK →", W * 0.9, y + H * 0.1);
      }
    });
  });
  const boardH = sign(3.8, 3.2, "#ffffff", ["DECISION"], C.accent, LAY.board, 23, {
    open: 0,
    canvas: boardCanvas,
  });

  const whyH = sign(3.0, 2.0, C.ink, ["Why route 1?", "easy + safe"], "#ffffff", LAY.why, 25, { open: 0 });

  /* ---------------- houses ---------------- */
  function house(roof, { w = 3.5, d = 2.7, wallH = 2.5, seed = 30 } = {}) {
    return boxFold({
      ...cardOpts(seed),
      w, d, wallH,
      paints: {
        front: (P) => {
          paintWall(C.wall)(P);
          const { box } = P;
          P.draw((g) => {
            g.fillStyle = C.window;
            g.fillRect(box.x0 + box.w * 0.14, box.y0 + box.h * 0.42, box.w * 0.22, box.h * 0.3);
            g.fillRect(box.x0 + box.w * 0.64, box.y0 + box.h * 0.42, box.w * 0.22, box.h * 0.3);
            g.fillStyle = C.accent;
            g.fillRect(box.x0 + box.w * 0.36, box.y0 + box.h * 0.06, box.w * 0.28, box.h * 0.44);
          });
        },
        gable: paintWall(P2.shade(C.wall, -0.05)),
        roof: paintRoof(roof),
      },
    });
  }

  placeNode(house(C.roofCottage, { seed: 31, wallH: 2.4, w: 3.4 }), {
    x: LAY.cottage[0], z: LAY.cottage[1], yaw: 0.1, open: 1,
  });
  placeNode(house(C.roofLibrary, { seed: 32, wallH: 3.0, w: 3.8, d: 3.0 }), {
    x: LAY.library[0], z: LAY.library[1], yaw: 0, open: 1,
  });
  placeNode(house(C.roofTower, { seed: 33, wallH: 5.6, w: 2.8, d: 2.6 }), {
    x: LAY.tower[0], z: LAY.tower[1], yaw: -0.1, open: 1,
  });
  // route badges in front of each house (3D slabs)
  sign(2.4, 1.1, "#ffffff", ["Route 1", "cheap"], C.roofCottage, [LAY.cottage[0], LAY.cottage[1] + 2.6], 51);
  sign(2.4, 1.1, "#ffffff", ["Route 2", "mid"], C.roofLibrary, [LAY.library[0], LAY.library[1] + 2.6], 52);
  sign(2.4, 1.1, "#ffffff", ["Route 3", "large"], C.roofTower, [LAY.tower[0], LAY.tower[1] + 2.6], 53);

  /* ---------------- confidence zone (all props sit BESIDE the road) ---------------- */
  const [brx, brz] = LAY.bridge;
  const [btx, btz] = bezTan(CURVE_B, 0.5);
  const bridgeDeck = makeCard(rect(4.8, 1.3), { ...cardOpts(40), paint: paintFill(C.wood, { stripe: true }) });
  bridgeDeck.rotation.x = -Math.PI / 2;
  bridgeDeck.position.set(0, 0.03, 0.65);
  const bridgeGroup = new THREE.Group();
  bridgeGroup.add(bridgeDeck);
  [[-2.2, -0.95], [2.2, -0.95], [-2.2, 0.95], [2.2, 0.95]].forEach(([px, pz], i) => {
    const m = makeCard(rect(0.3, 1.5), { ...cardOpts(41 + i), paint: paintFill(C.ink) });
    m.position.set(px, 0, pz);
    bridgeGroup.add(m);
  });
  placeNode(bridgeGroup, { x: brx, z: brz, yaw: Math.atan2(-btz, btx), open: 1 });

  const scaleBase = makeCard(rect(1.8, 0.45), { ...cardOpts(43), paint: paintFill(C.stone) });
  const scaleArm = makeCard(rect(2.6, 0.24), { ...cardOpts(44), paint: paintFill(C.ink) });
  scaleArm.position.set(0, 1.2, 0);
  const scaleGroup = new THREE.Group();
  scaleGroup.add(scaleBase, scaleArm);
  const scaleH = placeNode(scaleGroup, { x: LAY.scale[0], z: LAY.scale[1], yaw: -0.2, open: 0 });

  const sampleSpecs = [
    ["Speed", "OK"],
    ["Cost", "LOW"],
    ["Quality", "OK"],
  ];
  const samples = sampleSpecs.map((lines, i) =>
    sign(2.0, 2.4, "#ffffff", lines, C.accent, LAY.samples[i], 45 + i, { open: 0 }),
  );

  const confGateH = sign(3.0, 2.6, C.teal, ["PASS", "confidence ok"], "#ffffff", LAY.passGate, 48, { open: 0.05 });

  sign(2.6, 1.8, C.stone, ["PRINT"], C.ink, LAY.print, 55);
  const receiptH = sign(4.0, 2.8, "#ffffff", ["Route 1", "cheap · fast"], C.accent, LAY.receipt, 56, { open: 0 });

  /* ---------------- courier: clear postman, REQUEST on the BACK ---------------- */
  const courier = new THREE.Group();
  const T = 0.08;
  function doll(pts, paint, seed, { x = 0, y = 0, z = 0, ry = 0 } = {}) {
    const m = makeCard(pts, {
      ...cardOpts(seed, { pxPerUnit: 140, thickness: T, folds: [] }),
      paint,
      back: paint,
    });
    m.position.set(x, y, z);
    m.rotation.y = ry;
    courier.add(m);
    return m;
  }

  // boots + legs
  doll(rect(0.55, 0.35), paintFill("#0f172a"), 58, { x: -0.34, y: 0, z: 0.05 });
  doll(rect(0.55, 0.35), paintFill("#0f172a"), 59, { x: 0.34, y: 0, z: 0.05 });
  doll(rect(0.48, 1.2), paintFill(C.pants), 60, { x: -0.34, y: 0.28, z: 0 });
  doll(rect(0.48, 1.2), paintFill(C.pants), 61, { x: 0.34, y: 0.28, z: 0 });
  // coat (no text — labels are slabs)
  doll(rect(1.7, 2.05), (P) => {
    const { box } = P;
    P.gradient(P2.shade(C.cloak, 0.16), P2.shade(C.cloakDark, -0.08), 0.5);
    P.draw((g) => {
      g.fillStyle = C.cloakDark;
      g.fillRect(box.x0 + box.w * 0.18, box.y0 + box.h * 0.82, box.w * 0.64, box.h * 0.14);
      g.fillStyle = C.satchel;
      for (let i = 0; i < 3; i++) {
        g.beginPath();
        g.arc(box.x0 + box.w * 0.5, box.y0 + box.h * (0.35 + i * 0.16), box.w * 0.045, 0, 7);
        g.fill();
      }
    });
    P.innerShade(P2.shade(C.cloakDark, -0.4), { alpha: 0.35, blurPx: 4 });
  }, 62, { x: 0, y: 1.15, z: 0 });
  // POST badge on chest (thin 3D slab)
  {
    const slab = labelSlab(0.95, 0.45, drawLabelCanvas(0.95, 0.45, "#ffffff", ["POST"], C.accent, 220), {
      depth: 0.07,
      foot: false,
    });
    slab.position.set(0, 2.35, 0.12);
    courier.add(slab);
  }
  // arms + hands
  doll(rect(0.4, 1.35), paintFill(C.cloakDark), 63, { x: -1.05, y: 1.35, z: 0.04 });
  doll(rect(0.4, 1.35), paintFill(C.cloakDark), 64, { x: 1.05, y: 1.35, z: 0.04 });
  doll(rect(0.32, 0.32), paintFill(C.skin), 69, { x: -1.05, y: 1.2, z: 0.08 });
  doll(rect(0.32, 0.32), paintFill(C.skin), 70, { x: 1.05, y: 1.2, z: 0.08 });
  // head
  doll(rect(1.05, 1.05), (P) => {
    const { box } = P;
    P.fill(C.skin);
    P.draw((g) => {
      g.fillStyle = C.ink;
      g.beginPath();
      g.arc(box.x0 + box.w * 0.32, box.y0 + box.h * 0.52, box.w * 0.09, 0, 7);
      g.arc(box.x0 + box.w * 0.68, box.y0 + box.h * 0.52, box.w * 0.09, 0, 7);
      g.fill();
      g.strokeStyle = C.ink;
      g.lineWidth = box.w * 0.05;
      g.beginPath();
      g.arc(box.x0 + box.w * 0.5, box.y0 + box.h * 0.58, box.w * 0.2, 0.25, Math.PI - 0.25);
      g.stroke();
    });
  }, 65, { x: 0, y: 2.95, z: 0.05 });
  doll(rect(1.55, 0.28), paintFill(C.accent), 66, { x: 0, y: 3.85, z: 0.08 });
  doll(rect(0.95, 0.55), paintFill(C.hat), 67, { x: 0, y: 3.95, z: 0.1 });

  // satchel + REQUEST card on the BACK (facing outward)
  doll(rect(1.4, 1.65), paintFill(C.satchel, { stripe: true }), 71, {
    x: 0, y: 1.4, z: -0.14, ry: Math.PI,
  });
  {
    const slab = labelSlab(1.7, 1.3, drawLabelCanvas(1.7, 1.3, "#ffffff", ["REQUEST"], C.accent, 220), {
      depth: 0.08,
      foot: false,
    });
    // back of the courier: local −Z, print facing outward (rotate π)
    slab.position.set(0, 2.05, -0.3);
    slab.rotation.y = Math.PI;
    courier.add(slab);
  }

  courier.scale.setScalar((HERO_H * 1.08) / 3.8);
  courier.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
    }
  });
  world.add(courier);

  /* courier path = the printed road (entrance + route 1), arc-length parametrised */
  const walkPts = [];
  for (let i = 0; i <= 40; i++) walkPts.push(bez(CURVE_A, i / 40));
  for (let i = 1; i <= 60; i++) walkPts.push(bez(CURVE_B, i / 60));
  const cum = [0];
  for (let i = 1; i < walkPts.length; i++) {
    cum.push(cum[i - 1] + Math.hypot(walkPts[i][0] - walkPts[i - 1][0], walkPts[i][1] - walkPts[i - 1][1]));
  }
  const walkLen = cum[cum.length - 1];

  function posAtS(s) {
    s = Math.max(0, Math.min(walkLen, s));
    let lo = 0;
    let hi = cum.length - 1;
    while (hi - lo > 1) {
      const m = (lo + hi) >> 1;
      if (cum[m] <= s) lo = m;
      else hi = m;
    }
    const seg = cum[hi] - cum[lo] || 1;
    const t = (s - cum[lo]) / seg;
    return [lerp(walkPts[lo][0], walkPts[hi][0], t), lerp(walkPts[lo][1], walkPts[hi][1], t)];
  }
  function pathAt(u) {
    const s = clamp01(u) * walkLen;
    const [x, z] = posAtS(s);
    const a = posAtS(s - 0.6);
    const b = posAtS(s + 0.6);
    return { x, z, yaw: Math.atan2(b[0] - a[0], b[1] - a[1]) };
  }

  const camProgress = glideSchedule({
    duration: DURATION,
    holdStart: 0.9,
    easeIn: 2.0,
    easeOut: 1.8,
    holdEnd: 1.5,
    dips: [
      { at: 0.18, amount: 0.35, width: 0.07 },
      { at: 0.34, amount: 0.45, width: 0.1 },
      { at: 0.58, amount: 0.35, width: 0.09 },
      { at: 0.78, amount: 0.25, width: 0.07 },
    ],
  });

  // zoomed out: every stage frames its whole set of signs
  const camKeys = [
    { t: 0.0, target: [0, 1.5, 6], dist: 32, pitch: 46, azim: 0.06 },
    { t: 0.12, target: [0, 2.0, 9], dist: 22, pitch: 42, azim: 0.04 },
    { t: 0.26, target: [-0.5, 2.0, 6.0], dist: 23, pitch: 38, azim: -0.1 },
    { t: 0.36, target: [0, 2.0, 2.5], dist: 21, pitch: 37, azim: -0.25 },
    { t: 0.5, target: [-5.0, 1.8, -0.5], dist: 19, pitch: 37, azim: -0.32 },
    { t: 0.68, target: [-8.0, 1.8, -3.0], dist: 19, pitch: 37, azim: -0.25 },
    { t: 0.84, target: [-9.0, 1.8, -6.0], dist: 19.5, pitch: 36, azim: -0.12 },
    { t: 1.0, target: [0, 1.5, 6], dist: 32, pitch: 46, azim: 0.06 },
  ];

  function camAt(u) {
    let i = 0;
    while (i < camKeys.length - 2 && camKeys[i + 1].t < u) i++;
    const a = camKeys[i];
    const b = camKeys[i + 1];
    const t = smootherstep(a.t, b.t, u);
    return {
      target: lerp3(a.target, b.target, t),
      dist: lerp(a.dist, b.dist, t),
      pitch: lerp(a.pitch, b.pitch, t),
      azim: lerp(a.azim, b.azim, t),
    };
  }

  let flagsUp = false;
  let boardUp = false;
  let whyUp = false;
  let samplesUp = false;
  let scaleUp = false;
  let confOpen = false;
  let receiptUp = false;
  let doorOpen = false;

  function resetStory() {
    flagsUp = boardUp = whyUp = samplesUp = scaleUp = confOpen = receiptUp = doorOpen = false;
    flagDiffH.reset(0);
    flagRiskH.reset(0);
    boardH.reset(0);
    whyH.reset(0);
    samples.forEach((h) => h.reset(0));
    scaleH.reset(0);
    confGateH.reset(0.05);
    receiptH.reset(0);
    doorHinge.reset(0.12);
    gateHinge.reset(1);
    labHinge.reset(1);
  }
  resetStory();

  let elapsed = 0;
  let running = true;
  let raf = 0;
  let last = performance.now();

  function applyTimeline(t) {
    if (t >= 2.0 && !doorOpen) { doorOpen = true; doorHinge.set(1, 0); }
    if (t >= 3.4 && !flagsUp) {
      flagsUp = true;
      flagDiffH.set(1, 0);
      flagRiskH.set(1, 0.2);
    }
    if (t >= 4.6 && !boardUp) { boardUp = true; boardH.set(1, 0); }
    if (t >= 5.6 && !whyUp) { whyUp = true; whyH.set(1, 0.05); }
    if (t >= 8.2 && !samplesUp) {
      samplesUp = true;
      samples.forEach((h, i) => h.set(1, i * 0.18));
    }
    if (t >= 9.6 && !scaleUp) { scaleUp = true; scaleH.set(1, 0); }
    if (t >= 11.0 && !confOpen) { confOpen = true; confGateH.set(1, 0); }
    if (t >= 13.8 && !receiptUp) { receiptUp = true; receiptH.set(1, 0); }
  }

  /** continuous (no teleport) walk progress with a slow "linger" around the decision */
  const LINGER_A = 0.26;
  const LINGER_B = 0.4;
  const LINGER_RATE = 0.45;
  const LINGER_END = LINGER_A + (LINGER_B - LINGER_A) * LINGER_RATE;
  function courierU(t) {
    if (t < 0.7) return 0;
    if (t > 15.0) return 1;
    const raw = smootherstep(0.7, 15.0, t);
    if (raw <= LINGER_A) return raw;
    if (raw <= LINGER_B) return LINGER_A + (raw - LINGER_A) * LINGER_RATE;
    return LINGER_END + ((raw - LINGER_B) * (1 - LINGER_END)) / (1 - LINGER_B);
  }

  const clock = { fixed: 1 / 60, acc: 0 };

  function updateBillboards(camPos) {
    for (const b of billboards) {
      b.hinge.group.rotation.y = Math.atan2(camPos.x - b.x, camPos.z - b.z);
    }
  }

  function frame(now) {
    if (!running) return;
    raf = requestAnimationFrame(frame);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    clock.acc += dt;
    while (clock.acc >= clock.fixed) {
      clock.acc -= clock.fixed;
      elapsed += clock.fixed;
      if (elapsed >= DURATION) {
        elapsed = 0;
        resetStory();
      }
      applyTimeline(elapsed);
      hinges.forEach((h) => h.update(clock.fixed));
    }

    const uWalk = courierU(elapsed);
    const p = pathAt(uWalk);
    courier.position.set(p.x, 0, p.z);
    // mostly face the road so the REQUEST card on the back stays visible
    const faceCam = Math.atan2(camera.position.x - p.x, camera.position.z - p.z);
    courier.rotation.y = lerpAngle(p.yaw, faceCam, 0.12);
    courier.position.y =
      Math.sin(uWalk * Math.PI * 14) * 0.05 * (uWalk > 0.02 && uWalk < 0.98 ? 1 : 0);

    const uCam = camProgress(elapsed);
    const cam = camAt(uCam);
    const follow = uWalk > 0.04 && uWalk < 0.9 ? 0.35 : 0.12;
    const focus = [
      lerp(cam.target[0], p.x, follow),
      cam.target[1],
      lerp(cam.target[2], p.z, follow),
    ];
    // tall / narrow containers need more distance so the labels still fit the frame
    const aspectFit = Math.max(1, Math.min(2.0, 1.75 / camera.aspect));
    const pos = polarCameraPos({
      target: focus,
      azim: cam.azim,
      pitchDeg: cam.pitch,
      dist: cam.dist * aspectFit,
      time: elapsed,
      drift: 0.04,
    });
    camera.position.set(pos[0], pos[1], pos[2]);
    camera.lookAt(focus[0], focus[1], focus[2]);
    updateBillboards(camera.position);
    post.focus.set(focus[0], focus[1] + 0.7, focus[2]);
    fitShadow(lights, post.focus);
    post.render(elapsed);
  }

  function onResize() {
    const w = width();
    const h = height();
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, dprCap));
    renderer.setSize(w, h, false);
    post.setSize(w, h);
  }

  const ro = new ResizeObserver(onResize);
  ro.observe(container);
  onResize();

  last = performance.now();
  frame(last);
  running = false;
  if (raf) cancelAnimationFrame(raf);
  raf = 0;

  return {
    pause() {
      running = false;
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
    },
    resume() {
      if (running) return;
      running = true;
      last = performance.now();
      raf = requestAnimationFrame(frame);
    },
    dispose() {
      running = false;
      if (raf) cancelAnimationFrame(raf);
      ro.disconnect();
      post.dispose();
      renderer.dispose();
      groundTex.dispose();
      groundGeo.dispose();
      groundMat.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    },
  };
}

/**
 * Optional: wait for the webfont before painting the sign textures
 * (canvas textures are painted once, so a late-loading font stays a fallback).
 *   const loop = await mountRoutingLoopWhenReady(el);
 */
export async function mountRoutingLoopWhenReady(container, opts = {}) {
  try {
    if (document.fonts?.load) {
      await Promise.all([
        document.fonts.load('800 48px "Space Grotesk"'),
        document.fonts.load('700 48px "Space Grotesk"'),
      ]);
    }
  } catch (_) {
    /* fall back to the system font stack */
  }
  return mountRoutingLoop(container, opts);
}