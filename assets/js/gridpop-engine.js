(() => {
  "use strict";

  // ------------------------------------------------------------------ Design Tokens & Colorways
  const RED = "#E62E35";
  const RED_DARK = "#B5171F";
  const CYAN = "#00E0FF";
  const INK = "#14161D";
  const RULER = 20;

  // Signature Pop-Grid 3D Perspective Palettes for Digital Grid Lookbooks
  const GRID_THEMES = {
    lilac: {
      name: "CYBER LILAC",
      bgA: "#C5B0FF", bgB: "#A48BF5",
      gridLine: "rgba(255, 255, 255, 0.42)",
      accent: "#E62E35", accentAlt: "#14161D",
      textDark: true, rulerBg: "rgba(18, 17, 28, 0.90)"
    },
    lemon: {
      name: "LEMON YELLOW",
      bgA: "#FFF176", bgB: "#F5DC49",
      gridLine: "rgba(255, 255, 255, 0.50)",
      accent: "#E62E35", accentAlt: "#14161D",
      textDark: true, rulerBg: "rgba(20, 19, 16, 0.90)"
    },
    mint: {
      name: "MINT CYBER",
      bgA: "#3AE8B8", bgB: "#1AC499",
      gridLine: "rgba(255, 255, 255, 0.42)",
      accent: "#E62E35", accentAlt: "#10181C",
      textDark: true, rulerBg: "rgba(12, 24, 24, 0.90)"
    },
    noir: {
      name: "NOIR LAB",
      bgA: "#11131D", bgB: "#07080D",
      gridLine: "rgba(0, 224, 255, 0.16)",
      accent: "#FF2E63", accentAlt: "#00E0FF",
      textDark: false, rulerBg: "rgba(14, 16, 24, 0.95)"
    }
  };

  const AGENT_NAMES = [
    "Pixel", "Mesh", "Track", "Scan", "Zoom", "Node",
    "Optics", "Crop", "Chroma", "Focus", "Vector", "Grid",
    "Tone", "Spark", "Mask", "Detail", "Lumen", "Frame",
    "Lens", "Rim", "Sync", "Pulse", "Key", "Iris",
    "Edge", "Matte", "Flux", "Cut", "Lock", "Style", "Lab", "Snap"
  ];

  const AGENT_COLORS = [
    "#E62E35", "#00D4FF", "#7C3AED", "#10B981", "#FF6B00", "#EC4899",
    "#2563EB", "#F59E0B", "#14B8A6", "#F43F5E", "#8B5CF6", "#06B6D4"
  ];

  // Snappy ~19s Act Timeline synced to 128 BPM (zero idle air, tight kinetic flow!)
  const ACT_GATES = {
    boot:     0.0,   // 0.0 – 1.4s : 3D Grid + Stepped Cutout Frame + Focal Lock
    pixel:    1.4,   // 1.4 – 4.6s : Rapid Pixel Matrix + Eyedropper Swatches
    vector:   4.6,   // 4.6 – 8.0s : Clean Pen-Tool Vector Contours + Red Tracking Skeleton
    waveA:    8.0,   // 8.0 – 10.4s: Outer Ambient Quadtree Refinement
    waveB:    10.4,  // 10.4 – 13.0s: Beat Surge + Pop-Up Red Macro Zoom Callout Cards!
    waveC:    13.0,  // 13.0 – 15.2s: Portrait Face / Focal Finale
    grade:    15.2   // 15.2 – 17.2s: Clean Clarity Scan + Lookbook Tag -> ~1.8s Hold = ~19.5s MP4
  };

  // Deterministic seeded Park-Miller LCG PRNG so parallel frame seeks stay consistent
  let _rngState = 20260401;
  const resetRng = (seed) => {
    const s = Math.abs(Math.floor(Number(seed) || 20260401)) % 2147483646;
    _rngState = s > 0 ? s : 20260401;
  };
  const rng = () => {
    _rngState = (_rngState * 16807) % 2147483647;
    return (_rngState - 1) / 2147483646;
  };
  const rand = (a, b) => a + rng() * (b - a);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const easeOut = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
  const easeOutBack = (t) => {
    t = clamp(t, 0, 1);
    const c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
  };
  const easeInOut = (t) => {
    t = clamp(t, 0, 1);
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  };
  const rgbToHex = (r, g, b) =>
    "#" + [r, g, b].map((v) => clamp(Math.round(v), 0, 255).toString(16).padStart(2, "0")).join("").toUpperCase();

  const qs = new URLSearchParams(location.search);
  const userCfg = window.__GRIDPOP_CONFIG__ || window.__SWARM_PHOTO_CONFIG__ || {};

  // Map legacy mode "editorial" cleanly to "gridpop"
  const rawMode = qs.get("mode") || userCfg.mode || "gridpop";
  const normMode = rawMode === "editorial" ? "gridpop" : rawMode;
  const rawAudio = qs.get("audio") || userCfg.audio || (userCfg.sound === false ? "mute" : "electro");

  const isHyperframes = (qs.get("hf") === "1") || !!userCfg.hyperframes;
  const STATE = {
    mode: normMode,                                           // gridpop | polaroid | pure
    theme: qs.get("theme") || userCfg.theme || "auto",        // auto | lilac | lemon | mint | noir
    audio: rawAudio,                                          // electro | sfx | mute
    aspect: qs.get("aspect") || userCfg.aspect || "auto",     // auto | 9:16 | 1:1 | 16:9
    density: qs.get("density") || userCfg.density || "balanced",
    title: userCfg.title || "",
    subtitle: userCfg.subtitle || "",
    dateStr: userCfg.dateStr || "",
    seed: parseInt(qs.get("seed") || userCfg.seed || "20260401", 10) || 20260401,
    showNames: userCfg.showNames !== undefined ? !!userCfg.showNames : true,
    exitOnFinish: (qs.get("exit") === "1" || isHyperframes) ? true : (userCfg.exitOnFinish !== undefined ? !!userCfg.exitOnFinish : false),
    speed: Number(qs.get("speed") || userCfg.speed || 1),
    focalOverride: userCfg.focalPoint || null,
    hideHud: qs.get("hud") === "0" || !!userCfg.hideHud || isHyperframes,
    hyperframes: isHyperframes,
    duration: Number(qs.get("duration") || userCfg.duration || 19.5) || 19.5,
    exportW: parseInt(qs.get("exportW") || userCfg.exportW || "0", 10) || 0,
    exportH: parseInt(qs.get("exportH") || userCfg.exportH || "0", 10) || 0,
    exportDpr: parseFloat(qs.get("exportDpr") || userCfg.exportDpr || "0") || 0,
    holdSec: parseFloat(qs.get("hold") || userCfg.holdSec || "1.8") || 1.8,
    pickingFocal: false,
    recording: false
  };

  // Audio track is pre-synthesized offline as assets/audio.wav by scripts/render.py
  const NOOP_SFX = {
    init() {}, resetSeq() {}, updateBeat() {}, press() {}, snap() {},
    popBox() {}, key() {}, whoosh() {}, shutterResolve() {}
  };
  // Smart Auto Theme, 5-Color Palette, Pixel Matrix, Contours, Adaptive Quadtree
  function analyzePhoto(img, density, focalOverride) {
    const iw = img.naturalWidth || img.width;
    const ih = img.naturalHeight || img.height;
    const maxDim = 220;
    const scale = Math.min(1, maxDim / Math.max(iw, ih));
    const aw = Math.max(48, Math.round(iw * scale));
    const ah = Math.max(48, Math.round(ih * scale));

    const ac = document.createElement("canvas");
    ac.width = aw; ac.height = ah;
    const ag = ac.getContext("2d", { willReadFrequently: true });
    ag.drawImage(img, 0, 0, aw, ah);
    const data = ag.getImageData(0, 0, aw, ah).data;

    const N = aw * ah;
    const lum = new Float32Array(N);
    const grad = new Float32Array(N);
    const sal = new Float32Array(N);

    let br = 0, bg = 0, bb = 0, bc = 0;
    for (let x = 0; x < aw; x++) {
      for (const y of [0, ah - 1]) {
        const idx = (y * aw + x) * 4;
        br += data[idx]; bg += data[idx + 1]; bb += data[idx + 2]; bc++;
      }
    }
    for (let y = 1; y < ah - 1; y++) {
      for (const x of [0, aw - 1]) {
        const idx = (y * aw + x) * 4;
        br += data[idx]; bg += data[idx + 1]; bb += data[idx + 2]; bc++;
      }
    }
    br /= bc; bg /= bc; bb /= bc;

    let avgR = 0, avgG = 0, avgB = 0;
    for (let i = 0; i < N; i++) {
      const k = i * 4;
      avgR += data[k]; avgG += data[k + 1]; avgB += data[k + 2];
      lum[i] = 0.2126 * data[k] + 0.7152 * data[k + 1] + 0.0722 * data[k + 2];
    }
    avgR /= N; avgG /= N; avgB /= N;

    // Smart Complementary Pop-Grid Theme Picker (warm cafe/portrait -> Cyber Lilac; cool/blue -> Lemon Yellow; dark/neutral -> Mint Cyber!)
    const autoTheme = (avgR > avgB + 14) ? "lilac" : (avgB > avgR + 8) ? "lemon" : "mint";

    const gradSamples = [];
    for (let y = 1; y < ah - 1; y++) {
      for (let x = 1; x < aw - 1; x++) {
        const i = y * aw + x;
        const gx = -lum[i - aw - 1] + lum[i - aw + 1] - 2 * lum[i - 1] + 2 * lum[i + 1] - lum[i + aw - 1] + lum[i + aw + 1];
        const gy = -lum[i - aw - 1] - 2 * lum[i - aw] - lum[i - aw + 1] + lum[i + aw - 1] + 2 * lum[i + aw] + lum[i + aw + 1];
        const m = Math.hypot(gx, gy);
        grad[i] = m;
        if ((i & 3) === 0) gradSamples.push(m);
      }
    }
    gradSamples.sort((a, b) => a - b);
    const normGrad = Math.max(1, gradSamples[Math.floor(gradSamples.length * 0.98)] || 1);
    for (let i = 0; i < N; i++) grad[i] = Math.min(1, grad[i] / normGrad);

    for (let y = 0; y < ah; y++) {
      const ny = y / ah;
      for (let x = 0; x < aw; x++) {
        const nx = x / aw;
        const i = y * aw + x, k = i * 4;
        const r = data[k], g = data[k + 1], b = data[k + 2];
        const cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b;
        const cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b;
        const dcb = (cb - 102) / 24, dcr = (cr - 152) / 20;
        const warmWeight = Math.exp(-0.5 * (dcb * dcb + dcr * dcr)) * (r > 55 && r > g * 0.9 ? 1 : 0.25);
        const fg = Math.hypot(r - br, g - bg, b - bb) / 442;
        const px = (nx - 0.5) / 0.34, py = (ny - 0.40) / 0.34;
        const prior = Math.exp(-0.5 * (px * px + py * py));
        sal[i] = (grad[i] * 0.52 + warmWeight * 0.42 + fg * 0.36) * (0.45 + 0.75 * prior);
      }
    }

    const tmp = new Float32Array(N);
    const R = 5;
    for (let y = 0; y < ah; y++) {
      for (let x = 0; x < aw; x++) {
        let s = 0, c = 0;
        for (let dx = -R; dx <= R; dx++) { const xx = x + dx; if (xx >= 0 && xx < aw) { s += sal[y * aw + xx]; c++; } }
        tmp[y * aw + x] = s / c;
      }
    }
    let maxSal = 0.001, peakX = aw * 0.5, peakY = ah * 0.38;
    for (let y = 0; y < ah; y++) {
      for (let x = 0; x < aw; x++) {
        let s = 0, c = 0;
        for (let dy = -R; dy <= R; dy++) { const yy = y + dy; if (yy >= 0 && yy < ah) { s += tmp[yy * aw + x]; c++; } }
        const v = s / c;
        sal[y * aw + x] = v;
        if (v > maxSal && x > aw * 0.16 && x < aw * 0.84 && y > ah * 0.14 && y < ah * 0.82) {
          maxSal = v; peakX = x; peakY = y;
        }
      }
    }
    for (let i = 0; i < N; i++) sal[i] = clamp(sal[i] / maxSal, 0, 1);

    const focal = focalOverride
      ? { nx: clamp(focalOverride.nx, 0.12, 0.88), ny: clamp(focalOverride.ny, 0.12, 0.88) }
      : { nx: peakX / aw, ny: peakY / ah };

    if (focalOverride) {
      for (let y = 0; y < ah; y++) {
        for (let x = 0; x < aw; x++) {
          const d = Math.hypot(x / aw - focal.nx, y / ah - focal.ny);
          sal[y * aw + x] = clamp(sal[y * aw + x] * 0.65 + Math.exp(-d * d / 0.05) * 0.75, 0, 1);
        }
      }
    }

    // Find 6 distinct high-saliency Tracking Constellation Nodes (for red motion-capture lines + pills!)
    const trackNodes = [{ nx: focal.nx, ny: focal.ny, label: "FOCUS · 01" }];
    const nodeLabels = ["DETAIL · 02", "LIGHT · +0.4", "TONE · SYNC", "EDGE · LOCK", "HIGHLIGHT"];
    const stepG = 8;
    const pool = [];
    for (let y = Math.round(ah * 0.14); y < ah * 0.86; y += stepG) {
      for (let x = Math.round(aw * 0.14); x < aw * 0.86; x += stepG) {
        const i = y * aw + x;
        pool.push({ nx: x / aw, ny: y / ah, sc: sal[i] * 0.65 + grad[i] * 0.55 });
      }
    }
    pool.sort((a, b) => b.sc - a.sc);
    for (const cand of pool) {
      if (trackNodes.length >= 6) break;
      if (trackNodes.every((n) => Math.hypot(n.nx - cand.nx, n.ny - cand.ny) > 0.17)) {
        trackNodes.push({ nx: cand.nx, ny: cand.ny, label: nodeLabels[trackNodes.length - 1] || `NODE · 0${trackNodes.length + 1}` });
      }
    }

    // Pick 2 distinct Macro Zoom Callout targets:
    // 1 = Primary Focal Eyes/Subject (top-left loupe)
    // 2 = Secondary Lifestyle Detail (hands/prop/outfit in lower half, bottom-right loupe)
    const lowerNode = trackNodes.slice(1).find((n) => n.ny > focal.ny + 0.14) || trackNodes[1];
    const zoomTargets = [
      { nx: focal.nx, ny: focal.ny, tag: "ZOOM · 2.4× · CORE", corner: "tl" },
      {
        nx: lowerNode ? lowerNode.nx : clamp(focal.nx + 0.08, 0.22, 0.78),
        ny: lowerNode ? lowerNode.ny : clamp(focal.ny + 0.26, 0.45, 0.80),
        tag: "DETAIL · 2.2× · SPEC",
        corner: "br"
      }
    ];

    // Dominant 5-Color Palette via K-Means++
    const samples = [];
    const stride = Math.max(1, Math.floor(N / 900));
    for (let i = 0; i < N; i += stride) {
      const k = i * 4;
      samples.push([data[k], data[k + 1], data[k + 2], (i % aw) / aw, Math.floor(i / aw) / ah]);
    }
    const K = 5;
    const centers = [];
    if (samples.length) {
      let best = samples[0], bestC = -1;
      for (const s of samples) {
        const ch = Math.max(s[0], s[1], s[2]) - Math.min(s[0], s[1], s[2]);
        if (ch > bestC) { bestC = ch; best = s; }
      }
      centers.push([best[0], best[1], best[2]]);
      while (centers.length < K) {
        let far = samples[0], farD = -1;
        for (const s of samples) {
          let md = Infinity;
          for (const c of centers) {
            const d = (s[0] - c[0]) ** 2 + (s[1] - c[1]) ** 2 + (s[2] - c[2]) ** 2;
            if (d < md) md = d;
          }
          if (md > farD) { farD = md; far = s; }
        }
        centers.push([far[0], far[1], far[2]]);
      }
      for (let it = 0; it < 6; it++) {
        const sum = Array.from({ length: K }, () => [0, 0, 0, 0]);
        for (const s of samples) {
          let bi = 0, bd = Infinity;
          for (let j = 0; j < K; j++) {
            const c = centers[j];
            const d = (s[0] - c[0]) ** 2 + (s[1] - c[1]) ** 2 + (s[2] - c[2]) ** 2;
            if (d < bd) { bd = d; bi = j; }
          }
          sum[bi][0] += s[0]; sum[bi][1] += s[1]; sum[bi][2] += s[2]; sum[bi][3]++;
        }
        for (let j = 0; j < K; j++) {
          if (sum[j][3] > 0) centers[j] = [sum[j][0] / sum[j][3], sum[j][1] / sum[j][3], sum[j][2] / sum[j][3]];
        }
      }
    }
    const palette = centers
      .map((c) => {
        let bx = 0.5, by = 0.5, bd = Infinity;
        for (const s of samples) {
          const d = (s[0] - c[0]) ** 2 + (s[1] - c[1]) ** 2 + (s[2] - c[2]) ** 2;
          if (d < bd) { bd = d; bx = s[3]; by = s[4]; }
        }
        const l = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
        return { r: Math.round(c[0]), g: Math.round(c[1]), b: Math.round(c[2]), hex: rgbToHex(c[0], c[1], c[2]), lum: l, nx: bx, ny: by };
      })
      .sort((a, b) => a.lum - b.lum);

    const cellStats = (x0, y0, w, h) => {
      const ix0 = clamp(Math.floor(x0 * aw), 0, aw - 1);
      const iy0 = clamp(Math.floor(y0 * ah), 0, ah - 1);
      const ix1 = clamp(Math.ceil((x0 + w) * aw), ix0 + 1, aw);
      const iy1 = clamp(Math.ceil((y0 + h) * ah), iy0 + 1, ah);
      let sr = 0, sg = 0, sb = 0, sr2 = 0, sg2 = 0, sb2 = 0, se = 0, ss = 0, cnt = 0;
      const step = (ix1 - ix0) * (iy1 - iy0) > 400 ? 2 : 1;
      for (let y = iy0; y < iy1; y += step) {
        for (let x = ix0; x < ix1; x += step) {
          const i = y * aw + x, k = i * 4;
          const r = data[k], g = data[k + 1], b = data[k + 2];
          sr += r; sg += g; sb += b;
          sr2 += r * r; sg2 += g * g; sb2 += b * b;
          se += grad[i]; ss += sal[i]; cnt++;
        }
      }
      cnt = Math.max(1, cnt);
      const mr = sr / cnt, mg = sg / cnt, mb = sb / cnt;
      const vr = Math.max(0, sr2 / cnt - mr * mr);
      const vg = Math.max(0, sg2 / cnt - mg * mg);
      const vb = Math.max(0, sb2 / cnt - mb * mb);
      const std = Math.sqrt((vr + vg + vb) / 3);
      return { color: `rgb(${Math.round(mr)},${Math.round(mg)},${Math.round(mb)})`, hex: rgbToHex(mr, mg, mb), std, edge: se / cnt, saliency: ss / cnt };
    };

    // Pixel Matrix (Act 2)
    const imgAspect = iw / ih;
    const cols = imgAspect < 0.88 ? 6 : imgAspect > 1.15 ? 8 : 7;
    const rows = imgAspect < 0.88 ? 8 : imgAspect > 1.15 ? 6 : 7;
    const pixelGrid = [];
    for (let gy = 0; gy < rows; gy++) {
      for (let gx = 0; gx < cols; gx++) {
        const nx = gx / cols, ny = gy / rows, nw = 1 / cols, nh = 1 / rows;
        const st = cellStats(nx, ny, nw, nh);
        const wave = (gx / cols) * 0.45 + (gy / rows) * 0.55 + rand(-0.04, 0.04);
        pixelGrid.push({ nx, ny, nw, nh, gx, gy, wave, ...st });
      }
    }
    pixelGrid.sort((a, b) => a.wave - b.wave);

    // Vector Contours (Act 3)
    const contourCount = density === "fast" ? 16 : density === "cinema" ? 28 : 22;
    const contours = extractContours(grad, sal, aw, ah, contourCount);

    // Adaptive Quadtree (Act 4)
    const cfg = {
      fast:     { maxDepth: 5, minFrac: 0.052, varThresh: 24, maxLeaves: 185 },
      balanced: { maxDepth: 6, minFrac: 0.036, varThresh: 19, maxLeaves: 265 },
      cinema:   { maxDepth: 6, minFrac: 0.028, varThresh: 15, maxLeaves: 345 }
    }[density] || { maxDepth: 6, minFrac: 0.036, varThresh: 19, maxLeaves: 265 };

    const rootSt = cellStats(0, 0, 1, 1);
    const leaves = [{ nx: 0, ny: 0, nw: 1, nh: 1, depth: 0, ...rootSt }];
    const splitScore = (n) => {
      if (n.depth >= cfg.maxDepth || Math.min(n.nw, n.nh) < cfg.minFrac) return -1;
      if (n.depth < 2) return 10000 - n.depth * 100;
      const distFocal = Math.hypot(n.nx + n.nw * 0.5 - focal.nx, n.ny + n.nh * 0.5 - focal.ny);
      const focalBoost = 1 + Math.exp(-distFocal * distFocal / 0.085) * 1.5;
      const sc = (n.std * 1.0 + n.edge * 95) * (0.7 + n.saliency * 1.1) * focalBoost * Math.pow(n.nw * n.nh, 0.22);
      return sc > cfg.varThresh * 0.35 ? sc : -1;
    };
    while (leaves.length < cfg.maxLeaves) {
      let bestIdx = -1, bestSc = -1;
      for (let i = 0; i < leaves.length; i++) { const sc = splitScore(leaves[i]); if (sc > bestSc) { bestSc = sc; bestIdx = i; } }
      if (bestIdx < 0) break;
      const n = leaves.splice(bestIdx, 1)[0];
      const hw = n.nw / 2, hh = n.nh / 2, d = n.depth + 1;
      for (const [ox, oy] of [[0, 0], [hw, 0], [0, hh], [hw, hh]]) {
        const st = cellStats(n.nx + ox, n.ny + oy, hw, hh);
        leaves.push({ nx: n.nx + ox, ny: n.ny + oy, nw: hw, nh: hh, depth: d, ...st });
      }
    }

    const detailCells = [];
    for (const leaf of leaves) {
      const dist = Math.hypot(leaf.nx + leaf.nw * 0.5 - focal.nx, leaf.ny + leaf.nh * 0.5 - focal.ny);
      leaf.dist = dist;
      leaf.isFocus = dist < 0.23 || leaf.saliency > 0.6;
      leaf.order = (1 - dist) * 1.2 + leaf.depth * 0.26 + leaf.saliency * 0.55 + rand(-0.07, 0.07);
      detailCells.push(leaf);
    }
    detailCells.sort((a, b) => a.order - b.order);

    // Build Deterministic Torn/Jagged Pixel Cutout Border Points (normalized 0..1 around perimeter!)
    const jagged = buildJaggedBorderPoints(42);

    return { iw, ih, aspect: imgAspect, autoTheme, focal, trackNodes, zoomTargets, palette, pixelGrid, contours, detailCells, jagged };
  }

  // Signature stepped pixelated cutout border for Digital Grid Lookbook aesthetic
  function buildJaggedBorderPoints(segsPerSide) {
    const pts = [];
    let seed = 1337;
    const rng = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
    const jitter = () => (rng() - 0.5) * 0.017;
    // Top edge
    for (let i = 0; i < segsPerSide; i++) {
      const t = i / segsPerSide;
      const j = (i === 0 || i === segsPerSide - 1) ? 0 : jitter();
      pts.push({ nx: t, ny: j });
      pts.push({ nx: t + 0.5 / segsPerSide, ny: j });
    }
    // Right edge
    for (let i = 0; i < segsPerSide; i++) {
      const t = i / segsPerSide;
      const j = (i === 0 || i === segsPerSide - 1) ? 0 : jitter();
      pts.push({ nx: 1 + j, ny: t });
      pts.push({ nx: 1 + j, ny: t + 0.5 / segsPerSide });
    }
    // Bottom edge
    for (let i = 0; i < segsPerSide; i++) {
      const t = 1 - i / segsPerSide;
      const j = (i === 0 || i === segsPerSide - 1) ? 0 : jitter();
      pts.push({ nx: t, ny: 1 + j });
      pts.push({ nx: t - 0.5 / segsPerSide, ny: 1 + j });
    }
    // Left edge
    for (let i = 0; i < segsPerSide; i++) {
      const t = 1 - i / segsPerSide;
      const j = (i === 0 || i === segsPerSide - 1) ? 0 : jitter();
      pts.push({ nx: j, ny: t });
      pts.push({ nx: j, ny: t - 0.5 / segsPerSide });
    }
    return pts;
  }

  function extractContours(grad, sal, aw, ah, maxPaths) {
    const visited = new Uint8Array(aw * ah);
    const candidates = [];
    for (let y = 2; y < ah - 2; y++) {
      for (let x = 2; x < aw - 2; x++) {
        const i = y * aw + x;
        const score = grad[i] * (0.62 + sal[i] * 0.98);
        if (score > 0.15) candidates.push({ x, y, i, score });
      }
    }
    candidates.sort((a, b) => b.score - a.score);
    const dirs = [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]];
    const rawPaths = [];

    for (const start of candidates) {
      if (rawPaths.length >= maxPaths * 2.5) break;
      if (visited[start.i]) continue;
      const traceDir = (sx, sy, initDx, initDy) => {
        const pts = [];
        let cx = sx, cy = sy, ldx = initDx, ldy = initDy;
        for (let step = 0; step < 56; step++) {
          let bestX = -1, bestY = -1, bestScore = 0.085;
          for (const [dx, dy] of dirs) {
            const nx = cx + dx, ny = cy + dy;
            if (nx < 2 || nx >= aw - 2 || ny < 2 || ny >= ah - 2) continue;
            const ni = ny * aw + nx;
            if (visited[ni]) continue;
            const dot = (ldx === 0 && ldy === 0) ? 1 : (dx * ldx + dy * ldy) / (Math.hypot(dx, dy) * Math.hypot(ldx, ldy));
            if (dot < -0.1) continue;
            const sc = grad[ni] * (0.65 + sal[ni] * 0.65) * (0.7 + 0.3 * dot);
            if (sc > bestScore) { bestScore = sc; bestX = nx; bestY = ny; }
          }
          if (bestX < 0) break;
          visited[bestY * aw + bestX] = 1;
          ldx = bestX - cx; ldy = bestY - cy;
          cx = bestX; cy = bestY;
          pts.push({ x: cx, y: cy });
        }
        return pts;
      };
      visited[start.i] = 1;
      const forward = traceDir(start.x, start.y, 0, 0);
      const backward = traceDir(start.x, start.y, forward.length ? -(forward[0].x - start.x) : 0, forward.length ? -(forward[0].y - start.y) : 0);
      const full = [...backward.reverse(), { x: start.x, y: start.y }, ...forward];
      for (const p of full) {
        for (let oy = -2; oy <= 2; oy++) {
          const yy = p.y + oy; if (yy < 0 || yy >= ah) continue;
          for (let ox = -2; ox <= 2; ox++) { const xx = p.x + ox; if (xx >= 0 && xx < aw) visited[yy * aw + xx] = 1; }
        }
      }
      if (full.length >= 9) {
        const simp = simplifyPolyline(full, 2.0);
        if (simp.length >= 3) {
          const step = Math.max(1, Math.ceil(simp.length / 9));
          const trimmed = simp.filter((_, idx) => idx % step === 0 || idx === simp.length - 1);
          const avgSal = trimmed.reduce((acc, p) => acc + sal[p.y * aw + p.x], 0) / trimmed.length;
          rawPaths.push({ pts: trimmed.map((p) => ({ nx: p.x / aw, ny: p.y / ah })), priority: avgSal * trimmed.length });
        }
      }
    }
    rawPaths.sort((a, b) => b.priority - a.priority);
    return rawPaths.slice(0, maxPaths);
  }

  function simplifyPolyline(pts, eps) {
    if (pts.length <= 2) return pts;
    const first = pts[0], last = pts[pts.length - 1];
    let maxD = 0, idx = 0;
    const dx = last.x - first.x, dy = last.y - first.y;
    const L = Math.hypot(dx, dy) || 1;
    for (let i = 1; i < pts.length - 1; i++) {
      const d = Math.abs(dy * pts[i].x - dx * pts[i].y + last.x * first.y - last.y * first.x) / L;
      if (d > maxD) { maxD = d; idx = i; }
    }
    if (maxD > eps) {
      const l = simplifyPolyline(pts.slice(0, idx + 1), eps);
      const r = simplifyPolyline(pts.slice(idx), eps);
      return [...l.slice(0, -1), ...r];
    }
    return [first, last];
  }

  // ------------------------------------------------------------------ Vector Cursors + Trails
  const ARROW_PATH = new Path2D("M4.6 3.9 C4.2 3.1 4.9 2.4 5.7 2.8 L20.6 9.4 C21.5 9.8 21.4 11.1 20.4 11.3 L13.9 12.9 C13.4 13 13 13.4 12.9 13.9 L11.3 20.4 C11.1 21.4 9.8 21.5 9.4 20.6 Z");
  const PEN_BODY_A = new Path2D("M17.4 10.6 L20.6 13.8 L13.8 20.6 L10.6 17.4 Z");
  const PEN_BODY_B = new Path2D("M3 3 L13.1 6.3 L17.4 10.6 L10.6 17.4 L6.3 13.1 Z");
  const EW_PATH = new Path2D("M2.5 12 L7 7.5 V10.4 H17 V7.5 L21.5 12 L17 16.5 V13.6 H7 V16.5 Z");
  const HOTSPOTS = { arrow: [5, 3.5], pen: [3, 3], "pen-add": [3, 3], cross: [12, 12], ibeam: [12, 12], ew: [12, 12], ns: [12, 12], eyedropper: [4, 21] };

  function drawCursorCanvas(ctx, c, showNames) {
    const [hx, hy] = HOTSPOTS[c.shape] || [5, 3.5];
    const scale = 1 - c.press * 0.13;

    if (showNames && c.trail && c.trail.length >= 2) {
      ctx.save();
      ctx.lineCap = "round";
      for (let i = 1; i < c.trail.length; i++) {
        const p0 = c.trail[i - 1], p1 = c.trail[i];
        const d = Math.hypot(p1.x - p0.x, p1.y - p0.y);
        if (d < 0.8 || d > 170) continue;
        const f = i / c.trail.length;
        ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.lineTo(p1.x, p1.y);
        ctx.strokeStyle = c.color; ctx.globalAlpha = f * f * 0.44; ctx.lineWidth = 1.1 + f * 2.5;
        ctx.stroke();
      }
      ctx.restore();
    }

    ctx.save();
    ctx.translate(c.x, c.y);
    ctx.save();
    ctx.rotate((c.angle * Math.PI) / 180);
    ctx.scale(scale, scale);
    ctx.translate(-hx, -hy);
    ctx.shadowColor = "rgba(0,0,0,0.32)";
    ctx.shadowBlur = 4; ctx.shadowOffsetY = 1.5;
    ctx.lineJoin = "round"; ctx.lineCap = "round";

    if (c.shape === "arrow") {
      ctx.fillStyle = c.color; ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.6;
      ctx.fill(ARROW_PATH); ctx.stroke(ARROW_PATH);
    } else if (c.shape === "cross") {
      ctx.beginPath(); ctx.moveTo(12, 3.5); ctx.lineTo(12, 20.5); ctx.moveTo(3.5, 12); ctx.lineTo(20.5, 12);
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 3.8; ctx.stroke();
      ctx.strokeStyle = c.color; ctx.lineWidth = 1.65; ctx.stroke();
    } else if (c.shape === "pen" || c.shape === "pen-add") {
      ctx.fillStyle = c.color; ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5;
      ctx.fill(PEN_BODY_A); ctx.stroke(PEN_BODY_A);
      ctx.fill(PEN_BODY_B); ctx.stroke(PEN_BODY_B);
      ctx.beginPath(); ctx.moveTo(3.6, 3.6); ctx.lineTo(8.9, 8.9); ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.25; ctx.stroke();
      ctx.beginPath(); ctx.arc(10.2, 10.2, 1.75, 0, Math.PI * 2); ctx.stroke();
      if (c.shape === "pen-add") {
        ctx.beginPath(); ctx.moveTo(22.5, 19); ctx.lineTo(22.5, 26); ctx.moveTo(19, 22.5); ctx.lineTo(26, 22.5);
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 3.2; ctx.stroke();
        ctx.strokeStyle = "#111"; ctx.lineWidth = 1.3; ctx.stroke();
      }
    } else if (c.shape === "ibeam") {
      ctx.beginPath(); ctx.moveTo(8.5, 4.5); ctx.lineTo(15.5, 4.5); ctx.moveTo(12, 4.5); ctx.lineTo(12, 19.5); ctx.moveTo(8.5, 19.5); ctx.lineTo(15.5, 19.5);
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 3.6; ctx.stroke();
      ctx.strokeStyle = c.color; ctx.lineWidth = 1.5; ctx.stroke();
    } else if (c.shape === "ew" || c.shape === "ns") {
      if (c.shape === "ns") { ctx.translate(12, 12); ctx.rotate(Math.PI / 2); ctx.translate(-12, -12); }
      ctx.fillStyle = c.color; ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5;
      ctx.fill(EW_PATH); ctx.stroke(EW_PATH);
    } else if (c.shape === "eyedropper") {
      ctx.beginPath(); ctx.moveTo(4, 21); ctx.lineTo(9, 12); ctx.lineTo(13, 16); ctx.closePath();
      ctx.fillStyle = c.sampleColor || "#fff"; ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5;
      ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(11, 14); ctx.lineTo(18.5, 6.5);
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 5; ctx.stroke();
      ctx.strokeStyle = c.color; ctx.lineWidth = 2.6; ctx.stroke();
      if (c.sampleColor) {
        ctx.beginPath(); ctx.arc(4, 21, 14, 0, Math.PI * 2); ctx.strokeStyle = c.sampleColor; ctx.lineWidth = 4.5; ctx.stroke();
        ctx.beginPath(); ctx.arc(4, 21, 16.5, 0, Math.PI * 2); ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.3; ctx.stroke();
      }
    }
    ctx.restore();

    if (showNames && c.showTag && !c.leaving) {
      ctx.font = '700 9.5px "SF Mono", Inter, sans-serif';
      const tw = ctx.measureText(c.name).width;
      const pw = tw + 10, ph = 15, px = 13, py = 14;
      ctx.fillStyle = c.color;
      ctx.shadowColor = "rgba(0,0,0,0.3)"; ctx.shadowBlur = 4;
      ctx.beginPath(); ctx.roundRect(px, py, pw, ph, 4); ctx.fill();
      ctx.shadowBlur = 0;
      ctx.fillStyle = "#ffffff";
      ctx.textBaseline = "middle";
      ctx.fillText(c.name, px + 5, py + ph / 2 + 0.5);
    }
    ctx.restore();
  }

  // ------------------------------------------------------------------ Main Studio Engine
  class GridPopStudio {
    constructor(canvas) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d", { alpha: false });
      this.sfx = NOOP_SFX;
      this.sourceImg = null;
      this.analysis = null;

      this.revealCanvas = document.createElement("canvas");
      this.revealCtx = this.revealCanvas.getContext("2d");

      this.W = 1280; this.H = 720; this.dpr = 1;
      this.layout = null; this.mouse = null;
      this.resetSimState();
    }

    get activeTheme() {
      if (STATE.mode === "pure") return GRID_THEMES.noir;
      const k = STATE.theme === "auto" ? (this.analysis ? this.analysis.autoTheme : "lilac") : STATE.theme;
      return GRID_THEMES[k] || GRID_THEMES.lilac;
    }

    resetSimState() {
      this.time = 0;
      this.started = false;
      this.complete = false;
      this.flocking = false;
      this.startTime = 0;
      this.endTime = 0;
      this.nextId = 0;
      this.cursors = [];
      this.tasks = [];
      this.doneCount = 0;
      this.waitCount = 0;
      this.retired = 0;
      this.spawnCooldown = 0;
      this.sfxFlags = { vector: false, peak: false };

      this.rulers = { want: 0, t: 0, lastNeed: -10 };
      this.guides = [];
      this.artboard = { vis: false, draw: null, styled: false };
      this.pixelBlocks = [];
      this.contours = [];
      this.tiles = [];
      this.swatches = [];
      this.texts = [];
      this.zoomCards = []; // Pop-up red-bordered macro detail zoom cards!
      this.outerNodes = []; // Numbered circular perimeter callout markers (① ② ③...)
      this.vectorScan = { active: false, y: 0, alpha: 0 };
      this.trackAlpha = 0;  // Red tracking constellation skeleton visibility
      this.gradeSweep = { active: false, progress: 0, done: false };
      this.finalBlend = 0;
      this.phaseCode = "01 // GRID LOCK";
      this.phaseLabel = "构建 3D 数字网格与画面边界";
      this.lastT = null;
      this.tv = { x: 0, y: 0 };
    }

    resize() {
      const vw = window.innerWidth, vh = window.innerHeight;
      if (STATE.exportW > 0 && STATE.exportH > 0) {
        const dpr = STATE.exportDpr > 0 ? STATE.exportDpr : 2;
        this.dpr = dpr;
        this.W = Math.round(STATE.exportW / dpr);
        this.H = Math.round(STATE.exportH / dpr);
        this.canvas.width = (Math.round(STATE.exportW) & ~1) || 2;
        this.canvas.height = (Math.round(STATE.exportH) & ~1) || 2;
        if (STATE.hyperframes) {
          this.canvas.style.width = "100%";
          this.canvas.style.height = "100%";
        } else {
          const fitScale = Math.min(vw / this.W, vh / this.H);
          this.canvas.style.width = Math.round(this.W * fitScale) + "px";
          this.canvas.style.height = Math.round(this.H * fitScale) + "px";
        }
      } else {
        this.dpr = Math.min(window.devicePixelRatio || 1, 2);
        let targetW = vw, targetH = vh;
        if (STATE.aspect !== "auto") {
          const [aw, ah] = STATE.aspect.split(":").map(Number);
          const ratio = aw / ah;
          if (vw / vh > ratio) { targetH = vh; targetW = Math.round(vh * ratio); }
          else { targetW = vw; targetH = Math.round(vw / ratio); }
        }
        this.W = targetW; this.H = targetH;
        this.canvas.style.width = targetW + "px";
        this.canvas.style.height = targetH + "px";
        this.canvas.width = (Math.round(targetW * this.dpr) & ~1) || 2;
        this.canvas.height = (Math.round(targetH * this.dpr) & ~1) || 2;
      }
      if (this.sourceImg && this.analysis) {
        this.computeLayout();
        this.syncGeometryToLayout();
      }
    }

    computeLayout() {
      const W = this.W, H = this.H;
      const imgAspect = this.analysis.aspect;
      const isGridPop = STATE.mode === "gridpop";
      const isPolaroid = STATE.mode === "polaroid";

      const padTop = RULER + (isGridPop ? 82 : isPolaroid ? 40 : 28);
      const padBottom = (STATE.hideHud ? 76 : 106) + (isPolaroid ? 78 : 16);
      const padSide = RULER + Math.max(36, Math.min(82, W * 0.085));

      const availW = Math.max(160, W - padSide * 2);
      const availH = Math.max(160, H - padTop - padBottom);

      let pw, ph;
      if (availW / availH > imgAspect) { ph = availH; pw = ph * imgAspect; }
      else { pw = availW; ph = pw / imgAspect; }

      const px = Math.round((W - pw) / 2);
      const py = Math.round(padTop + (availH - ph) / 2);
      pw = Math.round(pw); ph = Math.round(ph);

      const cardPadX = isPolaroid ? Math.round(Math.max(15, pw * 0.044)) : 0;
      const cardPadTop = isPolaroid ? Math.round(Math.max(15, pw * 0.044)) : 0;
      const cardPadBot = isPolaroid ? Math.round(Math.max(66, ph * 0.145)) : 0;

      const card = { x: px - cardPadX, y: py - cardPadTop, w: pw + cardPadX * 2, h: ph + cardPadTop + cardPadBot };

      this.layout = {
        photo: { x: px, y: py, w: pw, h: ph },
        card,
        focalX: px + this.analysis.focal.nx * pw,
        focalY: py + this.analysis.focal.ny * ph
      };

      const rw = Math.max(1, Math.round(pw * this.dpr));
      const rh = Math.max(1, Math.round(ph * this.dpr));
      this.revealCanvas.width = rw;
      this.revealCanvas.height = rh;
      this.revealCtx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
      this.revealCtx.clearRect(0, 0, pw, ph);
    }

    syncGeometryToLayout() {
      const L = this.layout;
      if (!L) return;
      const P = L.photo, C = L.card;

      for (const g of this.guides) {
        g.pos = g.axis === "x" ? L.focalX : L.focalY;
        if (!g.dragging) g.cur = g.pos;
      }
      for (const pb of this.pixelBlocks) {
        pb.x = P.x + pb.nx * P.w; pb.y = P.y + pb.ny * P.h; pb.w = pb.nw * P.w; pb.h = pb.nh * P.h;
      }
      for (const ct of this.contours) {
        if (ct.normPts) ct.pts = ct.normPts.map((p) => ({ x: P.x + p.nx * P.w, y: P.y + p.ny * P.h }));
      }
      for (const tile of this.tiles) {
        tile.x = P.x + tile.nx * P.w; tile.y = P.y + tile.ny * P.h;
        tile.w = tile.nw * P.w; tile.h = tile.nh * P.h;
        tile.lx = tile.nx * P.w; tile.ly = tile.ny * P.h;
        if (tile.committed) {
          const pad = 0.85;
          this.revealCtx.drawImage(
            this.sourceImg, tile.sx, tile.sy, tile.sw, tile.sh,
            tile.lx - pad * 0.5, tile.ly - pad * 0.5, tile.w + pad, tile.h + pad
          );
        }
      }
      this.positionSwatchesAndCards();
      if (this.sourceImg) this.render();
    }

    positionSwatchesAndCards() {
      const L = this.layout; if (!L) return;
      const P = L.photo, C = L.card;
      if (this.swatches.length) {
        const swSize = 15, swGap = 7;
        const totalW = this.swatches.length * swSize + (this.swatches.length - 1) * swGap;
        const startX = STATE.mode === "polaroid" ? C.x + C.w - (C.w - P.w) / 2 - totalW : P.x + P.w - totalW;
        const startY = STATE.mode === "polaroid" ? P.y + P.h + 26 : P.y + P.h + 30;
        this.swatches.forEach((sw, idx) => {
          sw.x = startX + idx * (swSize + swGap); sw.y = startY; sw.w = swSize; sw.h = swSize;
          sw.sampleX = P.x + sw.nx * P.w; sw.sampleY = P.y + sw.ny * P.h;
        });
      }
      for (const zc of this.zoomCards) {
        const size = Math.round(clamp(Math.min(this.W, this.H) * 0.195, 92, 140));
        zc.w = size; zc.h = size;
        if (zc.corner === "tl") {
          zc.x = Math.max(RULER + 12, P.x - Math.round(size * 0.28));
          zc.y = P.y + 8; // Sits cleanly below top telemetry bar with zero collision!
        } else {
          zc.x = Math.min(this.W - size - 12, P.x + P.w - Math.round(size * 0.72));
          zc.y = P.y + P.h - size - 10; // Sits cleanly above bottom caption & color swatches!
        }
        zc.tx = P.x + zc.nx * P.w;
        zc.ty = P.y + zc.ny * P.h;
      }
      for (const it of this.texts) {
        if (it.role === "capMain") {
          it.x = STATE.mode === "polaroid" ? P.x + 2 : P.x;
          it.y = P.y + P.h + (STATE.mode === "polaroid" ? 28 : 26);
        } else if (it.role === "capSub") {
          it.x = STATE.mode === "polaroid" ? P.x + 2 : P.x;
          it.y = P.y + P.h + (STATE.mode === "polaroid" ? 49 : 44);
        }
      }
    }

    loadPhoto(img, fileName = "") {
      this.sourceImg = img;
      this.fileName = fileName;
      this.analysis = analyzePhoto(img, STATE.density, STATE.focalOverride);
      this.resize();
      this.startRun();
    }

    buildChoreography() {
      const L = this.layout, P = L.photo, A = this.analysis;
      const tasks = [];
      let tid = 0;
      const mk = (phase, startAt, spec, deps = []) => {
        const t = { id: tid++, phase, startAt, spec, deps, state: "wait", doneAt: 0 };
        tasks.push(t);
        return t;
      };

      // Perimeter numbered lookbook callout markers (positioned cleanly away from zoom cards & bottom caption!)
      this.outerNodes = [
        { side: "top",    t: 0.42, off: -22, num: "01" },
        { side: "top",    t: 0.86, off: -22, num: "02" },
        { side: "right",  t: 0.22, off:  22, num: "07" },
        { side: "right",  t: 0.56, off:  22, num: "14" },
        { side: "left",   t: 0.44, off: -22, num: "04" },
        { side: "left",   t: 0.78, off: -22, num: "11" }
      ];

      // ---- ACT 1 (0.0 – 1.4s): Snappy Jagged Frame Drag + Crimson Focal Guides
      const tArtboard = mk(1, 0.42, { type: "artboard" }, []);
      const gV = { axis: "x", pos: L.focalX, cur: RULER, op: 1, flash: 0, dragging: false, vis: false };
      const gH = { axis: "y", pos: L.focalY, cur: RULER, op: 1, flash: 0, dragging: false, vis: false };
      this.guides = [gV, gH];
      mk(1, 0.78, { type: "guide", g: gV }, [tArtboard]);
      mk(1, 0.88, { type: "guide", g: gH }, [tArtboard]);

      // ---- ACT 2 (1.4 – 4.6s): RAPID PIXEL MATRIX ("先像素") + Eyedropper Palette
      this.pixelBlocks = A.pixelGrid.map((m, idx) => ({
        nx: m.nx, ny: m.ny, nw: m.nw, nh: m.nh,
        x: P.x + m.nx * P.w, y: P.y + m.ny * P.h, w: m.nw * P.w, h: m.nh * P.h,
        color: m.color, hex: m.hex, gy: m.gy,
        vis: false, draw: null, styled: false, popP: 0, flash: 0, done: false, idx
      }));
      this.pixelBlocks.forEach((pb, idx) => {
        const st = ACT_GATES.pixel + (idx / Math.max(1, this.pixelBlocks.length)) * 2.35;
        mk(2, st, { type: "pixel", pb }, [tArtboard]);
      });

      if (STATE.mode !== "pure") {
        this.swatches = A.palette.map((p) => ({
          nx: p.nx, ny: p.ny, x: 0, y: 0, w: 15, h: 15,
          color: p.hex, hex: p.hex, sampleX: 0, sampleY: 0,
          vis: false, styled: false, done: false
        }));
        this.swatches.forEach((sw, idx) => {
          mk(2, ACT_GATES.pixel + 1.1 + idx * 0.28, { type: "swatch", sw }, [tArtboard]);
        });
      }

      // ---- ACT 3 (4.6 – 8.0s): CLEAN VECTOR CONTOURS + RED TRACKING MESH ("再轮廓")
      this.contours = A.contours.map((c, idx) => ({
        normPts: c.pts,
        pts: c.pts.map((p) => ({ x: P.x + p.nx * P.w, y: P.y + p.ny * P.h })),
        color: idx % 3 === 0 ? RED : "#FFFFFF",
        placed: 0, edit: false, done: false, owner: null, fade: 1
      }));
      this.contours.forEach((ct, idx) => {
        const st = ACT_GATES.vector + 0.15 + (idx / Math.max(1, this.contours.length)) * 2.25;
        mk(3, st, { type: "contour", ct }, [tArtboard]);
      });

      // ---- ACT 4 (8.0 – 15.2s): 3-WAVE SNAPPY QUADTREE REFINEMENT + POP-UP RED MACRO ZOOM CARDS!
      this.tiles = A.detailCells.map((cell) => ({
        nx: cell.nx, ny: cell.ny, nw: cell.nw, nh: cell.nh,
        x: P.x + cell.nx * P.w, y: P.y + cell.ny * P.h, w: cell.nw * P.w, h: cell.nh * P.h,
        lx: cell.nx * P.w, ly: cell.ny * P.h,
        sx: cell.nx * A.iw, sy: cell.ny * A.ih, sw: cell.nw * A.iw, sh: cell.nh * A.ih,
        color: cell.color, depth: cell.depth, isFocus: cell.isFocus, areaRatio: cell.nw * cell.nh,
        vis: false, draw: null, styled: false, revealP: 0, flash: 0, done: false, committed: false
      }));

      const totalT = this.tiles.length;
      const cutA = Math.floor(totalT * 0.36);
      const cutB = Math.floor(totalT * 0.78);
      const allTileTasks = [];
      this.tiles.forEach((tile, idx) => {
        if (idx < cutA) {
          allTileTasks.push(mk(4, ACT_GATES.waveA + (idx / Math.max(1, cutA)) * 1.9, { type: "tile", tile, wave: "A" }, [tArtboard]));
        } else if (idx < cutB) {
          allTileTasks.push(mk(5, ACT_GATES.waveB + ((idx - cutA) / Math.max(1, cutB - cutA)) * 1.8, { type: "tile", tile, wave: "B" }, [tArtboard]));
        } else {
          allTileTasks.push(mk(6, ACT_GATES.waveC + ((idx - cutB) / Math.max(1, totalT - cutB)) * 1.55, { type: "tile", tile, wave: "C", finale: true }, [tArtboard]));
        }
      });

      // Signature Pop-Up Red-Bordered Macro Zoom Callout Cards (in gridpop mode!)
      if (STATE.mode === "gridpop") {
        this.zoomCards = A.zoomTargets.map((zt) => ({
          ...zt, x: 0, y: 0, w: 120, h: 120, tx: 0, ty: 0,
          vis: false, popP: 0, fadeOut: 0
        }));
        mk(5, ACT_GATES.waveB + 0.25, { type: "zoomCard", zc: this.zoomCards[0] }, [tArtboard]);
        mk(5, ACT_GATES.waveB + 1.05, { type: "zoomCard", zc: this.zoomCards[1] }, [tArtboard]);
      }

      // ---- ACT 5 (15.2 – 17.2s): CRISP CLARITY SWEEP + LOOKBOOK TYPOGRAPHY
      const tGrade = mk(7, ACT_GATES.grade, { type: "grade" }, allTileTasks);

      if (STATE.mode !== "pure") {
        const titleText = STATE.title || this.defaultTitle();
        const subText = STATE.subtitle || this.defaultSubtitle();
        const isPol = STATE.mode === "polaroid";
        const darkText = isPol || this.activeTheme.textDark;
        const capMain = {
          role: "capMain", x: 0, y: 0, text: titleText, shown: 0, editing: false, vis: false, done: false,
          font: isPol ? '600 15px "Georgia", "Noto Serif CJK SC", "Songti SC", serif' : '800 13.5px Inter, -apple-system, "PingFang SC", "Noto Sans CJK SC", "Microsoft YaHei", sans-serif',
          color: darkText ? "#14161D" : "#F5F7FF", align: "left"
        };
        const capSub = {
          role: "capSub", x: 0, y: 0, text: subText, shown: 0, editing: false, vis: false, done: false,
          font: '600 9.5px "SF Mono", Consolas, monospace',
          color: darkText ? "rgba(20, 22, 29, 0.72)" : "rgba(180, 194, 224, 0.8)", align: "left"
        };
        this.texts.push(capMain, capSub);
        mk(7, ACT_GATES.grade + 0.3, { type: "text", it: capMain }, [tGrade]);
        mk(7, ACT_GATES.grade + 0.55, { type: "text", it: capSub }, [tGrade]);
      }

      this.positionSwatchesAndCards();
      this.tasks = tasks;
      this.waitCount = tasks.length;
    }

    defaultTitle() {
      if (this.fileName) return this.fileName.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").slice(0, 26);
      return STATE.mode === "polaroid" ? "Golden Hour · Lab" : "LOOK 01 // GRID EDITION";
    }

    defaultSubtitle() {
      let dateStr = STATE.dateStr;
      if (!dateStr) {
        const d = new Date();
        dateStr = `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, "0")}.${String(d.getDate()).padStart(2, "0")}`;
      }
      return `${this.analysis.iw}×${this.analysis.ih} · 35MM · ${dateStr}`;
    }

    startRun() {
      resetRng(STATE.seed);
      this.resetSimState();
      this.computeLayout();
      this.buildChoreography();
      if (!STATE.hyperframes) {
        this.sfx.init();
        this.sfx.resetSeq();
      }

      for (let i = 0; i < 20; i++) {
        const left = i % 2 === 0;
        const c = this.makeCursor(left ? -36 - rand(0, 150) : this.W + 36 + rand(0, 150), rand(0.08, 0.92) * this.H, i < 12);
        c.follow = true;
        this.cursors.push(c);
      }

      this.started = true;
      this.startTime = 0;
      this.introHold = 0.42;
      this.sfx.whoosh(0.5, true);
    }

    makeCursor(x, y, home = false) {
      const id = this.nextId++;
      const fast = rng() < 0.35;
      return {
        id, x, y, home,
        name: AGENT_NAMES[id % AGENT_NAMES.length],
        color: AGENT_COLORS[id % AGENT_COLORS.length],
        shape: "arrow", press: 0, task: null, gen: null, ov: null,
        sampleColor: null, showTag: id % 2 === 0, trail: [],
        idleFor: 0, leaving: false, worked: false,
        vx: 0, vy: 0, angle: 0,
        speed: fast ? rand(980, 1480) : rand(460, 780),
        force: fast ? rand(3400, 5400) : rand(1200, 2300),
        spin: fast ? rand(2.2, 3.3) : rand(1.1, 2.0),
        swirl: rand(-1, 1), orbit: rand(65, 165), follow: false
      };
    }

    get phaseTempo() {
      const t = this.time * STATE.speed;
      let base = 1.65;
      if (t < ACT_GATES.pixel) base = 1.75;          // Crisp boot
      else if (t < ACT_GATES.vector) base = 1.65;    // Snappy Pixel Matrix
      else if (t < ACT_GATES.waveA) base = 1.68;     // Precision Vector Contours
      else if (t < ACT_GATES.waveB) base = 1.95;     // Wave 4A Ambient
      else if (t < ACT_GATES.waveC) base = 2.65;     // Wave 4B Beat Surge!
      else if (t < ACT_GATES.grade) base = 1.55;     // Wave 4C Face Finale (tight, punchy!)
      else base = 1.55;                              // Crisp clarity sweep & typing
      return base * STATE.speed;
    }

    available() {
      const st = this.time * STATE.speed;
      const out = [];
      for (const t of this.tasks) {
        if (t.state !== "wait" || st < t.startAt) continue;
        let ok = true;
        for (const d of t.deps) if (d.state !== "done") { ok = false; break; }
        if (ok) out.push(t);
      }
      return out;
    }

    pickTask(c, list) {
      let best = null, bestS = Infinity;
      for (const t of list) {
        const pos = this.taskAnchor(t);
        const dist = Math.hypot(pos.x - c.x, pos.y - c.y);
        const s = t.phase * 12000 + dist + (t.spec.type === "guide" || t.spec.type === "zoomCard" ? -5000 : 0);
        if (s < bestS) { bestS = s; best = t; }
      }
      return best;
    }

    taskAnchor(t) {
      const s = t.spec;
      if (s.type === "artboard") return { x: this.layout.photo.x, y: this.layout.photo.y };
      if (s.type === "guide") return s.g.axis === "x" ? { x: RULER, y: this.H * 0.4 } : { x: this.W * 0.4, y: RULER };
      if (s.type === "pixel") return { x: s.pb.x, y: s.pb.y };
      if (s.type === "contour") return s.ct.pts[0];
      if (s.type === "tile") return { x: s.tile.x, y: s.tile.y };
      if (s.type === "swatch") return { x: s.sw.sampleX, y: s.sw.sampleY };
      if (s.type === "zoomCard") return { x: s.zc.tx, y: s.zc.ty };
      if (s.type === "grade") return { x: this.layout.photo.x, y: this.layout.photo.y };
      if (s.type === "text") return { x: s.it.x, y: s.it.y };
      return { x: this.W / 2, y: this.H / 2 };
    }

    step(dt) {
      dt = Math.min(dt, 0.05);
      this.time += dt;
      const st = this.time * STATE.speed;

      // Drive 124 BPM beat sequencer synced cleanly to visual acts
      if (this.started) this.sfx.updateBeat(st, this.complete);

      // Phase transition whooshes & clean horizontal vector scan pulse
      if (!this.sfxFlags.vector && st >= ACT_GATES.vector) {
        this.sfxFlags.vector = true;
        this.sfx.whoosh(0.55, true);
        this.vectorScan = { active: true, y: 0, alpha: 1 };
      }
      if (!this.sfxFlags.peak && st >= ACT_GATES.waveB) {
        this.sfxFlags.peak = true;
        this.sfx.whoosh(0.4, false);
      }

      if (this.vectorScan.active) {
        this.vectorScan.y += dt * 0.9 * STATE.speed;
        if (this.vectorScan.y >= 1) {
          this.vectorScan.alpha = Math.max(0, this.vectorScan.alpha - dt * 2.8);
          if (this.vectorScan.alpha <= 0) this.vectorScan.active = false;
        }
      }

      // Red Tracking Constellation Envelope (active during Acts 3-4, wiped cleanly away during Act 5 Clarity Sweep!)
      const activeTrack = st >= ACT_GATES.vector + 0.5 && STATE.mode === "gridpop" && !this.gradeSweep.active && !this.gradeSweep.done && !this.complete;
      const targetTrack = activeTrack ? 0.96 : 0;
      this.trackAlpha += (targetTrack - this.trackAlpha) * Math.min(1, dt * (activeTrack ? 4.5 : 8.0));

      // Zoom Cards Pop Animation
      for (const zc of this.zoomCards) {
        if (zc.vis && zc.popP < 1) zc.popP = Math.min(1, zc.popP + dt * 3.2 * STATE.speed);
      }

      // Rulers
      if (this.rulers.want > 0) this.rulers.lastNeed = this.time;
      const rt = this.time - this.rulers.lastNeed < 1.1 ? 1 : 0;
      this.rulers.t += (rt - this.rulers.t) * Math.min(1, dt * 8);
      if (Math.abs(rt - this.rulers.t) < 0.002) this.rulers.t = rt;

      // Pixel Matrix pop
      for (const pb of this.pixelBlocks) {
        if (pb.styled && pb.popP < 1) pb.popP = Math.min(1, pb.popP + dt * 4.4 * STATE.speed);
        if (pb.flash > 0) pb.flash = Math.max(0, pb.flash - dt * 2.8 * STATE.speed);
      }

      // Quadtree curtain wipes -> commit to revealCanvas
      for (const tile of this.tiles) {
        if (tile.flash > 0) tile.flash = Math.max(0, tile.flash - dt * 3.0 * STATE.speed);
        if (tile.styled && tile.revealP < 1) {
          tile.revealP = Math.min(1, tile.revealP + dt * 2.9 * STATE.speed);
          if (tile.revealP >= 1 && !tile.committed) {
            tile.committed = true;
            const pad = 0.85;
            this.revealCtx.drawImage(
              this.sourceImg, tile.sx, tile.sy, tile.sw, tile.sh,
              tile.lx - pad * 0.5, tile.ly - pad * 0.5, tile.w + pad, tile.h + pad
            );
          }
        }
      }

      // Contours dissolve smoothly once photo dominates
      const tileDoneRatio = this.tiles.length ? this.tiles.filter((t) => t.styled).length / this.tiles.length : 0;
      for (const ct of this.contours) {
        if (ct.done && (tileDoneRatio > 0.52 || this.gradeSweep.active)) {
          ct.fade = Math.max(0, ct.fade - dt * 0.8 * STATE.speed);
        }
      }

      for (const g of this.guides) {
        if (!g.vis) continue;
        if (g.flash > 0) g.flash = Math.max(0, g.flash - dt * 1.8);
        if (!g.dragging && (this.gradeSweep.active || this.complete)) g.op = Math.max(0, g.op - dt * 1.3);
      }

      this.updatePhaseLabel();

      for (const c of this.cursors) {
        c.trail.push({ x: c.x, y: c.y });
        if (c.trail.length > 9) c.trail.shift();
      }

      if (this.introHold > 0) {
        this.introHold -= dt * STATE.speed;
        this.followBoids(dt, this.cursors, { x: this.layout.focalX, y: this.layout.focalY }, 0.88);
        if (this.introHold <= 0) for (const c of this.cursors) { c.follow = false; c.gen = null; }
        return;
      }

      if (!this.flocking && this.started && this.waitCount === 0) {
        for (const c of this.cursors) {
          if (!c.task && !c.follow && !c.leaving) {
            if (STATE.exitOnFinish || STATE.recording) { c.leaving = true; c.gen = this.leave(c); }
            else { c.follow = true; c.gen = null; }
            c.ov = null; c.shape = "arrow";
          }
        }
        if (this.cursors.every((c) => !c.task) && !this.complete) {
          this.complete = true;
          this.flocking = true;
          this.endTime = this.time;
          this.sfx.shutterResolve();
          if (this.onComplete) this.onComplete();
        }
      }

      if (this.flocking) {
        if (STATE.exitOnFinish || STATE.recording) {
          for (const c of [...this.cursors]) {
            if (!c.leaving) { c.leaving = true; c.follow = false; c.gen = this.leave(c); }
            if (c.gen.next(dt).done) this.cursors.splice(this.cursors.indexOf(c), 1);
          }
        } else {
          this.followBoids(dt, this.cursors, null, 1.0);
        }
        return;
      }

      const avail = this.available();
      const targetCap =
        st < ACT_GATES.vector  ? 22 :
        st < ACT_GATES.waveA   ? 18 :
        st < ACT_GATES.waveB   ? 28 :
        st < ACT_GATES.waveC   ? (STATE.density === "cinema" ? 44 : 40) :
        st < ACT_GATES.grade   ? 24 : 16;

      const want = clamp(10 + Math.floor(avail.length * 0.65), 10, targetCap);
      this.spawnCooldown -= dt;
      const activeCount = this.cursors.filter((c) => !c.leaving).length;
      const busyCount = this.cursors.filter((c) => c.task).length;
      if (activeCount < want && avail.length > activeCount - busyCount && this.spawnCooldown <= 0) {
        const left = rng() < 0.5;
        this.cursors.push(this.makeCursor(left ? -36 : this.W + 36, rand(0.12, 0.88) * this.H));
        this.spawnCooldown = 0.032;
      }

      for (const c of this.cursors) {
        if (c.task || c.leaving || c.follow) continue;
        const t = this.pickTask(c, avail);
        if (!t) continue;
        avail.splice(avail.indexOf(t), 1);
        t.state = "active";
        this.waitCount--;
        c.task = t; c.worked = true; c.idleFor = 0;
        c.gen = this.runTask(c, t);
      }

      for (const c of [...this.cursors]) {
        if (c.follow) continue;
        c.press = Math.max(0, c.press - dt * 6.5);
        if (c.angle !== 0) c.angle = Math.abs(c.angle) < 0.4 ? 0 : c.angle * (1 - Math.min(1, dt * 10));
        if (!c.task) {
          c.idleFor += dt;
          if (!c.leaving && c.idleFor > 1.5 && this.cursors.filter((m) => !m.leaving).length > 10 && !c.home) {
            c.leaving = true; c.gen = this.leave(c);
          }
          if (!c.gen) c.gen = this.idle(c);
        }
        if (c.gen && c.gen.next(dt).done) {
          if (c.task) {
            c.task.state = "done"; c.task.doneAt = this.time; this.doneCount++;
            c.task = null; c.ov = null; c.sampleColor = null; c.shape = "arrow";
          }
          c.gen = null;
          if (c.leaving) { if (c.worked) this.retired++; this.cursors.splice(this.cursors.indexOf(c), 1); }
        }
      }
    }

    updatePhaseLabel() {
      const st = this.time * STATE.speed;
      if (this.complete) { this.phaseCode = "06 // LOOKBOOK READY"; this.phaseLabel = "潮酷画报还原完成"; return; }
      if (this.gradeSweep.active || st >= ACT_GATES.grade) { this.phaseCode = "05 // CLARITY FLASH"; this.phaseLabel = "光影终扫 · 100% 还原"; return; }
      if (st < ACT_GATES.pixel)  { this.phaseCode = "01 // GRID LOCK";    this.phaseLabel = "3D 网格锁定 · 锯齿画框"; }
      else if (st < ACT_GATES.vector) { this.phaseCode = "02 // PIXEL MATRIX"; this.phaseLabel = "像素矩阵铺底 · 吸管采色"; }
      else if (st < ACT_GATES.waveA)  { this.phaseCode = "03 // VECTOR MESH";  this.phaseLabel = "钢笔描摹轮廓 · 红色轨迹网"; }
      else if (st < ACT_GATES.waveB)  { this.phaseCode = "04A // DEPTH SYNC";  this.phaseLabel = "背景空间与景深细化"; }
      else if (st < ACT_GATES.waveC)  { this.phaseCode = "04B // BEAT SURGE";  this.phaseLabel = "多光标卡点加速 · 局部特写弹出"; }
      else                            { this.phaseCode = "04C // FOCAL BLOOM"; this.phaseLabel = "锁定人像核心精细还原"; }
    }

    flockTarget() {
      if (this.mouse) return this.mouse;
      const t = this.time;
      return { x: this.W * (0.5 + 0.25 * Math.sin(t * 0.42)), y: this.H * (0.5 + 0.22 * Math.sin(t * 0.58 + 1)) };
    }

    followBoids(dt, list, target, scale = 1) {
      const m = this.mouse, o = target || this.flockTarget(), time = this.time;
      if (m && this.lastT && dt > 0) {
        const k = Math.min(1, dt * 18);
        this.tv.x += ((m.x - this.lastT.x) / dt - this.tv.x) * k;
        this.tv.y += ((m.y - this.lastT.y) / dt - this.tv.y) * k;
      }
      this.lastT = m;
      const R = 145 * scale * (1 + 0.16 * Math.sin(time * 0.6));
      const swirl = Math.tanh(Math.cos(time * 0.14) * 3);
      const want = [];
      for (const c of list) {
        const vx = c.x - o.x, vy = c.y - o.y, d = Math.hypot(vx, vy) || 0.01;
        const nx = vx / d, ny = vy / d, ang = Math.atan2(vy, vx);
        const rr = R * (1 + 0.26 * Math.sin(3 * ang + time * 0.7)) + (c.orbit - 115) * 0.55 * scale;
        const tang = 310 * (0.7 + c.spin * 0.2) * swirl;
        const rad = clamp((rr - d) * 4, -2400, 1400);
        const far = clamp((d - rr) / 560, 0, 1);
        want.push([-ny * tang + nx * rad - ny * c.swirl * 380 * far, nx * tang + ny * rad + nx * c.swirl * 380 * far]);
      }
      for (let i = 0; i < list.length; i++) {
        const c = list[i]; let ax = 0, ay = 0, wsum = 0;
        for (let j = 0; j < list.length; j++) {
          if (j === i) continue;
          const q = list[j], d = Math.hypot(q.x - c.x, q.y - c.y);
          if (d > 86) continue;
          const w = 1 - d / 86; ax += q.vx * w; ay += q.vy * w; wsum += w;
        }
        let [fx, fy] = want[i];
        if (wsum > 0) { fx = fx * 0.7 + (ax / wsum) * 0.3; fy = fy * 0.7 + (ay / wsum) * 0.3; }
        const dist = Math.max(0, Math.hypot(c.x - o.x, c.y - o.y) - 180 * scale);
        const maxV = c.speed * (1.25 + Math.min(3.0, dist / 90));
        const L = Math.hypot(fx, fy);
        if (L > maxV) { fx *= maxV / L; fy *= maxV / L; }
        let gx = (fx - c.vx) * 6, gy = (fy - c.vy) * 6;
        const maxF = c.force * (1.4 + Math.min(4.8, dist / 50));
        const G = Math.hypot(gx, gy);
        if (G > maxF) { gx *= maxF / G; gy *= maxF / G; }
        c.vx += gx * dt; c.vy += gy * dt; c.x += c.vx * dt; c.y += c.vy * dt;
      }
      for (const c of list) {
        if (Math.hypot(c.vx, c.vy) < 30) continue;
        const d = ((((Math.atan2(c.vy, c.vx) * 180) / Math.PI + 128 - c.angle + 540) % 360) + 360) % 360 - 180;
        c.angle += d * Math.min(1, dt * 8);
        c.press = Math.max(0, c.press - dt * 6);
      }
    }

    *wait(t) { let n = 0; while (n < t) n += (yield) * this.phaseTempo; }

    *moveTo(c, target, o = {}) {
      const get = typeof target === "function" ? target : () => target;
      const x0 = c.x, y0 = c.y, p0 = get();
      const dist = Math.hypot(p0.x - x0, p0.y - y0);
      if (dist < 0.6) { c.x = p0.x; c.y = p0.y; if (o.onStep) o.onStep(); return; }
      const dur = clamp(0.12 + Math.sqrt(dist) * 0.02, 0.14, 0.85) / (o.speed || 1);
      const bend = (o.bend != null ? o.bend : (rng() < 0.5 ? -1 : 1) * rand(0.04, 0.14)) * Math.min(dist, 500);
      let t = 0;
      while (t < dur) {
        t += (yield) * this.phaseTempo;
        const k = Math.min(1, t / dur);
        const e = o.drag || k < 0.15 ? easeInOut(k) : easeOut(k);
        const p = get();
        const dx = p.x - x0, dy = p.y - y0, L = Math.hypot(dx, dy) || 1;
        const off = Math.sin(Math.PI * e) * bend;
        c.x = x0 + dx * e + (-dy / L) * off;
        c.y = y0 + dy * e + (dx / L) * off;
        if (o.onStep) o.onStep();
      }
      const p = get(); c.x = p.x; c.y = p.y; if (o.onStep) o.onStep();
    }

    *click(c) { c.press = 1; this.sfx.press(c.x, this.W); yield* this.wait(0.06); }

    *idle(c) {
      for (;;) {
        const P = this.layout.photo;
        yield* this.moveTo(c, { x: clamp(P.x + rand(-65, P.w + 65), 30, this.W - 30), y: clamp(P.y + rand(-45, P.h + 45), 30, this.H - 30) }, { speed: 0.45 });
        let w = rand(0.25, 0.85); while (w > 0) w -= yield;
      }
    }

    *leave(c) {
      const right = c.x > this.W / 2;
      yield* this.moveTo(c, { x: right ? this.W + 75 : -75, y: clamp(c.y + rand(-60, 60), 30, this.H - 30) }, { speed: 1.05 });
    }

    runTask(c, t) {
      const s = t.spec;
      switch (s.type) {
        case "artboard": return this.actArtboard(c);
        case "guide":    return this.actGuide(c, s.g);
        case "pixel":    return this.actPixel(c, s.pb);
        case "swatch":   return this.actSwatch(c, s.sw);
        case "contour":  return this.actContour(c, s.ct);
        case "tile":     return this.actTile(c, s.tile, s.wave);
        case "zoomCard": return this.actZoomCard(c, s.zc);
        case "grade":    return this.actGrade(c);
        case "text":     return this.actText(c, s.it);
      }
      return this.wait(0.05);
    }

    *actArtboard(c) {
      this.rulers.want++;
      try {
        const getBox = () => (STATE.mode === "polaroid" ? this.layout.card : this.layout.photo);
        c.shape = "cross";
        yield* this.moveTo(c, () => ({ x: getBox().x, y: getBox().y }), { speed: 1.2 });
        c.press = 1; this.sfx.press(c.x, this.W);
        this.artboard.vis = true;
        this.artboard.draw = { x: getBox().x, y: getBox().y, w: 0, h: 0 };
        c.ov = () => {
          const b = this.artboard.draw || getBox();
          return [{ t: "box", b, color: "red", handles: true, rulerLines: true, badge: `${Math.round(b.w)} × ${Math.round(b.h)}` }];
        };
        yield* this.moveTo(c, () => ({ x: getBox().x + getBox().w, y: getBox().y + getBox().h }), {
          speed: 0.78, drag: true, bend: 0,
          onStep: () => {
            const b = getBox();
            this.artboard.draw = { x: b.x, y: b.y, w: Math.max(0, c.x - b.x), h: Math.max(0, c.y - b.y) };
          }
        });
        this.artboard.draw = null;
        this.artboard.styled = true;
        this.sfx.popBox(getBox().x + getBox().w / 2, this.W);
        c.shape = "arrow";
        yield* this.wait(0.24);
        c.ov = null;
      } finally { this.rulers.want--; }
    }

    *actGuide(c, g) {
      this.rulers.want++;
      try {
        const P = this.layout.photo;
        const from = g.axis === "x"
          ? { x: RULER * 0.5, y: clamp(P.y + P.h * rand(0.25, 0.65), 40, this.H - 40) }
          : { x: clamp(P.x + P.w * rand(0.25, 0.65), 40, this.W - 40), y: RULER * 0.5 };
        c.shape = "arrow";
        yield* this.moveTo(c, from, { speed: 1.15 });
        while (this.rulers.t < 0.8) yield;
        c.press = 1; c.shape = g.axis === "x" ? "ew" : "ns";
        g.vis = true; g.dragging = true; g.op = 1;
        const upd = () => { g.cur = g.axis === "x" ? c.x : c.y; };
        upd();
        const to = g.axis === "x" ? { x: g.pos, y: from.y + 30 } : { x: from.x + 24, y: g.pos };
        yield* this.moveTo(c, to, { speed: 0.68, drag: true, bend: 0, onStep: upd });
        g.cur = g.pos; g.dragging = false; g.flash = 1;
        this.sfx.snap(c.x, this.W);
        c.shape = "arrow";
        yield* this.wait(0.24);
      } finally { this.rulers.want--; }
    }

    *actPixel(c, pb) {
      c.shape = "cross";
      yield* this.moveTo(c, { x: pb.x, y: pb.y }, { speed: 1.25 });
      c.press = 0.9; pb.vis = true; pb.draw = { w: 0, h: 0 };
      const showHex = pb.idx % 6 === 0;
      c.ov = () => [{
        t: "box", color: "red",
        b: { x: pb.x, y: pb.y, w: pb.draw ? pb.draw.w : pb.w, h: pb.draw ? pb.draw.h : pb.h },
        handles: true,
        badge: showHex ? pb.hex : `${Math.round(pb.draw ? pb.draw.w : pb.w)} × ${Math.round(pb.draw ? pb.draw.h : pb.h)}`
      }];
      yield* this.moveTo(c, { x: pb.x + pb.w, y: pb.y + pb.h }, {
        speed: 1.1, drag: true, bend: 0,
        onStep: () => { pb.draw = { w: Math.max(0, c.x - pb.x), h: Math.max(0, c.y - pb.y) }; }
      });
      pb.draw = null; pb.styled = true; pb.flash = 1; pb.done = true;
      if (pb.idx % 2 === 0) this.sfx.press(pb.x + pb.w / 2, this.W);
      c.shape = "arrow";
      yield* this.wait(0.12);
      c.ov = null;
    }

    *actSwatch(c, sw) {
      c.shape = "eyedropper"; c.sampleColor = sw.color;
      yield* this.moveTo(c, { x: sw.sampleX, y: sw.sampleY }, { speed: 1.15 });
      yield* this.click(c);
      yield* this.wait(0.16);
      yield* this.moveTo(c, { x: sw.x + sw.w / 2, y: sw.y + sw.h / 2 }, { speed: 1.15 });
      yield* this.click(c);
      sw.vis = true; sw.styled = true; sw.done = true;
      c.sampleColor = null; c.shape = "arrow";
      c.ov = () => [{ t: "box", color: "red", b: { x: sw.x, y: sw.y, w: sw.w, h: sw.h }, handles: false, badge: sw.hex }];
      this.sfx.popBox(sw.x, this.W);
      yield* this.wait(0.3);
      c.ov = null;
    }

    *actContour(c, ct) {
      c.shape = "pen-add";
      yield* this.moveTo(c, ct.pts[0], { speed: 1.2 });
      yield* this.click(c);
      ct.edit = true; ct.placed = 1; ct.owner = c;
      c.shape = "pen";
      for (let i = 1; i < ct.pts.length; i++) {
        yield* this.moveTo(c, ct.pts[i], { speed: 1.38, bend: rand(-0.025, 0.025) });
        c.press = 0.9; ct.placed = i + 1;
        if (i % 2 === 0) this.sfx.press(c.x, this.W);
        yield* this.wait(0.05);
      }
      ct.owner = null;
      yield* this.wait(0.16);
      ct.edit = false; ct.done = true;
    }

    *actTile(c, tile, wave) {
      c.shape = "cross";
      const isSurge = wave === "B", isFinale = wave === "C";
      yield* this.moveTo(c, { x: tile.x, y: tile.y }, { speed: isSurge ? 2.2 : isFinale ? 1.25 : 1.5 });
      c.press = 0.9; tile.vis = true; tile.draw = { w: 0, h: 0 };
      const showBadge = tile.w >= 36 || (isFinale && c.id % 6 === 0);
      c.ov = () => [{
        t: "box", color: isFinale ? "red" : "cyan",
        b: { x: tile.x, y: tile.y, w: tile.draw ? tile.draw.w : tile.w, h: tile.draw ? tile.draw.h : tile.h },
        handles: tile.w >= 26, rulerLines: tile.w >= 76,
        badge: showBadge ? `${Math.round(tile.draw ? tile.draw.w : tile.w)} × ${Math.round(tile.draw ? tile.draw.h : tile.h)}` : null
      }];
      yield* this.moveTo(c, { x: tile.x + tile.w, y: tile.y + tile.h }, {
        speed: isSurge ? 1.9 : isFinale ? 1.05 : 1.3, drag: true, bend: 0,
        onStep: () => { tile.draw = { w: Math.max(0, c.x - tile.x), h: Math.max(0, c.y - tile.y) }; }
      });
      tile.draw = null; tile.styled = true; tile.flash = isFinale ? 1.0 : 0.55;
      c.shape = "arrow";
      if (!isSurge || c.id % 3 === 0) this.sfx.press(tile.x + tile.w / 2, this.W);
      yield* this.wait(isSurge ? 0.08 : isFinale ? 0.16 : 0.12);
      c.ov = null; tile.done = true;
    }

    // Pop open a red-bordered Macro Zoom Callout Card in the corner
    *actZoomCard(c, zc) {
      c.shape = "cross";
      yield* this.moveTo(c, { x: zc.tx, y: zc.ty }, { speed: 1.6 });
      yield* this.click(c);
      yield* this.moveTo(c, { x: zc.x + zc.w / 2, y: zc.y + zc.h / 2 }, { speed: 1.4, drag: true });
      zc.vis = true; zc.popP = 0.01;
      this.sfx.popBox(zc.x + zc.w / 2, this.W);
      c.shape = "arrow";
      yield* this.wait(0.35);
    }

    *actGrade(c) {
      c.shape = "ew";
      yield* this.moveTo(c, () => ({ x: this.layout.photo.x, y: this.layout.photo.y + this.layout.photo.h * 0.45 }), { speed: 1.2 });
      c.press = 1;
      this.gradeSweep.active = true; this.gradeSweep.progress = 0;
      this.sfx.whoosh(1.4, true);

      c.ov = () => {
        const P = this.layout.photo;
        return [{ t: "box", color: "red", b: { x: P.x, y: P.y, w: P.w * this.gradeSweep.progress, h: P.h }, handles: false, badge: `CLARITY · ${Math.round(this.gradeSweep.progress * 100)}%` }];
      };
      yield* this.moveTo(c, () => ({ x: this.layout.photo.x + this.layout.photo.w, y: this.layout.photo.y + this.layout.photo.h * 0.45 }), {
        speed: 0.56, drag: true, bend: 0,
        onStep: () => {
          const P = this.layout.photo;
          this.gradeSweep.progress = clamp((c.x - P.x) / Math.max(1, P.w), 0, 1);
          this.finalBlend = this.gradeSweep.progress;
        }
      });
      this.gradeSweep.progress = 1; this.finalBlend = 1; this.gradeSweep.done = true;
      c.shape = "arrow";
      yield* this.wait(0.18);
      this.gradeSweep.active = false; c.ov = null;
    }

    *actText(c, it) {
      c.shape = "cross";
      yield* this.moveTo(c, { x: it.x, y: it.y }, { speed: 1.3 });
      yield* this.click(c);
      it.vis = true; it.editing = true; it.shown = 0;
      c.shape = "ibeam";
      yield* this.moveTo(c, { x: it.x + 26, y: it.y + 16 }, { speed: 1.45 });
      const N = it.text.length; let budget = 0, i = 0;
      while (i < N) {
        budget += (yield) * this.phaseTempo;
        while (i < N && budget > 0) {
          const ch = it.text[i];
          budget -= rand(0.024, 0.056) + (ch === " " ? 0.018 : 0);
          i++; this.sfx.key(c.x, this.W, c.id, ch === " ");
        }
        it.shown = i;
      }
      yield* this.wait(0.12);
      it.editing = false; it.done = true; c.shape = "arrow";
    }

    // ------------------------------------------------------------------ Render Pipeline (3D Pop Grid + Jagged Cutout -> Clean Complete Photo!)
    traceJaggedPath(ctx, P, amp = 1) {
      if (amp <= 0.01) {
        ctx.beginPath();
        ctx.rect(P.x, P.y, P.w, P.h);
        return;
      }
      const pts = this.analysis.jagged;
      ctx.beginPath();
      for (let i = 0; i < pts.length; i++) {
        const bx = clamp(pts[i].nx, 0, 1);
        const by = clamp(pts[i].ny, 0, 1);
        // Interpolate jagged jitter smoothly down to 0 so final frame is a 100% complete straight-edged photo!
        const nx = bx + (pts[i].nx - bx) * amp;
        const ny = by + (pts[i].ny - by) * amp;
        const x = P.x + nx * P.w;
        const y = P.y + ny * P.h;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.closePath();
    }

    // Signature 3D Perspective Digital Grid Room Backdrop (matches 00:00 / 00:04 / 00:08 of reference!)
    renderPerspectiveGridBackdrop(ctx, W, H, theme) {
      const bg = ctx.createLinearGradient(0, 0, W, H);
      bg.addColorStop(0, theme.bgA);
      bg.addColorStop(1, theme.bgB);
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, W, H);

      // Subtle animated vanishing point breathing
      const vx = W * 0.5 + Math.sin(this.time * 0.45) * 14;
      const vy = H * 0.46 + Math.cos(this.time * 0.35) * 10;

      ctx.save();
      ctx.strokeStyle = theme.gridLine;
      ctx.lineWidth = 1.1;

      // Radial perspective rays from center vanishing point to all 4 edges
      const raysX = 10, raysY = 14;
      ctx.beginPath();
      for (let i = 0; i <= raysX; i++) {
        const x = (i / raysX) * W;
        ctx.moveTo(vx, vy); ctx.lineTo(x, 0);
        ctx.moveTo(vx, vy); ctx.lineTo(x, H);
      }
      for (let j = 1; j < raysY; j++) {
        const y = (j / raysY) * H;
        ctx.moveTo(vx, vy); ctx.lineTo(0, y);
        ctx.moveTo(vx, vy); ctx.lineTo(W, y);
      }
      ctx.stroke();

      // Concentric perspective depth rectangles (expanding subtly with time for kinetic 3D tunnel feel!)
      const depthRings = 9;
      const drift = (this.time * 0.14) % 1;
      ctx.beginPath();
      for (let k = 0; k < depthRings; k++) {
        const frac = Math.pow((k + drift) / depthRings, 1.65);
        const rx = vx - vx * frac;
        const ry = vy - vy * frac;
        const rw = W * frac;
        const rh = H * frac;
        ctx.rect(rx, ry, rw, rh);
      }
      ctx.stroke();
      ctx.restore();
    }

    render() {
      const ctx = this.ctx;
      const W = this.W, H = this.H;
      const L = this.layout;
      const theme = this.activeTheme;

      ctx.save();
      ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);

      // 1. 3D Perspective Pop-Grid Backdrop (or Dark Lab in Noir/Pure)
      this.renderPerspectiveGridBackdrop(ctx, W, H, theme);

      if (!L || !this.sourceImg) { ctx.restore(); return; }
      const P = L.photo, C = L.card;

      // Top Minimal Lookbook Telemetry Bar (GridPop mode)
      if (STATE.mode === "gridpop" && this.artboard.vis) {
        const pct = this.tasks.length ? Math.round((this.doneCount / this.tasks.length) * 100) : 0;
        const mm = String(Math.floor(this.time / 60)).padStart(2, "0");
        const ss = (this.time % 60).toFixed(1).padStart(4, "0");
        const ty = Math.max(RULER + 16, P.y - 46);

        ctx.save();
        // Crisp red pill phase badge (auto-sized to exact text width)
        ctx.font = '700 8.8px "SF Mono", Consolas, monospace';
        const pillW = ctx.measureText(this.phaseCode).width + 14;
        ctx.fillStyle = RED;
        ctx.beginPath();
        ctx.roundRect(P.x, ty - 8, pillW, 16, 3);
        ctx.fill();
        ctx.fillStyle = "#ffffff";
        ctx.textAlign = "left"; ctx.textBaseline = "middle";
        ctx.fillText(this.phaseCode, P.x + 7, ty + 0.5);

        ctx.fillStyle = theme.textDark ? "#14161D" : "#E6EEFF";
        ctx.textAlign = "right";
        ctx.fillText(`${pct}% · ${mm}:${ss}`, P.x + P.w, ty + 0.5);
        ctx.restore();
      }

      // Clean fade factor for all working overlays during Act 5 Clarity Sweep (1 during build -> 0 on final complete photo!)
      const overlayKeep = clamp(1 - easeOut(this.finalBlend) * 1.15, 0, 1);
      const jaggedAmp = clamp(1 - easeOut(this.finalBlend), 0, 1);

      // 2. Artboard Frame (Polaroid Card OR Jagged Pixel-Torn Cutout -> Crisp Complete Photo!)
      if (this.artboard.vis) {
        if (STATE.mode === "polaroid") {
          const b = this.artboard.draw || C;
          ctx.save();
          ctx.shadowColor = "rgba(0, 0, 0, 0.34)"; ctx.shadowBlur = 34; ctx.shadowOffsetY = 14;
          ctx.fillStyle = this.artboard.styled ? "#FAF8F4" : "rgba(250,248,244,0.35)";
          ctx.beginPath(); ctx.roundRect(b.x, b.y, b.w, b.h, 6); ctx.fill();
          ctx.restore();
          if (this.artboard.styled) { ctx.fillStyle = "#181a22"; ctx.fillRect(P.x, P.y, P.w, P.h); }
        } else if (STATE.mode === "gridpop") {
          const b = this.artboard.draw || P;
          ctx.save();
          ctx.shadowColor = "rgba(10, 12, 22, 0.30)"; ctx.shadowBlur = 30; ctx.shadowOffsetY = 14;
          if (this.artboard.styled) {
            this.traceJaggedPath(ctx, P, jaggedAmp);
            ctx.fillStyle = "#151720";
            ctx.fill();
          } else {
            ctx.fillStyle = "rgba(20, 22, 32, 0.45)";
            ctx.fillRect(b.x, b.y, b.w, b.h);
          }
          ctx.restore();
        } else {
          const b = this.artboard.draw || P;
          ctx.fillStyle = "#12141c";
          ctx.fillRect(b.x, b.y, b.w, b.h);
        }
      }

      // 3. Photo Reconstruction Layers inside Clipped Cutout
      if (this.artboard.styled) {
        ctx.save();
        if (STATE.mode === "gridpop") this.traceJaggedPath(ctx, P, jaggedAmp);
        else { ctx.beginPath(); ctx.rect(P.x, P.y, P.w, P.h); }
        ctx.clip();

        // 3a. ACT 2: Crisp Stylized Pixel Matrix ("先像素")
        for (const pb of this.pixelBlocks) {
          if (!pb.vis) continue;
          const w = pb.draw ? pb.draw.w : pb.w;
          const h = pb.draw ? pb.draw.h : pb.h;
          const gap = this.finalBlend > 0.05 ? 0 : 1.0;
          ctx.save();
          if (pb.styled) {
            const sc = 0.88 + 0.12 * easeOut(pb.popP);
            const cx = pb.x + w / 2, cy = pb.y + h / 2;
            ctx.translate(cx, cy); ctx.scale(sc, sc); ctx.translate(-cx, -cy);
            ctx.fillStyle = pb.color;
            ctx.fillRect(pb.x + gap * 0.5, pb.y + gap * 0.5, Math.max(1, w - gap), Math.max(1, h - gap));
            if (pb.flash > 0.02) {
              ctx.strokeStyle = "#ffffff";
              ctx.globalAlpha = pb.flash * 0.9;
              ctx.lineWidth = 1.6;
              ctx.strokeRect(pb.x + 1, pb.y + 1, w - 2, h - 2);
            }
          } else {
            ctx.fillStyle = "rgba(230, 46, 53, 0.16)";
            ctx.fillRect(pb.x, pb.y, w, h);
          }
          ctx.restore();
        }

        // 3b. ACT 4: Committed Crisp Photo Patches (zero-gap revealCanvas)
        ctx.drawImage(this.revealCanvas, P.x, P.y, P.w, P.h);

        // 3c. In-Flight Quadtree Tiles (curtain-wipe into crisp true photo)
        for (const tile of this.tiles) {
          if (!tile.vis || tile.committed) continue;
          const w = tile.draw ? tile.draw.w : tile.w;
          const h = tile.draw ? tile.draw.h : tile.h;
          ctx.fillStyle = tile.color;
          ctx.globalAlpha = tile.styled ? 0.5 * (1 - tile.revealP) : 0.4;
          ctx.fillRect(tile.x, tile.y, w, h);
          ctx.globalAlpha = 1;
          if (tile.styled && tile.revealP > 0) {
            const rh = tile.h * easeOut(tile.revealP);
            ctx.save();
            ctx.beginPath(); ctx.rect(tile.x, tile.y, tile.w + 0.6, rh + 0.6); ctx.clip();
            ctx.drawImage(this.sourceImg, tile.sx, tile.sy, tile.sw, tile.sh, tile.x, tile.y, tile.w + 0.5, tile.h + 0.5);
            ctx.restore();
          }
          if (tile.flash > 0.05) {
            ctx.save();
            ctx.strokeStyle = tile.isFocus ? RED : CYAN;
            ctx.globalAlpha = tile.flash * 0.75;
            ctx.lineWidth = 1.1;
            ctx.strokeRect(tile.x + 0.5, tile.y + 0.5, tile.w - 1, tile.h - 1);
            ctx.restore();
          }
        }

        // Clean horizontal white/red scan line when entering Act 3 Vector Mesh
        if (this.vectorScan.active && this.vectorScan.alpha > 0.01) {
          const sy = P.y + clamp(this.vectorScan.y, 0, 1) * P.h;
          ctx.save();
          ctx.globalAlpha = this.vectorScan.alpha * 0.7;
          const sg = ctx.createLinearGradient(0, sy - 26, 0, sy + 2);
          sg.addColorStop(0, "rgba(230, 46, 53, 0)");
          sg.addColorStop(1, "rgba(255, 255, 255, 0.35)");
          ctx.fillStyle = sg;
          ctx.fillRect(P.x, sy - 26, P.w, 28);
          ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.4;
          ctx.beginPath(); ctx.moveTo(P.x, sy); ctx.lineTo(P.x + P.w, sy); ctx.stroke();
          ctx.restore();
        }

        // 3f. ACT 3: Pen-Tool Vector Contours (wiped away cleanly as Clarity Sweep passes over!)
        for (const ct of this.contours) {
          if (ct.placed < 1 || ct.fade <= 0.01) continue;
          ctx.save();
          ctx.globalAlpha = ct.edit ? 0.98 : ct.fade * 0.92;
          const pts = ct.pts.slice(0, ct.placed);
          ctx.beginPath(); ctx.moveTo(pts[0].x, pts[0].y);
          for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y);
          if (ct.owner) ctx.lineTo(ct.owner.x, ct.owner.y);
          ctx.strokeStyle = ct.edit ? "#FFFFFF" : ct.color;
          ctx.lineWidth = ct.edit ? 1.8 : 1.35;
          ctx.stroke();

          if (ct.edit || ct.fade > 0.55) {
            for (const pt of pts) {
              ctx.beginPath(); ctx.arc(pt.x, pt.y, ct.edit ? 3.0 : 2.0, 0, Math.PI * 2);
              ctx.fillStyle = "#ffffff"; ctx.fill();
              ctx.strokeStyle = RED; ctx.lineWidth = 1.3; ctx.stroke();
            }
          }
          ctx.restore();
        }

        // 3g. Red Motion-Capture Tracking Skeleton + Micro Pills (rendered BEFORE Act 5 Clarity Sweep so scanline erases them cleanly!)
        if (this.trackAlpha > 0.02 && this.finalBlend < 0.99 && this.analysis.trackNodes.length >= 3) {
          const nodes = this.analysis.trackNodes.map((n) => ({ x: P.x + n.nx * P.w, y: P.y + n.ny * P.h, label: n.label }));
          ctx.save();
          ctx.globalAlpha = this.trackAlpha;
          ctx.strokeStyle = RED;
          ctx.lineWidth = 1.15;
          ctx.beginPath();
          for (let i = 1; i < nodes.length; i++) {
            ctx.moveTo(nodes[0].x, nodes[0].y); ctx.lineTo(nodes[i].x, nodes[i].y);
            if (i < nodes.length - 1) { ctx.moveTo(nodes[i].x, nodes[i].y); ctx.lineTo(nodes[i + 1].x, nodes[i + 1].y); }
          }
          ctx.stroke();

          for (let i = 0; i < nodes.length; i++) {
            const n = nodes[i];
            ctx.fillStyle = "#ffffff";
            ctx.beginPath(); ctx.arc(n.x, n.y, 2.8, 0, Math.PI * 2); ctx.fill();
            ctx.strokeStyle = RED; ctx.lineWidth = 1.3; ctx.stroke();

            if (i < 4) {
              ctx.font = '700 7.8px "SF Mono", Consolas, monospace';
              const tw = ctx.measureText(n.label).width;
              const px = clamp(n.x + 7, P.x + 4, P.x + P.w - tw - 12);
              const py = clamp(n.y - 7, P.y + 4, P.y + P.h - 16);
              ctx.fillStyle = "rgba(218, 34, 42, 0.92)";
              ctx.beginPath(); ctx.roundRect(px, py, tw + 8, 13, 2.5); ctx.fill();
              ctx.fillStyle = "#ffffff";
              ctx.textAlign = "left"; ctx.textBaseline = "middle";
              ctx.fillText(n.label, px + 4, py + 6.8);
            }
          }
          ctx.restore();
        }

        // 3h. ACT 5: Clean Luminous Editorial Clarity Sweep -> WIPES ALL LINES/CONTOURS into 100% Complete Pristine Photo!
        if (this.finalBlend > 0) {
          const sw = P.w * this.finalBlend;
          ctx.save();
          ctx.beginPath(); ctx.rect(P.x, P.y, sw + 1, P.h); ctx.clip();
          ctx.drawImage(this.sourceImg, P.x, P.y, P.w, P.h);
          ctx.restore();

          if (this.gradeSweep.active && this.finalBlend < 0.995) {
            const scanX = P.x + sw;
            const glow = ctx.createLinearGradient(scanX - 42, 0, scanX + 10, 0);
            glow.addColorStop(0, "rgba(255, 255, 255, 0)");
            glow.addColorStop(0.75, "rgba(255, 255, 255, 0.28)");
            glow.addColorStop(1, "rgba(255, 255, 255, 0.92)");
            ctx.fillStyle = glow;
            ctx.fillRect(scanX - 42, P.y, 52, P.h);
            ctx.strokeStyle = "#ffffff";
            ctx.shadowColor = RED; ctx.shadowBlur = 8; ctx.lineWidth = 2;
            ctx.beginPath(); ctx.moveTo(scanX, P.y); ctx.lineTo(scanX, P.y + P.h); ctx.stroke();
            ctx.shadowBlur = 0;
          }
        }

        ctx.restore(); // End cutout clip

        // Crisp dark ink stroke (morphs from jagged cutout to clean straight gallery frame on completion!)
        if (STATE.mode === "gridpop") {
          ctx.save();
          this.traceJaggedPath(ctx, P, jaggedAmp);
          ctx.strokeStyle = this.finalBlend > 0.95
            ? (theme.textDark ? "rgba(20, 22, 29, 0.85)" : "rgba(255, 255, 255, 0.35)")
            : (theme.textDark ? "#1B1C22" : "rgba(255,255,255,0.75)");
          ctx.lineWidth = this.finalBlend > 0.95 ? 1.5 : 1.6;
          ctx.stroke();
          ctx.restore();

          // Perimeter Numbered Circular Red/White Nodes (fade cleanly away as final complete photo settles!)
          if (overlayKeep > 0.01) {
            ctx.save();
            ctx.globalAlpha = overlayKeep;
            ctx.font = '700 7.5px "SF Mono", Consolas, monospace';
            ctx.textAlign = "center"; ctx.textBaseline = "middle";
            for (const nd of this.outerNodes) {
              let ex, ey, ox, oy;
              if (nd.side === "top")    { ex = P.x + nd.t * P.w; ey = P.y; ox = ex; oy = P.y + nd.off; }
              else if (nd.side === "bottom") { ex = P.x + nd.t * P.w; ey = P.y + P.h; ox = ex; oy = P.y + P.h + nd.off; }
              else if (nd.side === "left")   { ex = P.x; ey = P.y + nd.t * P.h; ox = P.x + nd.off; oy = ey; }
              else                           { ex = P.x + P.w; ey = P.y + nd.t * P.h; ox = P.x + P.w + nd.off; oy = ey; }

              ctx.strokeStyle = RED; ctx.lineWidth = 1;
              ctx.beginPath(); ctx.moveTo(ex, ey); ctx.lineTo(ox, oy); ctx.stroke();

              ctx.fillStyle = "#ffffff";
              ctx.beginPath(); ctx.arc(ox, oy, 8.5, 0, Math.PI * 2); ctx.fill();
              ctx.strokeStyle = RED; ctx.lineWidth = 1.3; ctx.stroke();
              ctx.fillStyle = INK;
              ctx.fillText(nd.num, ox, oy + 0.5);
            }
            ctx.restore();
          }
        }
      }

      // 4. Pop-Up Red-Bordered Macro Zoom Callout Cards (dissolve cleanly during Act 5 so final photo is 100% unobstructed!)
      if (overlayKeep > 0.01) {
        for (const zc of this.zoomCards) {
          if (!zc.vis || zc.popP <= 0.01) continue;
          const sc = easeOutBack(zc.popP) * (0.9 + 0.1 * overlayKeep);
          const cx = zc.x + zc.w / 2, cy = zc.y + zc.h / 2;

          ctx.save();
          ctx.globalAlpha = overlayKeep;
          ctx.strokeStyle = RED; ctx.lineWidth = 1.25;
          ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(zc.tx, zc.ty); ctx.stroke();
          ctx.fillStyle = "#ffffff";
          ctx.beginPath(); ctx.arc(zc.tx, zc.ty, 3.2, 0, Math.PI * 2); ctx.fill();
          ctx.stroke();

          ctx.translate(cx, cy); ctx.scale(sc, sc); ctx.translate(-cx, -cy);
          ctx.shadowColor = "rgba(0, 0, 0, 0.32)"; ctx.shadowBlur = 16; ctx.shadowOffsetY = 7;
          ctx.fillStyle = "#111";
          ctx.fillRect(zc.x, zc.y, zc.w, zc.h);
          ctx.shadowColor = "transparent"; ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;

          const cropFrac = 0.24;
          const sw = Math.min(this.analysis.iw, this.analysis.ih) * cropFrac;
          const sx = clamp(zc.nx * this.analysis.iw - sw / 2, 0, Math.max(0, this.analysis.iw - sw));
          const sy = clamp(zc.ny * this.analysis.ih - sw / 2, 0, Math.max(0, this.analysis.ih - sw));
          ctx.save();
          ctx.beginPath(); ctx.rect(zc.x, zc.y, zc.w, zc.h); ctx.clip();
          ctx.drawImage(this.sourceImg, sx, sy, sw, sw, zc.x, zc.y, zc.w, zc.h);
          ctx.strokeStyle = "rgba(230, 46, 53, 0.55)"; ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(cx - 10, cy); ctx.lineTo(cx + 10, cy);
          ctx.moveTo(cx, cy - 10); ctx.lineTo(cx, cy + 10);
          ctx.stroke();
          ctx.restore();

          ctx.strokeStyle = RED; ctx.lineWidth = 2.2;
          ctx.strokeRect(zc.x, zc.y, zc.w, zc.h);

          ctx.font = '700 8px "SF Mono", Consolas, monospace';
          const tw = ctx.measureText(zc.tag).width;
          ctx.fillStyle = RED;
          ctx.fillRect(zc.x - 1, zc.y - 14, tw + 10, 14);
          ctx.fillStyle = "#ffffff";
          ctx.textAlign = "left"; ctx.textBaseline = "middle";
          ctx.fillText(zc.tag, zc.x + 4, zc.y - 7);
          ctx.restore();
        }
      }

      // 5. Real Palette Swatches & Typewriter Lookbook Captions
      for (const sw of this.swatches) {
        if (!sw.vis) continue;
        ctx.save();
        ctx.fillStyle = sw.color;
        ctx.beginPath(); ctx.roundRect(sw.x, sw.y, sw.w, sw.h, 3.5); ctx.fill();
        ctx.strokeStyle = theme.textDark ? "rgba(20,22,29,0.35)" : "rgba(255,255,255,0.28)";
        ctx.lineWidth = 1; ctx.stroke();
        ctx.restore();
      }

      for (const it of this.texts) {
        if (!it.vis) continue;
        const shownStr = it.text.slice(0, it.shown);
        ctx.save();
        ctx.font = it.font; ctx.fillStyle = it.color;
        ctx.textAlign = it.align || "left"; ctx.textBaseline = "top";
        ctx.fillText(shownStr, it.x, it.y);
        if (it.editing && Math.floor(this.time * 2.8) % 2 === 0) {
          const w = ctx.measureText(shownStr).width;
          ctx.fillStyle = RED; ctx.fillRect(it.x + w + 2, it.y - 1, 2, 14);
        }
        ctx.restore();
      }

      // 6. Crimson Composition Guides + Rotating FOCAL LOCK Reticle
      for (const g of this.guides) {
        if (!g.vis || g.op <= 0.01) continue;
        ctx.save();
        ctx.globalAlpha = g.op * 0.8;
        ctx.strokeStyle = RED;
        ctx.lineWidth = 1 + g.flash * 1.1;
        ctx.beginPath();
        if (g.axis === "x") { ctx.moveTo(g.cur, 0); ctx.lineTo(g.cur, H); }
        else { ctx.moveTo(0, g.cur); ctx.lineTo(W, g.cur); }
        ctx.stroke();
        ctx.restore();
      }

      if (this.guides.length === 2 && this.guides[0].vis && this.guides[1].vis && this.guides[0].op > 0.15) {
        const op = Math.min(this.guides[0].op, this.guides[1].op);
        ctx.save();
        ctx.globalAlpha = op * 0.94;
        ctx.translate(L.focalX, L.focalY);
        ctx.save();
        ctx.rotate(this.time * 1.1);
        ctx.strokeStyle = RED; ctx.setLineDash([5, 4]); ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.arc(0, 0, 17, 0, Math.PI * 2); ctx.stroke();
        ctx.restore();
        ctx.fillStyle = RED; ctx.beginPath(); ctx.arc(0, 0, 2.6, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = RED; ctx.beginPath(); ctx.roundRect(21, -8, 62, 16, 3); ctx.fill();
        ctx.fillStyle = "#ffffff"; ctx.font = '700 8.5px "SF Mono", Consolas, monospace';
        ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText("FOCAL LOCK", 52, 0.5);
        ctx.restore();
      }

      // 7. Live Selection Boxes & Badges
      const rulerHighlightsX = [], rulerHighlightsY = [];
      let badgeBudget = 5;
      for (const c of this.cursors) {
        if (!c.ov) continue;
        for (const v of c.ov()) {
          if (v.t !== "box") continue;
          const b = v.b;
          const col = v.color === "red" ? RED : "#0D99FF";
          ctx.save();
          if (v.rulerLines && this.rulers.t > 0.08 && b.w > 10 && b.h > 10) {
            ctx.save();
            ctx.strokeStyle = col; ctx.globalAlpha = this.rulers.t * 0.52;
            ctx.setLineDash([2.5, 2.5]); ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(RULER, b.y + b.h / 2); ctx.lineTo(b.x, b.y + b.h / 2);
            ctx.moveTo(b.x + b.w / 2, RULER); ctx.lineTo(b.x + b.w / 2, b.y);
            ctx.stroke(); ctx.restore();
            rulerHighlightsX.push([b.x, b.w]); rulerHighlightsY.push([b.y, b.h]);
          }
          ctx.strokeStyle = col; ctx.lineWidth = 1.1;
          ctx.strokeRect(b.x + 0.5, b.y + 0.5, b.w, b.h);
          if (v.handles) {
            ctx.fillStyle = "#ffffff";
            for (const [hx, hy] of [[b.x, b.y], [b.x + b.w, b.y], [b.x, b.y + b.h], [b.x + b.w, b.y + b.h]]) {
              ctx.fillRect(hx - 2.8, hy - 2.8, 5.6, 5.6); ctx.strokeRect(hx - 2.8, hy - 2.8, 5.6, 5.6);
            }
          }
          if (v.badge && b.w > 8 && badgeBudget > 0) {
            badgeBudget--;
            ctx.font = '700 9.5px "SF Mono", Inter, monospace';
            const tw = ctx.measureText(v.badge).width;
            const bw = tw + 10, bh = 16;
            const bx = clamp(b.x + b.w / 2 - bw / 2, RULER + 4, W - bw - 4);
            const by = clamp(b.y + b.h + 7, RULER + 4, H - bh - 4);
            ctx.fillStyle = col;
            ctx.beginPath(); ctx.roundRect(bx, by, bw, bh, 3); ctx.fill();
            ctx.fillStyle = "#ffffff"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
            ctx.fillText(v.badge, bx + bw / 2, by + bh / 2 + 0.5);
          }
          ctx.restore();
        }
      }

      // 8. Canvas 20px Rulers
      if (this.rulers.t > 0.01) this.renderRulersCanvas(ctx, rulerHighlightsX, rulerHighlightsY, theme);

      // 9. Multiplayer Cursors + Trails
      for (const c of this.cursors) drawCursorCanvas(ctx, c, STATE.showNames);

      ctx.restore();
    }

    renderRulersCanvas(ctx, hiX, hiY, theme) {
      const t = this.rulers.t, W = this.W, H = this.H, step = 100;
      ctx.save();
      ctx.translate(0, (t - 1) * RULER);
      ctx.fillStyle = theme.rulerBg; ctx.fillRect(0, 0, W, RULER);
      for (const [x, w] of hiX) { ctx.fillStyle = "rgba(230, 46, 53, 0.28)"; ctx.fillRect(x, 0, w, RULER); }
      ctx.strokeStyle = "rgba(255,255,255,0.28)"; ctx.fillStyle = "rgba(255,255,255,0.68)";
      ctx.font = '500 8.5px "SF Mono", Consolas, monospace'; ctx.textBaseline = "top";
      for (let x = 0; x < W; x += step / 2) {
        const major = x % step === 0;
        ctx.beginPath(); ctx.moveTo(x + 0.5, major ? 12 : 15); ctx.lineTo(x + 0.5, RULER); ctx.stroke();
        if (major && x >= RULER) ctx.fillText(String(x), x + 3, 3);
      }
      ctx.restore();

      ctx.save();
      ctx.translate((t - 1) * RULER, 0);
      ctx.fillStyle = theme.rulerBg; ctx.fillRect(0, 0, RULER, H);
      for (const [y, h] of hiY) { ctx.fillStyle = "rgba(230, 46, 53, 0.28)"; ctx.fillRect(0, y, RULER, h); }
      ctx.strokeStyle = "rgba(255,255,255,0.28)"; ctx.fillStyle = "rgba(255,255,255,0.68)";
      ctx.font = '500 8.5px "SF Mono", Consolas, monospace';
      for (let y = 0; y < H; y += step / 2) {
        const major = y % step === 0;
        ctx.beginPath(); ctx.moveTo(major ? 12 : 15, y + 0.5); ctx.lineTo(RULER, y + 0.5); ctx.stroke();
        if (major && y >= RULER) { ctx.save(); ctx.translate(11, y - 3); ctx.rotate(-Math.PI / 2); ctx.fillText(String(y), 0, 0); ctx.restore(); }
      }
      ctx.restore();
      ctx.fillStyle = theme.rulerBg; ctx.globalAlpha = t; ctx.fillRect(0, 0, RULER, RULER); ctx.globalAlpha = 1;
    }
  }

  // ------------------------------------------------------------------ App & Export Wiring
  // ------------------------------------------------------------------ Deterministic Timeline & Canvas Bootstrap
  const canvas = document.getElementById("stage");
  const studio = new GridPopStudio(canvas);

  let hfReady = false, pendingSeek = 0, simSteps = 0, renderedStep = -1;

  function seekToTime(sec) {
    const t = clamp(Number(sec) || 0, 0, Math.max(STATE.duration, 24));
    if (!hfReady) { pendingSeek = t; return; }
    const targetStep = Math.round(t * 60);
    if (targetStep === renderedStep) return;
    if (targetStep < simSteps) {
      studio.startRun();
      simSteps = 0;
    }
    const dt = 1 / 60;
    while (simSteps < targetStep) {
      studio.step(dt);
      simSteps++;
    }
    studio.render();
    renderedStep = simSteps;
  }

  const hfTimeline = {
    duration: () => STATE.duration,
    time(t) { if (t === undefined) return simSteps / 60; seekToTime(t); return this; },
    seek(t) { seekToTime(t); return this; },
    progress(p) {
      if (p === undefined) return clamp((simSteps / 60) / Math.max(0.001, STATE.duration), 0, 1);
      seekToTime(p * STATE.duration);
      return this;
    },
    pause() { return this; },
    play() { return this; },
    paused() { return true; }
  };

  window.__timelines = window.__timelines || {};
  window.__timelines["gridpop-poster"] = hfTimeline;

  window.addEventListener("hf-seek", (e) => {
    if (e && e.detail && typeof e.detail.time === "number") seekToTime(e.detail.time);
  });

  window.addEventListener("resize", () => {
    studio.resize();
    if (STATE.hyperframes && hfReady) studio.render();
  });

  window.__gridpopStudio = {
    studio,
    state: STATE,
    seekTo(sec) {
      hfReady = true;
      seekToTime(sec);
      return { time: studio.time, done: studio.doneCount, total: studio.tasks.length, phase: studio.phaseCode, complete: studio.complete };
    }
  };

  let lastNow = performance.now();
  function previewFrame(now) {
    const dt = Math.min(0.05, (now - lastNow) / 1000);
    lastNow = now;
    studio.step(dt);
    studio.render();
    requestAnimationFrame(previewFrame);
  }

  const startAfterLoad = (img, fname) => {
    studio.loadPhoto(img, fname);
    if (STATE.hyperframes) {
      hfReady = true;
      simSteps = 0;
      renderedStep = -1;
      seekToTime(pendingSeek);
      return;
    }
    const seek = parseFloat(qs.get("seek") || "0");
    if (seek > 0) {
      hfReady = true;
      simSteps = 0;
      renderedStep = -1;
      seekToTime(seek);
    } else {
      requestAnimationFrame(previewFrame);
    }
  };

  const preloaded = document.getElementById("source-photo");
  if (preloaded && preloaded.tagName === "IMG") {
    if (preloaded.complete && preloaded.naturalWidth > 0) {
      startAfterLoad(preloaded, userCfg.fileName || "");
    } else {
      preloaded.addEventListener("load", () => startAfterLoad(preloaded, userCfg.fileName || ""), { once: true });
    }
  } else {
    const photoSource = userCfg.imageSrc || userCfg.imageDataUrl;
    if (photoSource) {
      const img = new Image();
      img.onload = () => startAfterLoad(img, userCfg.fileName || "");
      img.src = photoSource;
    }
  }
})();