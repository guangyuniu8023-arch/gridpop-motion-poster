#!/usr/bin/env python3
"""Deterministic 6-Act Python Canvas Engine for GridPop Motion Poster.

Faithful offline Python port of assets/js/gridpop-engine.js using NumPy, Pillow,
and optional OpenCV (LINE_AA) so the skill renders 1080p 60fps MP4 directly in
sandbox environments without requiring an external web rendering service.
"""
from __future__ import annotations

from datetime import datetime
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    import cv2  # type: ignore
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False


# ---------------------------------------------------------------------------
# Design Tokens & Colorways (1:1 with assets/js/gridpop-engine.js)
# ---------------------------------------------------------------------------

RED = (230, 46, 53)
RED_DARK = (181, 23, 31)
CYAN = (0, 224, 255)
BLUE_SEL = (13, 153, 255)
INK = (20, 22, 29)
WHITE = (255, 255, 255)
RULER = 20.0

GRID_THEMES: dict[str, dict[str, Any]] = {
    "lilac": {
        "name": "CYBER LILAC",
        "bgA": (197, 176, 255),
        "bgB": (164, 139, 245),
        "gridLine": (255, 255, 255, 0.42),
        "accent": RED,
        "textDark": True,
        "rulerBg": (18, 17, 28, 0.90),
    },
    "lemon": {
        "name": "LEMON YELLOW",
        "bgA": (255, 241, 118),
        "bgB": (245, 220, 73),
        "gridLine": (255, 255, 255, 0.50),
        "accent": RED,
        "textDark": True,
        "rulerBg": (20, 19, 16, 0.90),
    },
    "mint": {
        "name": "MINT CYBER",
        "bgA": (58, 232, 184),
        "bgB": (26, 196, 153),
        "gridLine": (255, 255, 255, 0.42),
        "accent": RED,
        "textDark": True,
        "rulerBg": (12, 24, 24, 0.90),
    },
    "noir": {
        "name": "NOIR LAB",
        "bgA": (17, 19, 29),
        "bgB": (7, 8, 13),
        "gridLine": (0, 224, 255, 0.16),
        "accent": (255, 46, 99),
        "textDark": False,
        "rulerBg": (14, 16, 24, 0.95),
    },
}

AGENT_NAMES = [
    "Pixel", "Mesh", "Track", "Scan", "Zoom", "Node",
    "Optics", "Crop", "Chroma", "Focus", "Vector", "Grid",
    "Tone", "Spark", "Mask", "Detail", "Lumen", "Frame",
    "Lens", "Rim", "Sync", "Pulse", "Key", "Iris",
    "Edge", "Matte", "Flux", "Cut", "Lock", "Style", "Lab", "Snap",
]

AGENT_COLORS = [
    (230, 46, 53), (0, 212, 255), (124, 58, 237), (16, 185, 129),
    (255, 107, 0), (236, 72, 153), (37, 99, 235), (245, 158, 11),
    (20, 184, 166), (244, 63, 94), (139, 92, 246), (6, 182, 212),
]

ACT_GATES = {
    "boot": 0.0,
    "pixel": 1.4,
    "vector": 4.6,
    "waveA": 8.0,
    "waveB": 10.4,
    "waveC": 13.0,
    "grade": 15.2,
}

HOTSPOTS = {
    "arrow": (5.0, 3.5),
    "pen": (3.0, 3.0),
    "pen-add": (3.0, 3.0),
    "cross": (12.0, 12.0),
    "ibeam": (12.0, 12.0),
    "ew": (12.0, 12.0),
    "ns": (12.0, 12.0),
    "eyedropper": (4.0, 21.0),
}


# ---------------------------------------------------------------------------
# Deterministic Park-Miller PRNG & Math Helpers
# ---------------------------------------------------------------------------

class ParkMillerRNG:
    def __init__(self, seed: int = 20260401) -> None:
        self.reset(seed)

    def reset(self, seed: int = 20260401) -> None:
        s = abs(int(seed or 20260401)) % 2147483646
        self.state = s if s > 0 else 20260401

    def random(self) -> float:
        self.state = (self.state * 16807) % 2147483647
        return (self.state - 1) / 2147483646.0

    def rand(self, a: float, b: float) -> float:
        return a + self.random() * (b - a)


def clamp(v: float, a: float, b: float) -> float:
    return a if v < a else (b if v > b else v)


def ease_out(t: float) -> float:
    u = 1.0 - clamp(t, 0.0, 1.0)
    return 1.0 - u * u * u


def ease_out_back(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    c1 = 1.70158
    c3 = c1 + 1.0
    u = t - 1.0
    return 1.0 + c3 * (u * u * u) + c1 * (u * u)


def ease_in_out(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    if t < 0.5:
        return 4.0 * t * t * t
    u = -2.0 * t + 2.0
    return 1.0 - (u * u * u) / 2.0


def rgb_to_hex(r: float, g: float, b: float) -> str:
    ri = int(clamp(round(r), 0, 255))
    gi = int(clamp(round(g), 0, 255))
    bi = int(clamp(round(b), 0, 255))
    return f"#{ri:02X}{gi:02X}{bi:02X}"


# ---------------------------------------------------------------------------
# Photo Analysis: Theme, Saliency, Tracking Nodes, Palette, Contours, Quadtree
# ---------------------------------------------------------------------------

def build_jagged_border_points(segs_per_side: int = 42) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    seed = 1337

    def next_r() -> float:
        nonlocal seed
        seed = (seed * 16807) % 2147483647
        return (seed - 1) / 2147483646.0

    def jitter() -> float:
        return (next_r() - 0.5) * 0.017

    inv = 1.0 / segs_per_side
    half = 0.5 * inv

    for i in range(segs_per_side):
        t = i * inv
        j = 0.0 if (i == 0 or i == segs_per_side - 1) else jitter()
        pts.append((t, j))
        pts.append((t + half, j))
    for i in range(segs_per_side):
        t = i * inv
        j = 0.0 if (i == 0 or i == segs_per_side - 1) else jitter()
        pts.append((1.0 + j, t))
        pts.append((1.0 + j, t + half))
    for i in range(segs_per_side):
        t = 1.0 - i * inv
        j = 0.0 if (i == 0 or i == segs_per_side - 1) else jitter()
        pts.append((t, 1.0 + j))
        pts.append((t - half, 1.0 + j))
    for i in range(segs_per_side):
        t = 1.0 - i * inv
        j = 0.0 if (i == 0 or i == segs_per_side - 1) else jitter()
        pts.append((j, t))
        pts.append((j, t - half))
    return pts


def simplify_polyline(pts: list[tuple[int, int]], eps: float) -> list[tuple[int, int]]:
    if len(pts) <= 2:
        return pts
    x0, y0 = pts[0]
    x1, y1 = pts[-1]
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy) or 1.0
    cross = x1 * y0 - y1 * x0
    max_d = 0.0
    idx = 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        d = abs(dy * px - dx * py + cross) / length
        if d > max_d:
            max_d = d
            idx = i
    if max_d > eps:
        left = simplify_polyline(pts[: idx + 1], eps)
        right = simplify_polyline(pts[idx:], eps)
        return left[:-1] + right
    return [pts[0], pts[-1]]


def extract_contours(
    grad: np.ndarray, sal: np.ndarray, aw: int, ah: int, max_paths: int
) -> list[dict[str, Any]]:
    visited = np.zeros((ah, aw), dtype=np.uint8)
    scores = grad * (0.62 + sal * 0.98)
    inner = scores[2 : ah - 2, 2 : aw - 2]
    ys, xs = np.where(inner > 0.15)
    ys = ys + 2
    xs = xs + 2
    cand_scores = scores[ys, xs]
    order = np.argsort(-cand_scores)

    dirs = [(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]
    raw_paths: list[dict[str, Any]] = []
    limit_raw = int(max_paths * 2.5)

    def trace_dir(sx: int, sy: int, init_dx: int, init_dy: int) -> list[tuple[int, int]]:
        pts: list[tuple[int, int]] = []
        cx, cy = sx, sy
        ldx, ldy = init_dx, init_dy
        for _ in range(56):
            best_x = -1
            best_y = -1
            best_sc = 0.085
            l_norm = math.hypot(ldx, ldy)
            for dx, dy in dirs:
                nx, ny = cx + dx, cy + dy
                if nx < 2 or nx >= aw - 2 or ny < 2 or ny >= ah - 2:
                    continue
                if visited[ny, nx]:
                    continue
                if l_norm == 0.0:
                    dot = 1.0
                else:
                    dot = (dx * ldx + dy * ldy) / (math.hypot(dx, dy) * l_norm)
                if dot < -0.1:
                    continue
                sc = float(grad[ny, nx]) * (0.65 + float(sal[ny, nx]) * 0.65) * (0.7 + 0.3 * dot)
                if sc > best_sc:
                    best_sc = sc
                    best_x = nx
                    best_y = ny
            if best_x < 0:
                break
            visited[best_y, best_x] = 1
            ldx = best_x - cx
            ldy = best_y - cy
            cx, cy = best_x, best_y
            pts.append((cx, cy))
        return pts

    for idx in order:
        if len(raw_paths) >= limit_raw:
            break
        sx = int(xs[idx])
        sy = int(ys[idx])
        if visited[sy, sx]:
            continue
        visited[sy, sx] = 1
        fwd = trace_dir(sx, sy, 0, 0)
        bwd = trace_dir(sx, sy, -(fwd[0][0] - sx) if fwd else 0, -(fwd[0][1] - sy) if fwd else 0)
        full = list(reversed(bwd)) + [(sx, sy)] + fwd
        for px, py in full:
            y0 = max(0, py - 2)
            y1 = min(ah, py + 3)
            x0 = max(0, px - 2)
            x1 = min(aw, px + 3)
            visited[y0:y1, x0:x1] = 1
        if len(full) >= 9:
            simp = simplify_polyline(full, 2.0)
            if len(simp) >= 3:
                step = max(1, math.ceil(len(simp) / 9))
                trimmed = [p for i, p in enumerate(simp) if (i % step == 0 or i == len(simp) - 1)]
                avg_sal = sum(float(sal[p[1], p[0]]) for p in trimmed) / len(trimmed)
                raw_paths.append(
                    {
                        "pts": [(p[0] / float(aw), p[1] / float(ah)) for p in trimmed],
                        "priority": avg_sal * len(trimmed),
                    }
                )
    raw_paths.sort(key=lambda item: -item["priority"])
    return raw_paths[:max_paths]


def analyze_photo(
    src_img: Image.Image,
    density: str,
    focal_override: dict[str, float] | None,
    prng: ParkMillerRNG,
) -> dict[str, Any]:
    iw, ih = src_img.size
    max_dim = 220
    scale = min(1.0, max_dim / float(max(iw, ih)))
    aw = max(48, int(round(iw * scale)))
    ah = max(48, int(round(ih * scale)))

    small = src_img.convert("RGB").resize((aw, ah), Image.Resampling.BILINEAR)
    rgb = np.asarray(small, dtype=np.float32)  # (ah, aw, 3)

    # Border average color
    border_pixels = np.concatenate(
        [rgb[0, :, :], rgb[ah - 1, :, :], rgb[1 : ah - 1, 0, :], rgb[1 : ah - 1, aw - 1, :]],
        axis=0,
    )
    br, bg, bb = border_pixels.mean(axis=0)
    avg_r, avg_g, avg_b = rgb.mean(axis=(0, 1))
    auto_theme = "lilac" if (avg_r > avg_b + 14.0) else ("lemon" if (avg_b > avg_r + 8.0) else "mint")

    lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]

    # Sobel gradient magnitude
    grad = np.zeros((ah, aw), dtype=np.float32)
    gx = (
        -lum[:-2, :-2] + lum[:-2, 2:]
        - 2.0 * lum[1:-1, :-2] + 2.0 * lum[1:-1, 2:]
        - lum[2:, :-2] + lum[2:, 2:]
    )
    gy = (
        -lum[:-2, :-2] - 2.0 * lum[:-2, 1:-1] - lum[:-2, 2:]
        + lum[2:, :-2] + 2.0 * lum[2:, 1:-1] + lum[2:, 2:]
    )
    grad[1:-1, 1:-1] = np.hypot(gx, gy)
    norm_grad = max(1.0, float(np.percentile(grad[1:-1, 1:-1], 98.0)))
    grad = np.clip(grad / norm_grad, 0.0, 1.0)

    # Saliency map (gradient + skin/warm chroma + foreground contrast + center prior)
    r = rgb[:, :, 0]
    g = rgb[:, :, 1]
    b = rgb[:, :, 2]
    cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b
    dcb = (cb - 102.0) / 24.0
    dcr = (cr - 152.0) / 20.0
    warm_mask = np.where((r > 55.0) & (r > g * 0.9), 1.0, 0.25)
    warm_weight = np.exp(-0.5 * (dcb * dcb + dcr * dcr)) * warm_mask
    fg = np.sqrt((r - br) ** 2 + (g - bg) ** 2 + (b - bb) ** 2) / 442.0

    ny_grid = (np.arange(ah, dtype=np.float32) / float(ah))[:, None]
    nx_grid = (np.arange(aw, dtype=np.float32) / float(aw))[None, :]
    px_prior = (nx_grid - 0.5) / 0.34
    py_prior = (ny_grid - 0.40) / 0.34
    prior = np.exp(-0.5 * (px_prior * px_prior + py_prior * py_prior))
    sal_raw = (grad * 0.52 + warm_weight * 0.42 + fg * 0.36) * (0.45 + 0.75 * prior)

    # Separable box blur (radius = 5)
    rad = 5
    tmp = np.zeros_like(sal_raw)
    for x in range(aw):
        x0 = max(0, x - rad)
        x1 = min(aw, x + rad + 1)
        tmp[:, x] = sal_raw[:, x0:x1].mean(axis=1)
    sal = np.zeros_like(sal_raw)
    for y in range(ah):
        y0 = max(0, y - rad)
        y1 = min(ah, y + rad + 1)
        sal[y, :] = tmp[y0:y1, :].mean(axis=0)

    iy0 = int(ah * 0.14)
    iy1 = max(iy0 + 1, int(ah * 0.82))
    ix0 = int(aw * 0.16)
    ix1 = max(ix0 + 1, int(aw * 0.84))
    sub_sal = sal[iy0:iy1, ix0:ix1]
    peak_flat = int(np.argmax(sub_sal))
    peak_y = iy0 + peak_flat // (ix1 - ix0)
    peak_x = ix0 + peak_flat % (ix1 - ix0)
    max_sal = max(0.001, float(sal[peak_y, peak_x]))
    sal = np.clip(sal / max_sal, 0.0, 1.0)

    if focal_override:
        focal = {
            "nx": clamp(float(focal_override["nx"]), 0.12, 0.88),
            "ny": clamp(float(focal_override["ny"]), 0.12, 0.88),
        }
        d2 = (nx_grid - focal["nx"]) ** 2 + (ny_grid - focal["ny"]) ** 2
        sal = np.clip(sal * 0.65 + np.exp(-d2 / 0.05) * 0.75, 0.0, 1.0)
    else:
        focal = {"nx": peak_x / float(aw), "ny": peak_y / float(ah)}

    # 6 distinct Tracking Constellation Nodes
    track_nodes: list[dict[str, Any]] = [{"nx": focal["nx"], "ny": focal["ny"], "label": "FOCUS · 01"}]
    node_labels = ["DETAIL · 02", "LIGHT · +0.4", "TONE · SYNC", "EDGE · LOCK", "HIGHLIGHT"]
    pool: list[tuple[float, float, float]] = []
    for y in range(int(round(ah * 0.14)), int(ah * 0.86), 8):
        for x in range(int(round(aw * 0.14)), int(aw * 0.86), 8):
            sc = float(sal[y, x]) * 0.65 + float(grad[y, x]) * 0.55
            pool.append((sc, x / float(aw), y / float(ah)))
    pool.sort(key=lambda it: -it[0])
    for _, cnx, cny in pool:
        if len(track_nodes) >= 6:
            break
        if all(math.hypot(n["nx"] - cnx, n["ny"] - cny) > 0.17 for n in track_nodes):
            lbl = node_labels[len(track_nodes) - 1] if len(track_nodes) - 1 < len(node_labels) else f"NODE · 0{len(track_nodes) + 1}"
            track_nodes.append({"nx": cnx, "ny": cny, "label": lbl})

    # 2 distinct Macro Zoom Callout targets
    lower_node = next((n for n in track_nodes[1:] if n["ny"] > focal["ny"] + 0.14), None)
    if lower_node is None and len(track_nodes) > 1:
        lower_node = track_nodes[1]
    zoom_targets = [
        {"nx": focal["nx"], "ny": focal["ny"], "tag": "ZOOM · 2.4× · CORE", "corner": "tl"},
        {
            "nx": lower_node["nx"] if lower_node else clamp(focal["nx"] + 0.08, 0.22, 0.78),
            "ny": lower_node["ny"] if lower_node else clamp(focal["ny"] + 0.26, 0.45, 0.80),
            "tag": "DETAIL · 2.2× · SPEC",
            "corner": "br",
        },
    ]

    # Dominant 5-Color Palette via K-Means++
    flat_rgb = rgb.reshape(-1, 3)
    n_pix = flat_rgb.shape[0]
    stride = max(1, n_pix // 900)
    idx_s = np.arange(0, n_pix, stride)
    s_rgb = flat_rgb[idx_s]
    s_nx = (idx_s % aw) / float(aw)
    s_ny = (idx_s // aw) / float(ah)

    chroma = s_rgb.max(axis=1) - s_rgb.min(axis=1)
    centers = [s_rgb[int(np.argmax(chroma))].copy()]
    while len(centers) < 5:
        c_arr = np.stack(centers, axis=0)
        d2_mat = ((s_rgb[:, None, :] - c_arr[None, :, :]) ** 2).sum(axis=2)
        min_d2 = d2_mat.min(axis=1)
        centers.append(s_rgb[int(np.argmax(min_d2))].copy())
    c_arr = np.stack(centers, axis=0)
    for _ in range(6):
        d2_mat = ((s_rgb[:, None, :] - c_arr[None, :, :]) ** 2).sum(axis=2)
        labels = np.argmin(d2_mat, axis=1)
        for j in range(5):
            mask_j = labels == j
            if np.any(mask_j):
                c_arr[j] = s_rgb[mask_j].mean(axis=0)

    palette: list[dict[str, Any]] = []
    for j in range(5):
        c = c_arr[j]
        d2_j = ((s_rgb - c[None, :]) ** 2).sum(axis=1)
        best_i = int(np.argmin(d2_j))
        l_val = 0.2126 * float(c[0]) + 0.7152 * float(c[1]) + 0.0722 * float(c[2])
        palette.append(
            {
                "rgb": (int(round(c[0])), int(round(c[1])), int(round(c[2]))),
                "hex": rgb_to_hex(float(c[0]), float(c[1]), float(c[2])),
                "lum": l_val,
                "nx": float(s_nx[best_i]),
                "ny": float(s_ny[best_i]),
            }
        )
    palette.sort(key=lambda item: item["lum"])

    def cell_stats(x0: float, y0: float, w: float, h: float) -> dict[str, Any]:
        c_x0 = int(clamp(math.floor(x0 * aw), 0, aw - 1))
        c_y0 = int(clamp(math.floor(y0 * ah), 0, ah - 1))
        c_x1 = int(clamp(math.ceil((x0 + w) * aw), c_x0 + 1, aw))
        c_y1 = int(clamp(math.ceil((y0 + h) * ah), c_y0 + 1, ah))
        step = 2 if (c_x1 - c_x0) * (c_y1 - c_y0) > 400 else 1
        patch = rgb[c_y0:c_y1:step, c_x0:c_x1:step, :]
        mr = float(patch[:, :, 0].mean())
        mg = float(patch[:, :, 1].mean())
        mb = float(patch[:, :, 2].mean())
        std = float(math.sqrt(max(0.0, float(patch.var(axis=(0, 1)).mean()))))
        edge = float(grad[c_y0:c_y1:step, c_x0:c_x1:step].mean())
        saliency = float(sal[c_y0:c_y1:step, c_x0:c_x1:step].mean())
        return {
            "rgb": (int(round(mr)), int(round(mg)), int(round(mb))),
            "hex": rgb_to_hex(mr, mg, mb),
            "std": std,
            "edge": edge,
            "saliency": saliency,
        }

    # Act 2 Pixel Matrix
    img_aspect = iw / float(ih)
    cols = 6 if img_aspect < 0.88 else (8 if img_aspect > 1.15 else 7)
    rows = 8 if img_aspect < 0.88 else (6 if img_aspect > 1.15 else 7)
    pixel_grid: list[dict[str, Any]] = []
    for gy in range(rows):
        for gx in range(cols):
            nx, ny = gx / float(cols), gy / float(rows)
            nw, nh = 1.0 / float(cols), 1.0 / float(rows)
            st = cell_stats(nx, ny, nw, nh)
            wave = (gx / float(cols)) * 0.45 + (gy / float(rows)) * 0.55 + prng.rand(-0.04, 0.04)
            pixel_grid.append({"nx": nx, "ny": ny, "nw": nw, "nh": nh, "gx": gx, "gy": gy, "wave": wave, **st})
    pixel_grid.sort(key=lambda item: item["wave"])

    # Act 3 Pen-Tool Vector Contours
    contour_count = 16 if density == "fast" else (28 if density == "cinema" else 22)
    contours = extract_contours(grad, sal, aw, ah, contour_count)

    # Act 4 Adaptive Quadtree
    q_cfg = {
        "fast": {"maxDepth": 5, "minFrac": 0.052, "varThresh": 24.0, "maxLeaves": 185},
        "balanced": {"maxDepth": 6, "minFrac": 0.036, "varThresh": 19.0, "maxLeaves": 265},
        "cinema": {"maxDepth": 6, "minFrac": 0.028, "varThresh": 15.0, "maxLeaves": 345},
    }.get(density, {"maxDepth": 6, "minFrac": 0.036, "varThresh": 19.0, "maxLeaves": 265})

    root_st = cell_stats(0.0, 0.0, 1.0, 1.0)
    leaves: list[dict[str, Any]] = [{"nx": 0.0, "ny": 0.0, "nw": 1.0, "nh": 1.0, "depth": 0, **root_st}]

    def split_score(node: dict[str, Any]) -> float:
        if node["depth"] >= q_cfg["maxDepth"] or min(node["nw"], node["nh"]) < q_cfg["minFrac"]:
            return -1.0
        if node["depth"] < 2:
            return 10000.0 - node["depth"] * 100.0
        dist_f = math.hypot(node["nx"] + node["nw"] * 0.5 - focal["nx"], node["ny"] + node["nh"] * 0.5 - focal["ny"])
        focal_boost = 1.0 + math.exp(-dist_f * dist_f / 0.085) * 1.5
        sc = (
            (node["std"] + node["edge"] * 95.0)
            * (0.7 + node["saliency"] * 1.1)
            * focal_boost
            * ((node["nw"] * node["nh"]) ** 0.22)
        )
        return sc if sc > q_cfg["varThresh"] * 0.35 else -1.0

    while len(leaves) < q_cfg["maxLeaves"]:
        best_idx = -1
        best_sc = -1.0
        for i, node in enumerate(leaves):
            sc = split_score(node)
            if sc > best_sc:
                best_sc = sc
                best_idx = i
        if best_idx < 0:
            break
        node = leaves.pop(best_idx)
        hw = node["nw"] * 0.5
        hh = node["nh"] * 0.5
        nd = node["depth"] + 1
        for ox, oy in ((0.0, 0.0), (hw, 0.0), (0.0, hh), (hw, hh)):
            st = cell_stats(node["nx"] + ox, node["ny"] + oy, hw, hh)
            leaves.append({"nx": node["nx"] + ox, "ny": node["ny"] + oy, "nw": hw, "nh": hh, "depth": nd, **st})

    detail_cells: list[dict[str, Any]] = []
    for leaf in leaves:
        dist = math.hypot(leaf["nx"] + leaf["nw"] * 0.5 - focal["nx"], leaf["ny"] + leaf["nh"] * 0.5 - focal["ny"])
        leaf["dist"] = dist
        leaf["isFocus"] = (dist < 0.23) or (leaf["saliency"] > 0.6)
        leaf["order"] = (1.0 - dist) * 1.2 + leaf["depth"] * 0.26 + leaf["saliency"] * 0.55 + prng.rand(-0.07, 0.07)
        detail_cells.append(leaf)
    detail_cells.sort(key=lambda item: item["order"])

    return {
        "iw": iw,
        "ih": ih,
        "aspect": img_aspect,
        "autoTheme": auto_theme,
        "focal": focal,
        "trackNodes": track_nodes,
        "zoomTargets": zoom_targets,
        "palette": palette,
        "pixelGrid": pixel_grid,
        "contours": contours,
        "detailCells": detail_cells,
        "jagged": build_jagged_border_points(42),
    }


# ---------------------------------------------------------------------------
# Fast Anti-Aliased Drawing & Sprite Compositing Helpers
# ---------------------------------------------------------------------------

def _blend_rgba_onto_rgb(dst: np.ndarray, src_rgba: np.ndarray, x: int, y: int, alpha_mul: float = 1.0) -> None:
    if alpha_mul <= 0.005:
        return
    dh, dw, _ = dst.shape
    sh, sw, _ = src_rgba.shape
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(dw, x + sw)
    y1 = min(dh, y + sh)
    if x0 >= x1 or y0 >= y1:
        return
    sx0 = x0 - x
    sy0 = y0 - y
    sx1 = sx0 + (x1 - x0)
    sy1 = sy0 + (y1 - y0)

    patch = src_rgba[sy0:sy1, sx0:sx1]
    a16 = patch[:, :, 3:4].astype(np.uint16)
    if alpha_mul < 0.995:
        a16 = (a16 * int(round(alpha_mul * 256.0))) >> 8
    inv = 255 - a16
    bg = dst[y0:y1, x0:x1].astype(np.uint16)
    fg = patch[:, :, :3].astype(np.uint16)
    dst[y0:y1, x0:x1] = ((fg * a16 + bg * inv + 127) // 255).astype(np.uint8)


def _draw_line_aa(
    img: np.ndarray,
    p0: tuple[float, float],
    p1: tuple[float, float],
    color: tuple[int, int, int],
    thickness: float = 1.0,
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01:
        return
    h, w, _ = img.shape
    x0, y0 = int(round(p0[0])), int(round(p0[1]))
    x1, y1 = int(round(p1[0])), int(round(p1[1]))
    th = max(1, int(round(thickness)))
    if HAS_CV2:
        if alpha >= 0.99:
            cv2.line(img, (x0, y0), (x1, y1), color, th, cv2.LINE_AA)
        else:
            pad = th + 4
            rx0 = max(0, min(x0, x1) - pad)
            ry0 = max(0, min(y0, y1) - pad)
            rx1 = min(w, max(x0, x1) + pad + 1)
            ry1 = min(h, max(y0, y1) + pad + 1)
            if rx0 >= rx1 or ry0 >= ry1:
                return
            roi = img[ry0:ry1, rx0:rx1]
            over = roi.copy()
            cv2.line(over, (x0 - rx0, y0 - ry0), (x1 - rx0, y1 - ry0), color, th, cv2.LINE_AA)
            cv2.addWeighted(over, float(alpha), roi, 1.0 - float(alpha), 0.0, roi)
    else:
        pil = Image.fromarray(img, mode="RGB")
        draw = ImageDraw.Draw(pil, "RGBA")
        draw.line([(x0, y0), (x1, y1)], fill=(color[0], color[1], color[2], int(255 * alpha)), width=th)
        img[:, :, :] = np.asarray(pil)


def _draw_rect_alpha(
    img: np.ndarray,
    x: int,
    y: int,
    w: int,
    h: int,
    color: tuple[int, int, int],
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01 or w <= 0 or h <= 0:
        return
    dh, dw, _ = img.shape
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(dw, x + w)
    y1 = min(dh, y + h)
    if x0 >= x1 or y0 >= y1:
        return
    if alpha >= 0.995:
        img[y0:y1, x0:x1] = color
    else:
        roi = img[y0:y1, x0:x1].astype(np.float32)
        c = np.array(color, dtype=np.float32)
        img[y0:y1, x0:x1] = np.clip(c * alpha + roi * (1.0 - alpha), 0.0, 255.0).astype(np.uint8)


def _draw_rect_stroke(
    img: np.ndarray,
    x: int,
    y: int,
    w: int,
    h: int,
    color: tuple[int, int, int],
    thickness: int = 2,
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01 or w <= 0 or h <= 0:
        return
    t = max(1, thickness)
    _draw_rect_alpha(img, x, y, w, t, color, alpha)
    _draw_rect_alpha(img, x, y + h - t, w, t, color, alpha)
    _draw_rect_alpha(img, x, y + t, t, max(0, h - 2 * t), color, alpha)
    _draw_rect_alpha(img, x + w - t, y + t, t, max(0, h - 2 * t), color, alpha)


def _draw_circle_aa(
    img: np.ndarray,
    cx: float,
    cy: float,
    radius: float,
    fill: tuple[int, int, int] | None,
    stroke: tuple[int, int, int] | None = None,
    stroke_w: float = 2.0,
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01 or radius <= 0.2:
        return
    ih, iw, _ = img.shape
    ix, iy = int(round(cx)), int(round(cy))
    ir = max(1, int(round(radius)))
    sw = max(1, int(round(stroke_w)))
    if HAS_CV2:
        if alpha >= 0.99:
            if fill is not None:
                cv2.circle(img, (ix, iy), ir, fill, -1, cv2.LINE_AA)
            if stroke is not None:
                cv2.circle(img, (ix, iy), ir, stroke, sw, cv2.LINE_AA)
        else:
            pad = ir + sw + 4
            x0, y0 = max(0, ix - pad), max(0, iy - pad)
            x1, y1 = min(iw, ix + pad + 1), min(ih, iy + pad + 1)
            if x0 >= x1 or y0 >= y1:
                return
            roi = img[y0:y1, x0:x1]
            over = roi.copy()
            if fill is not None:
                cv2.circle(over, (ix - x0, iy - y0), ir, fill, -1, cv2.LINE_AA)
            if stroke is not None:
                cv2.circle(over, (ix - x0, iy - y0), ir, stroke, sw, cv2.LINE_AA)
            cv2.addWeighted(over, float(alpha), roi, 1.0 - float(alpha), 0.0, roi)
    else:
        pil = Image.fromarray(img, mode="RGB")
        draw = ImageDraw.Draw(pil, "RGBA")
        box = [ix - ir, iy - ir, ix + ir, iy + ir]
        if fill is not None:
            draw.ellipse(box, fill=(fill[0], fill[1], fill[2], int(255 * alpha)))
        if stroke is not None:
            draw.ellipse(box, outline=(stroke[0], stroke[1], stroke[2], int(255 * alpha)), width=sw)
        img[:, :, :] = np.asarray(pil)


def _draw_polyline_aa(
    img: np.ndarray,
    pts: list[tuple[float, float]],
    color: tuple[int, int, int],
    thickness: float = 2.0,
    alpha: float = 1.0,
    closed: bool = False,
) -> None:
    if alpha <= 0.01 or len(pts) < 2:
        return
    th = max(1, int(round(thickness)))
    if HAS_CV2:
        arr = np.array([[int(round(px)), int(round(py))] for px, py in pts], dtype=np.int32).reshape((-1, 1, 2))
        if alpha >= 0.99:
            cv2.polylines(img, [arr], closed, color, th, cv2.LINE_AA)
        else:
            ih, iw, _ = img.shape
            xs = arr[:, 0, 0]
            ys = arr[:, 0, 1]
            pad = th + 4
            x0, y0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
            x1, y1 = min(iw, int(xs.max()) + pad + 1), min(ih, int(ys.max()) + pad + 1)
            if x0 >= x1 or y0 >= y1:
                return
            roi = img[y0:y1, x0:x1]
            over = roi.copy()
            shifted = arr.copy()
            shifted[:, 0, 0] -= x0
            shifted[:, 0, 1] -= y0
            cv2.polylines(over, [shifted], closed, color, th, cv2.LINE_AA)
            cv2.addWeighted(over, float(alpha), roi, 1.0 - float(alpha), 0.0, roi)
    else:
        pil = Image.fromarray(img, mode="RGB")
        draw = ImageDraw.Draw(pil, "RGBA")
        seq = [(int(round(px)), int(round(py))) for px, py in pts]
        if closed:
            seq.append(seq[0])
        draw.line(seq, fill=(color[0], color[1], color[2], int(255 * alpha)), width=th)
        img[:, :, :] = np.asarray(pil)


def _draw_dashed_line_aa(
    img: np.ndarray,
    p0: tuple[float, float],
    p1: tuple[float, float],
    color: tuple[int, int, int],
    thickness: float = 1.5,
    alpha: float = 1.0,
    dash: float = 5.0,
    gap: float = 5.0,
) -> None:
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    dist = math.hypot(dx, dy)
    if dist < 1.0:
        return
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    step = dash + gap
    while pos < dist:
        e = min(dist, pos + dash)
        _draw_line_aa(img, (p0[0] + ux * pos, p0[1] + uy * pos), (p0[0] + ux * e, p0[1] + uy * e), color, thickness, alpha)
        pos += step


# ---------------------------------------------------------------------------
# Font & Cached Stamp Manager (Zero External Fonts)
# ---------------------------------------------------------------------------

class StampCache:
    def __init__(self, fonts_dir: Path) -> None:
        self.fonts_dir = fonts_dir
        self.mono_path = fonts_dir / "JetBrainsMono-Bold.ttf"
        self.sans_path = fonts_dir / "SpaceGrotesk-Bold.ttf"
        self.cjk_path = self._find_system_cjk_font()
        self._fonts: dict[tuple[str, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
        self._pills: dict[tuple[Any, ...], np.ndarray] = {}
        self._texts: dict[tuple[Any, ...], np.ndarray] = {}
        self._cursors: dict[tuple[Any, ...], tuple[np.ndarray, float, float]] = {}

    @staticmethod
    def _find_system_cjk_font() -> Path | None:
        candidates = [
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
            "C:/Windows/Fonts/msyhbd.ttc",
            "C:/Windows/Fonts/simhei.ttf",
        ]
        for p in candidates:
            if Path(p).is_file():
                return Path(p)
        return None

    def font(self, family: str, size_px: int, has_cjk: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        key = ("cjk" if has_cjk and self.cjk_path else family, size_px)
        if key in self._fonts:
            return self._fonts[key]
        path: Path | None = None
        if key[0] == "cjk" and self.cjk_path:
            path = self.cjk_path
        elif family == "mono" and self.mono_path.is_file():
            path = self.mono_path
        elif self.sans_path.is_file():
            path = self.sans_path
        elif self.mono_path.is_file():
            path = self.mono_path
        try:
            f = ImageFont.truetype(str(path), size=size_px) if path else ImageFont.load_default()
        except Exception:
            f = ImageFont.load_default()
        self._fonts[key] = f
        return f

    @staticmethod
    def _has_cjk(text: str) -> bool:
        return any(ord(ch) > 127 and ("\u4e00" <= ch <= "\u9fff" or "\u3000" <= ch <= "\u303f") for ch in text)

    def render_pill(
        self,
        text: str,
        bg_rgba: tuple[int, int, int, int],
        fg_rgb: tuple[int, int, int],
        font_family: str,
        font_px: int,
        pad_x: int,
        height_px: int,
        radius_px: int,
        shadow: bool = False,
    ) -> np.ndarray:
        key = (text, bg_rgba, fg_rgb, font_family, font_px, pad_x, height_px, radius_px, shadow)
        if key in self._pills:
            return self._pills[key]
        f = self.font(font_family, font_px, self._has_cjk(text))
        dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        bbox = dummy.textbbox((0, 0), text, font=f)
        tw = max(1, bbox[2] - bbox[0])
        th = max(1, bbox[3] - bbox[1])
        w = tw + pad_x * 2
        h = max(height_px, th + 6)
        pad = 6 if shadow else 0
        im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        if shadow:
            sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
            sd = ImageDraw.Draw(sh)
            sd.rounded_rectangle([pad, pad + 2, pad + w - 1, pad + h + 1], radius=radius_px, fill=(0, 0, 0, 82))
            sh = sh.filter(ImageFilter.GaussianBlur(radius=3))
            im.alpha_composite(sh)
        draw = ImageDraw.Draw(im)
        draw.rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=radius_px, fill=bg_rgba)
        tx = pad + pad_x - bbox[0]
        ty = pad + (h - th) // 2 - bbox[1]
        draw.text((tx, ty), text, font=f, fill=(fg_rgb[0], fg_rgb[1], fg_rgb[2], 255))
        arr = np.asarray(im, dtype=np.uint8)
        if len(self._pills) < 400:
            self._pills[key] = arr
        return arr

    def render_text_stamp(
        self, text: str, fg_rgba: tuple[int, int, int, int], font_family: str, font_px: int
    ) -> np.ndarray:
        key = (text, fg_rgba, font_family, font_px)
        if key in self._texts:
            return self._texts[key]
        if not text:
            return np.zeros((1, 1, 4), dtype=np.uint8)
        f = self.font(font_family, font_px, self._has_cjk(text))
        dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        bbox = dummy.textbbox((0, 0), text, font=f)
        w = max(2, bbox[2] - bbox[0] + 6)
        h = max(2, bbox[3] - bbox[1] + 8)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)
        draw.text((2 - bbox[0], 2 - bbox[1]), text, font=f, fill=fg_rgba)
        arr = np.asarray(im, dtype=np.uint8)
        if len(self._texts) < 400:
            self._texts[key] = arr
        return arr

    def cursor_sprite(
        self, shape: str, color: tuple[int, int, int], sample_color: tuple[int, int, int] | None, dpr: float
    ) -> tuple[np.ndarray, float, float]:
        key = (shape, color, sample_color if shape == "eyedropper" else None, round(dpr, 2))
        if key in self._cursors:
            return self._cursors[key]

        # Draw at 4x supersample inside a 56x56 logical box (centered around origin + offset 16)
        ss = 4
        logical_box = 56
        off = 16.0
        s = dpr * ss
        sz = int(round(logical_box * s))
        im = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)

        def pt(x: float, y: float) -> tuple[float, float]:
            return ((x + off) * s, (y + off) * s)

        hx, hy = HOTSPOTS.get(shape, (5.0, 3.5))
        col_a = (color[0], color[1], color[2], 255)
        wht_a = (255, 255, 255, 255)

        if shape == "arrow":
            poly = [pt(4.7, 3.5), pt(20.8, 10.2), pt(13.5, 13.0), pt(10.5, 20.8)]
            # Drop shadow pass
            sh = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sh)
            sh_poly = [(px, py + 1.5 * s) for px, py in poly]
            sd.polygon(sh_poly, fill=(0, 0, 0, 88))
            sh = sh.filter(ImageFilter.GaussianBlur(radius=max(1.0, 2.2 * s * 0.5)))
            im.alpha_composite(sh)
            draw = ImageDraw.Draw(im)
            draw.polygon(poly, fill=col_a)
            draw.line(poly + [poly[0]], fill=wht_a, width=max(1, int(round(1.7 * s))), joint="curve")
        elif shape == "cross":
            w_out = max(1, int(round(3.8 * s)))
            w_in = max(1, int(round(1.65 * s)))
            draw.line([pt(12, 3.5), pt(12, 20.5)], fill=wht_a, width=w_out)
            draw.line([pt(3.5, 12), pt(20.5, 12)], fill=wht_a, width=w_out)
            draw.line([pt(12, 3.5), pt(12, 20.5)], fill=col_a, width=w_in)
            draw.line([pt(3.5, 12), pt(20.5, 12)], fill=col_a, width=w_in)
        elif shape in ("pen", "pen-add"):
            p_a = [pt(17.4, 10.6), pt(20.6, 13.8), pt(13.8, 20.6), pt(10.6, 17.4)]
            p_b = [pt(3.0, 3.0), pt(13.1, 6.3), pt(17.4, 10.6), pt(10.6, 17.4), pt(6.3, 13.1)]
            w_str = max(1, int(round(1.5 * s)))
            draw.polygon(p_a, fill=col_a)
            draw.line(p_a + [p_a[0]], fill=wht_a, width=w_str)
            draw.polygon(p_b, fill=col_a)
            draw.line(p_b + [p_b[0]], fill=wht_a, width=w_str)
            draw.line([pt(3.6, 3.6), pt(8.9, 8.9)], fill=wht_a, width=max(1, int(round(1.25 * s))))
            cx, cy = pt(10.2, 10.2)
            rr = 1.75 * s
            draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=wht_a, width=max(1, int(round(1.2 * s))))
            if shape == "pen-add":
                draw.line([pt(22.5, 19), pt(22.5, 26)], fill=wht_a, width=max(1, int(round(3.2 * s))))
                draw.line([pt(19, 22.5), pt(26, 22.5)], fill=wht_a, width=max(1, int(round(3.2 * s))))
                draw.line([pt(22.5, 19), pt(22.5, 26)], fill=(17, 17, 17, 255), width=max(1, int(round(1.3 * s))))
                draw.line([pt(19, 22.5), pt(26, 22.5)], fill=(17, 17, 17, 255), width=max(1, int(round(1.3 * s))))
        elif shape == "ibeam":
            w_out = max(1, int(round(3.6 * s)))
            w_in = max(1, int(round(1.5 * s)))
            for seg in ((pt(8.5, 4.5), pt(15.5, 4.5)), (pt(12, 4.5), pt(12, 19.5)), (pt(8.5, 19.5), pt(15.5, 19.5))):
                draw.line(seg, fill=wht_a, width=w_out)
            for seg in ((pt(8.5, 4.5), pt(15.5, 4.5)), (pt(12, 4.5), pt(12, 19.5)), (pt(8.5, 19.5), pt(15.5, 19.5))):
                draw.line(seg, fill=col_a, width=w_in)
        elif shape in ("ew", "ns"):
            pts_ew = [
                (2.5, 12), (7, 7.5), (7, 10.4), (17, 10.4), (17, 7.5),
                (21.5, 12), (17, 16.5), (17, 13.6), (7, 13.6), (7, 16.5),
            ]
            if shape == "ns":
                pts_ew = [(12 - (y - 12), 12 + (x - 12)) for x, y in pts_ew]
            poly = [pt(x, y) for x, y in pts_ew]
            draw.polygon(poly, fill=col_a)
            draw.line(poly + [poly[0]], fill=wht_a, width=max(1, int(round(1.5 * s))))
        elif shape == "eyedropper":
            sc = sample_color or WHITE
            tip = [pt(4, 21), pt(9, 12), pt(13, 16)]
            draw.polygon(tip, fill=(sc[0], sc[1], sc[2], 255))
            draw.line(tip + [tip[0]], fill=wht_a, width=max(1, int(round(1.5 * s))))
            draw.line([pt(11, 14), pt(18.5, 6.5)], fill=wht_a, width=max(1, int(round(5.0 * s))))
            draw.line([pt(11, 14), pt(18.5, 6.5)], fill=col_a, width=max(1, int(round(2.6 * s))))
            if sample_color:
                cx, cy = pt(4, 21)
                r1 = 14.0 * s
                r2 = 16.5 * s
                draw.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], outline=(sc[0], sc[1], sc[2], 255), width=max(1, int(round(4.5 * s))))
                draw.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline=wht_a, width=max(1, int(round(1.3 * s))))

        out_sz = int(round(logical_box * dpr))
        down = im.resize((out_sz, out_sz), Image.Resampling.LANCZOS)
        arr = np.asarray(down, dtype=np.uint8)
        hot_px_x = (hx + off) * dpr
        hot_px_y = (hy + off) * dpr
        res = (arr, hot_px_x, hot_px_y)
        if len(self._cursors) < 256:
            self._cursors[key] = res
        return res


# ---------------------------------------------------------------------------
# Main 6-Act Simulation & Frame Renderer
# ---------------------------------------------------------------------------

class GridPopRenderer:
    def __init__(
        self,
        src_img: Image.Image,
        vid_w: int,
        vid_h: int,
        cfg: dict[str, Any],
        fonts_dir: Path,
        file_name: str = "",
    ) -> None:
        self.src_img = src_img.convert("RGB")
        self.vid_w = int(vid_w)
        self.vid_h = int(vid_h)
        self.dpr = 2.0
        self.W = self.vid_w / self.dpr
        self.H = self.vid_h / self.dpr
        self.cfg = cfg
        self.file_name = file_name
        self.stamps = StampCache(fonts_dir)

        self.prng = ParkMillerRNG(int(cfg.get("seed", 20260401)))
        self.analysis = analyze_photo(self.src_img, cfg.get("density", "balanced"), cfg.get("focal_point"), self.prng)
        self.theme = self._resolve_theme()
        self.layout = self._compute_layout()

        # Pre-rendered background gradient & high-res photo array
        self.bg_gradient = self._build_bg_gradient()
        P = self.layout["photo"]
        self.pw_px = max(2, int(round(P["w"] * self.dpr)))
        self.ph_px = max(2, int(round(P["h"] * self.dpr)))
        self.px_px = int(round(P["x"] * self.dpr))
        self.py_px = int(round(P["y"] * self.dpr))
        self.photo_px = np.asarray(
            self.src_img.resize((self.pw_px, self.ph_px), Image.Resampling.LANCZOS), dtype=np.uint8
        )
        self.reveal_buf = np.zeros((self.ph_px, self.pw_px, 3), dtype=np.uint8)
        self.reveal_mask = np.zeros((self.ph_px, self.pw_px), dtype=bool)
        self.shadow_photo = self._build_drop_shadow(self.pw_px, self.ph_px, 30, 14, 0.30)

        # Precompute blended grid line color (avoids full-frame 6MB copy+addWeighted each frame)
        bg_mid = (
            (self.theme["bgA"][0] + self.theme["bgB"][0]) * 0.5,
            (self.theme["bgA"][1] + self.theme["bgB"][1]) * 0.5,
            (self.theme["bgA"][2] + self.theme["bgB"][2]) * 0.5,
        )
        gl_r, gl_g, gl_b, gl_a = self.theme["gridLine"]
        self.grid_col_blended = (
            int(round(gl_r * gl_a + bg_mid[0] * (1.0 - gl_a))),
            int(round(gl_g * gl_a + bg_mid[1] * (1.0 - gl_a))),
            int(round(gl_b * gl_a + bg_mid[2] * (1.0 - gl_a))),
        )

        # Precompute jagged stage geometry & static mask for amp==1.0 (used on ~850 frames)
        self.stage_margin = int(round(max(self.pw_px, self.ph_px) * 0.025)) + 6
        self.stage_sx0 = max(0, self.px_px - self.stage_margin)
        self.stage_sy0 = max(0, self.py_px - self.stage_margin)
        self.stage_sx1 = min(self.vid_w, self.px_px + self.pw_px + self.stage_margin)
        self.stage_sy1 = min(self.vid_h, self.py_px + self.ph_px + self.stage_margin)
        self.stage_ox = self.px_px - self.stage_sx0
        self.stage_oy = self.py_px - self.stage_sy0
        self.jagged_poly_1 = self._jagged_polygon_px(1.0)
        self.jagged_mask_1 = self._build_stage_mask(self.jagged_poly_1)
        self.swatch_stamps: list[np.ndarray] = []

        # Pre-render 2 zoomed card source patches
        self.zoom_crops: list[np.ndarray] = []

        self.start_run()

    def _build_stage_mask(self, poly_full: list[tuple[float, float]]) -> np.ndarray:
        sh = self.stage_sy1 - self.stage_sy0
        sw = self.stage_sx1 - self.stage_sx0
        poly_loc = np.array(
            [[int(round(px - self.stage_sx0)), int(round(py - self.stage_sy0))] for px, py in poly_full],
            dtype=np.int32,
        )
        mask = np.zeros((sh, sw), dtype=np.uint8)
        if HAS_CV2:
            cv2.fillPoly(mask, [poly_loc], 255)
        else:
            m_im = Image.new("L", (sw, sh), 0)
            ImageDraw.Draw(m_im).polygon([tuple(p) for p in poly_loc], fill=255)
            mask = np.asarray(m_im, dtype=np.uint8)
        return mask > 127

    def _resolve_theme(self) -> dict[str, Any]:
        if self.cfg.get("mode") == "pure":
            return GRID_THEMES["noir"]
        tk = self.cfg.get("theme", "auto")
        if tk == "auto":
            tk = self.analysis["autoTheme"]
        return GRID_THEMES.get(tk, GRID_THEMES["lilac"])

    def _build_bg_gradient(self) -> np.ndarray:
        a = np.array(self.theme["bgA"], dtype=np.float32)
        b = np.array(self.theme["bgB"], dtype=np.float32)
        u = np.linspace(0.0, 1.0, self.vid_w, dtype=np.float32)[None, :]
        v = np.linspace(0.0, 1.0, self.vid_h, dtype=np.float32)[:, None]
        # Diagonal linear gradient (0,0) -> (W,H)
        w2 = float(self.vid_w * self.vid_w)
        h2 = float(self.vid_h * self.vid_h)
        t = (u * w2 + v * h2) / max(1.0, w2 + h2)
        grad = a[None, None, :] * (1.0 - t[:, :, None]) + b[None, None, :] * t[:, :, None]
        return np.clip(grad, 0.0, 255.0).astype(np.uint8)

    @staticmethod
    def _build_drop_shadow(w_px: int, h_px: int, blur_logical: int, off_y_logical: int, opacity: float) -> tuple[np.ndarray, int]:
        blur_px = int(round(blur_logical * 1.4))
        pad = blur_px * 2
        off_y = int(round(off_y_logical * 2))
        im = Image.new("RGBA", (w_px + pad * 2, h_px + pad * 2 + off_y), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([pad, pad + off_y, pad + w_px, pad + off_y + h_px], fill=(10, 12, 22, int(255 * opacity)))
        im = im.filter(ImageFilter.GaussianBlur(radius=blur_px))
        return np.asarray(im, dtype=np.uint8), pad

    def _compute_layout(self) -> dict[str, Any]:
        W, H = self.W, self.H
        img_aspect = self.analysis["aspect"]
        mode = self.cfg.get("mode", "gridpop")
        is_gridpop = mode == "gridpop"
        is_polaroid = mode == "polaroid"

        pad_top = RULER + (82.0 if is_gridpop else (40.0 if is_polaroid else 28.0))
        pad_bottom = 76.0 + (78.0 if is_polaroid else 16.0)
        pad_side = RULER + max(36.0, min(82.0, W * 0.085))

        avail_w = max(160.0, W - pad_side * 2.0)
        avail_h = max(160.0, H - pad_top - pad_bottom)

        if avail_w / avail_h > img_aspect:
            ph = avail_h
            pw = ph * img_aspect
        else:
            pw = avail_w
            ph = pw / img_aspect

        px = round((W - pw) / 2.0)
        py = round(pad_top + (avail_h - ph) / 2.0)
        pw = round(pw)
        ph = round(ph)

        card_pad_x = round(max(15.0, pw * 0.044)) if is_polaroid else 0
        card_pad_top = round(max(15.0, pw * 0.044)) if is_polaroid else 0
        card_pad_bot = round(max(66.0, ph * 0.145)) if is_polaroid else 0

        card = {
            "x": float(px - card_pad_x),
            "y": float(py - card_pad_top),
            "w": float(pw + card_pad_x * 2),
            "h": float(ph + card_pad_top + card_pad_bot),
        }
        return {
            "photo": {"x": float(px), "y": float(py), "w": float(pw), "h": float(ph)},
            "card": card,
            "focalX": float(px) + self.analysis["focal"]["nx"] * float(pw),
            "focalY": float(py) + self.analysis["focal"]["ny"] * float(ph),
        }

    # ------------------------------------------------------------------ Simulation Init & Choreography

    def start_run(self) -> None:
        self.prng.reset(int(self.cfg.get("seed", 20260401)))
        self.time = 0.0
        self.started = True
        self.complete = False
        self.flocking = False
        self.end_time = 0.0
        self.next_id = 0
        self.cursors: list[dict[str, Any]] = []
        self.tasks: list[dict[str, Any]] = []
        self.done_count = 0
        self.wait_count = 0
        self.spawn_cooldown = 0.0
        self.sfx_flags = {"vector": False, "peak": False}

        self.rulers = {"want": 0, "t": 0.0, "lastNeed": -10.0}
        self.guides: list[dict[str, Any]] = []
        self.artboard: dict[str, Any] = {"vis": False, "draw": None, "styled": False}
        self.pixel_blocks: list[dict[str, Any]] = []
        self.contours: list[dict[str, Any]] = []
        self.tiles: list[dict[str, Any]] = []
        self.swatches: list[dict[str, Any]] = []
        self.texts: list[dict[str, Any]] = []
        self.zoom_cards: list[dict[str, Any]] = []
        self.outer_nodes: list[dict[str, Any]] = []
        self.vector_scan = {"active": False, "y": 0.0, "alpha": 0.0}
        self.track_alpha = 0.0
        self.grade_sweep = {"active": False, "progress": 0.0, "done": False}
        self.final_blend = 0.0
        self.phase_code = "01 // GRID LOCK"
        self.reveal_buf.fill(0)
        self.reveal_mask.fill(False)

        self._build_choreography()

        for i in range(20):
            left = (i % 2 == 0)
            cx = (-36.0 - self.prng.rand(0.0, 150.0)) if left else (self.W + 36.0 + self.prng.rand(0.0, 150.0))
            cy = self.prng.rand(0.08, 0.92) * self.H
            c = self._make_cursor(cx, cy, home=(i < 12))
            c["follow"] = True
            self.cursors.append(c)

        self.intro_hold = 0.42

    def _build_choreography(self) -> None:
        L = self.layout
        P = L["photo"]
        A = self.analysis
        mode = self.cfg.get("mode", "gridpop")
        tasks: list[dict[str, Any]] = []
        tid = 0

        def mk(phase: int, start_at: float, spec: dict[str, Any], deps: list[dict[str, Any]] | None = None) -> dict[str, Any]:
            nonlocal tid
            t = {"id": tid, "phase": phase, "startAt": start_at, "spec": spec, "deps": deps or [], "state": "wait", "doneAt": 0.0}
            tid += 1
            tasks.append(t)
            return t

        self.outer_nodes = [
            {"side": "top", "t": 0.42, "off": -22.0, "num": "01"},
            {"side": "top", "t": 0.86, "off": -22.0, "num": "02"},
            {"side": "right", "t": 0.22, "off": 22.0, "num": "07"},
            {"side": "right", "t": 0.56, "off": 22.0, "num": "14"},
            {"side": "left", "t": 0.44, "off": -22.0, "num": "04"},
            {"side": "left", "t": 0.78, "off": -22.0, "num": "11"},
        ]

        # ACT 1
        t_artboard = mk(1, 0.42, {"type": "artboard"}, [])
        g_v = {"axis": "x", "pos": L["focalX"], "cur": RULER, "op": 1.0, "flash": 0.0, "dragging": False, "vis": False}
        g_h = {"axis": "y", "pos": L["focalY"], "cur": RULER, "op": 1.0, "flash": 0.0, "dragging": False, "vis": False}
        self.guides = [g_v, g_h]
        mk(1, 0.78, {"type": "guide", "g": g_v}, [t_artboard])
        mk(1, 0.88, {"type": "guide", "g": g_h}, [t_artboard])

        # ACT 2
        self.pixel_blocks = []
        for idx, m in enumerate(A["pixelGrid"]):
            pb = {
                "nx": m["nx"], "ny": m["ny"], "nw": m["nw"], "nh": m["nh"],
                "x": P["x"] + m["nx"] * P["w"], "y": P["y"] + m["ny"] * P["h"],
                "w": m["nw"] * P["w"], "h": m["nh"] * P["h"],
                "rgb": m["rgb"], "hex": m["hex"], "gy": m["gy"],
                "vis": False, "draw": None, "styled": False, "popP": 0.0, "flash": 0.0, "done": False, "idx": idx,
            }
            self.pixel_blocks.append(pb)
        n_pb = max(1, len(self.pixel_blocks))
        for idx, pb in enumerate(self.pixel_blocks):
            mk(2, ACT_GATES["pixel"] + (idx / float(n_pb)) * 2.35, {"type": "pixel", "pb": pb}, [t_artboard])

        if mode != "pure":
            sw_size, sw_gap = 15.0, 7.0
            total_w = len(A["palette"]) * sw_size + max(0, len(A["palette"]) - 1) * sw_gap
            C = L["card"]
            start_x = (C["x"] + C["w"] - (C["w"] - P["w"]) * 0.5 - total_w) if mode == "polaroid" else (P["x"] + P["w"] - total_w)
            start_y = (P["y"] + P["h"] + 26.0) if mode == "polaroid" else (P["y"] + P["h"] + 30.0)
            self.swatches = []
            self.swatch_stamps = []
            sw_px = int(round(sw_size * self.dpr))
            sw_border = (20, 22, 29, 90) if self.theme["textDark"] else (255, 255, 255, 72)
            for idx, p in enumerate(A["palette"]):
                sw = {
                    "nx": p["nx"], "ny": p["ny"],
                    "x": start_x + idx * (sw_size + sw_gap), "y": start_y, "w": sw_size, "h": sw_size,
                    "rgb": p["rgb"], "hex": p["hex"],
                    "sampleX": P["x"] + p["nx"] * P["w"], "sampleY": P["y"] + p["ny"] * P["h"],
                    "vis": False, "styled": False, "done": False,
                }
                self.swatches.append(sw)
                sw_im = Image.new("RGBA", (sw_px, sw_px), (0, 0, 0, 0))
                sd = ImageDraw.Draw(sw_im)
                sd.rounded_rectangle([0, 0, sw_px - 1, sw_px - 1], radius=int(round(3.5 * self.dpr)), fill=(*p["rgb"], 255), outline=sw_border, width=max(1, int(round(1.0 * self.dpr))))
                self.swatch_stamps.append(np.asarray(sw_im, dtype=np.uint8))
                mk(2, ACT_GATES["pixel"] + 1.1 + idx * 0.28, {"type": "swatch", "sw": sw}, [t_artboard])

        # ACT 3
        self.contours = []
        for idx, c in enumerate(A["contours"]):
            pts = [(P["x"] + nx * P["w"], P["y"] + ny * P["h"]) for nx, ny in c["pts"]]
            ct = {
                "pts": pts,
                "color": RED if (idx % 3 == 0) else WHITE,
                "placed": 0, "edit": False, "done": False, "owner": None, "fade": 1.0,
            }
            self.contours.append(ct)
        n_ct = max(1, len(self.contours))
        for idx, ct in enumerate(self.contours):
            mk(3, ACT_GATES["vector"] + 0.15 + (idx / float(n_ct)) * 2.25, {"type": "contour", "ct": ct}, [t_artboard])

        # ACT 4
        self.tiles = []
        for cell in A["detailCells"]:
            tile = {
                "nx": cell["nx"], "ny": cell["ny"], "nw": cell["nw"], "nh": cell["nh"],
                "x": P["x"] + cell["nx"] * P["w"], "y": P["y"] + cell["ny"] * P["h"],
                "w": cell["nw"] * P["w"], "h": cell["nh"] * P["h"],
                "lx": cell["nx"] * P["w"], "ly": cell["ny"] * P["h"],
                "rgb": cell["rgb"], "depth": cell["depth"], "isFocus": cell["isFocus"],
                "vis": False, "draw": None, "styled": False, "revealP": 0.0, "flash": 0.0, "done": False, "committed": False,
            }
            self.tiles.append(tile)

        total_t = len(self.tiles)
        cut_a = int(total_t * 0.36)
        cut_b = int(total_t * 0.78)
        all_tile_tasks: list[dict[str, Any]] = []
        for idx, tile in enumerate(self.tiles):
            if idx < cut_a:
                t_task = mk(4, ACT_GATES["waveA"] + (idx / float(max(1, cut_a))) * 1.9, {"type": "tile", "tile": tile, "wave": "A"}, [t_artboard])
            elif idx < cut_b:
                t_task = mk(5, ACT_GATES["waveB"] + ((idx - cut_a) / float(max(1, cut_b - cut_a))) * 1.8, {"type": "tile", "tile": tile, "wave": "B"}, [t_artboard])
            else:
                t_task = mk(6, ACT_GATES["waveC"] + ((idx - cut_b) / float(max(1, total_t - cut_b))) * 1.55, {"type": "tile", "tile": tile, "wave": "C"}, [t_artboard])
            all_tile_tasks.append(t_task)

        # Pop-up Zoom Cards
        self.zoom_cards = []
        self.zoom_crops = []
        if mode == "gridpop":
            size = float(round(clamp(min(self.W, self.H) * 0.195, 92.0, 140.0)))
            size_px = int(round(size * self.dpr))
            for zt in A["zoomTargets"]:
                if zt["corner"] == "tl":
                    zx = max(RULER + 12.0, P["x"] - round(size * 0.28))
                    zy = P["y"] + 8.0
                else:
                    zx = min(self.W - size - 12.0, P["x"] + P["w"] - round(size * 0.72))
                    zy = P["y"] + P["h"] - size - 10.0
                zc = {
                    **zt,
                    "x": zx, "y": zy, "w": size, "h": size,
                    "tx": P["x"] + zt["nx"] * P["w"], "ty": P["y"] + zt["ny"] * P["h"],
                    "vis": False, "popP": 0.0,
                }
                self.zoom_cards.append(zc)
                # Pre-crop crisp square patch
                sw = min(A["iw"], A["ih"]) * 0.24
                sx = clamp(zt["nx"] * A["iw"] - sw * 0.5, 0.0, max(0.0, A["iw"] - sw))
                sy = clamp(zt["ny"] * A["ih"] - sw * 0.5, 0.0, max(0.0, A["ih"] - sw))
                crop = self.src_img.crop((sx, sy, sx + sw, sy + sw)).resize((size_px, size_px), Image.Resampling.LANCZOS)
                self.zoom_crops.append(np.asarray(crop, dtype=np.uint8))

            mk(5, ACT_GATES["waveB"] + 0.25, {"type": "zoomCard", "zc": self.zoom_cards[0]}, [t_artboard])
            mk(5, ACT_GATES["waveB"] + 1.05, {"type": "zoomCard", "zc": self.zoom_cards[1]}, [t_artboard])

        # ACT 5
        t_grade = mk(7, ACT_GATES["grade"], {"type": "grade"}, all_tile_tasks)

        if mode != "pure":
            title_text = self.cfg.get("title") or self._default_title()
            sub_text = self.cfg.get("subtitle") or self._default_subtitle()
            is_pol = mode == "polaroid"
            dark_text = is_pol or bool(self.theme["textDark"])
            cap_main = {
                "role": "capMain",
                "x": P["x"] + (2.0 if is_pol else 0.0),
                "y": P["y"] + P["h"] + (28.0 if is_pol else 26.0),
                "text": title_text, "shown": 0, "editing": False, "vis": False, "done": False,
                "family": "sans", "size": 15 if is_pol else 13.5,
                "color": (20, 22, 29, 255) if dark_text else (245, 247, 255, 255),
            }
            cap_sub = {
                "role": "capSub",
                "x": P["x"] + (2.0 if is_pol else 0.0),
                "y": P["y"] + P["h"] + (49.0 if is_pol else 44.0),
                "text": sub_text, "shown": 0, "editing": False, "vis": False, "done": False,
                "family": "mono", "size": 9.5,
                "color": (20, 22, 29, 184) if dark_text else (180, 194, 224, 204),
            }
            self.texts = [cap_main, cap_sub]
            mk(7, ACT_GATES["grade"] + 0.3, {"type": "text", "it": cap_main}, [t_grade])
            mk(7, ACT_GATES["grade"] + 0.55, {"type": "text", "it": cap_sub}, [t_grade])

        self.tasks = tasks
        self.wait_count = len(tasks)

    def _default_title(self) -> str:
        if self.file_name:
            stem = Path(self.file_name).stem.replace("_", " ").replace("-", " ").strip()
            if stem and stem.lower() not in ("source", "photo", "image", "input"):
                return stem[:26]
        return "Golden Hour · Lab" if self.cfg.get("mode") == "polaroid" else "LOOK 01 // GRID EDITION"

    def _default_subtitle(self) -> str:
        date_str = self.cfg.get("date_str") or datetime.now().strftime("%Y.%m.%d")
        return f"{self.analysis['iw']}×{self.analysis['ih']} · 35MM · {date_str}"

    def _make_cursor(self, x: float, y: float, home: bool = False) -> dict[str, Any]:
        cid = self.next_id
        self.next_id += 1
        fast = self.prng.random() < 0.35
        return {
            "id": cid, "x": x, "y": y, "home": home,
            "name": AGENT_NAMES[cid % len(AGENT_NAMES)],
            "color": AGENT_COLORS[cid % len(AGENT_COLORS)],
            "shape": "arrow", "press": 0.0, "task": None, "gen": None, "gen_primed": False, "ov": None,
            "sampleColor": None, "showTag": (cid % 2 == 0), "trail": [],
            "idleFor": 0.0, "leaving": False, "worked": False,
            "vx": 0.0, "vy": 0.0, "angle": 0.0,
            "speed": self.prng.rand(980.0, 1480.0) if fast else self.prng.rand(460.0, 780.0),
            "force": self.prng.rand(3400.0, 5400.0) if fast else self.prng.rand(1200.0, 2300.0),
            "spin": self.prng.rand(2.2, 3.3) if fast else self.prng.rand(1.1, 2.0),
            "swirl": self.prng.rand(-1.0, 1.0), "orbit": self.prng.rand(65.0, 165.0), "follow": False,
        }

    @property
    def phase_tempo(self) -> float:
        spd = float(self.cfg.get("speed", 1.0))
        t = self.time * spd
        if t < ACT_GATES["pixel"]:
            base = 1.75
        elif t < ACT_GATES["vector"]:
            base = 1.65
        elif t < ACT_GATES["waveA"]:
            base = 1.68
        elif t < ACT_GATES["waveB"]:
            base = 1.95
        elif t < ACT_GATES["waveC"]:
            base = 2.65
        else:
            base = 1.55
        return base * spd

    def _available_tasks(self) -> list[dict[str, Any]]:
        st = self.time * float(self.cfg.get("speed", 1.0))
        out: list[dict[str, Any]] = []
        for t in self.tasks:
            if t["state"] != "wait" or st < t["startAt"]:
                continue
            if all(d["state"] == "done" for d in t["deps"]):
                out.append(t)
        return out

    def _task_anchor(self, t: dict[str, Any]) -> tuple[float, float]:
        s = t["spec"]
        tp = s["type"]
        if tp == "artboard":
            return (self.layout["photo"]["x"], self.layout["photo"]["y"])
        if tp == "guide":
            return (RULER, self.H * 0.4) if s["g"]["axis"] == "x" else (self.W * 0.4, RULER)
        if tp == "pixel":
            return (s["pb"]["x"], s["pb"]["y"])
        if tp == "contour":
            return s["ct"]["pts"][0]
        if tp == "tile":
            return (s["tile"]["x"], s["tile"]["y"])
        if tp == "swatch":
            return (s["sw"]["sampleX"], s["sw"]["sampleY"])
        if tp == "zoomCard":
            return (s["zc"]["tx"], s["zc"]["ty"])
        if tp == "grade":
            return (self.layout["photo"]["x"], self.layout["photo"]["y"])
        if tp == "text":
            return (s["it"]["x"], s["it"]["y"])
        return (self.W * 0.5, self.H * 0.5)

    def _pick_task(self, c: dict[str, Any], avail: list[dict[str, Any]]) -> dict[str, Any] | None:
        best = None
        best_s = float("inf")
        cx, cy = c["x"], c["y"]
        for t in avail:
            ax, ay = self._task_anchor(t)
            dist = math.hypot(ax - cx, ay - cy)
            tp = t["spec"]["type"]
            bonus = -5000.0 if tp in ("guide", "zoomCard") else 0.0
            s = t["phase"] * 12000.0 + dist + bonus
            if s < best_s:
                best_s = s
                best = t
        return best

    @staticmethod
    def _set_gen(c: dict[str, Any], gen: Any) -> None:
        c["gen"] = gen
        c["gen_primed"] = False

    @staticmethod
    def _advance_gen(c: dict[str, Any], dt: float) -> bool:
        gen = c.get("gen")
        if gen is None:
            return False
        try:
            if not c.get("gen_primed", False):
                c["gen_primed"] = True
                next(gen)
            else:
                gen.send(dt)
            return False
        except StopIteration:
            return True

    def _commit_tile(self, tile: dict[str, Any]) -> None:
        tile["committed"] = True
        pad = 1
        x0 = max(0, int(math.floor(tile["lx"] * self.dpr)) - pad)
        y0 = max(0, int(math.floor(tile["ly"] * self.dpr)) - pad)
        x1 = min(self.pw_px, int(math.ceil((tile["lx"] + tile["w"]) * self.dpr)) + pad)
        y1 = min(self.ph_px, int(math.ceil((tile["ly"] + tile["h"]) * self.dpr)) + pad)
        if x1 > x0 and y1 > y0:
            self.reveal_buf[y0:y1, x0:x1] = self.photo_px[y0:y1, x0:x1]
            self.reveal_mask[y0:y1, x0:x1] = True

    def step(self, dt: float) -> None:
        dt = min(dt, 0.05)
        spd = float(self.cfg.get("speed", 1.0))
        self.time += dt
        st = self.time * spd

        if not self.sfx_flags["vector"] and st >= ACT_GATES["vector"]:
            self.sfx_flags["vector"] = True
            self.vector_scan = {"active": True, "y": 0.0, "alpha": 1.0}
        if not self.sfx_flags["peak"] and st >= ACT_GATES["waveB"]:
            self.sfx_flags["peak"] = True

        if self.vector_scan["active"]:
            self.vector_scan["y"] += dt * 0.9 * spd
            if self.vector_scan["y"] >= 1.0:
                self.vector_scan["alpha"] = max(0.0, self.vector_scan["alpha"] - dt * 2.8)
                if self.vector_scan["alpha"] <= 0.0:
                    self.vector_scan["active"] = False

        active_track = (
            st >= ACT_GATES["vector"] + 0.5
            and self.cfg.get("mode", "gridpop") == "gridpop"
            and not self.grade_sweep["active"]
            and not self.grade_sweep["done"]
            and not self.complete
        )
        target_track = 0.96 if active_track else 0.0
        self.track_alpha += (target_track - self.track_alpha) * min(1.0, dt * (4.5 if active_track else 8.0))

        for zc in self.zoom_cards:
            if zc["vis"] and zc["popP"] < 1.0:
                zc["popP"] = min(1.0, zc["popP"] + dt * 3.2 * spd)

        if self.rulers["want"] > 0:
            self.rulers["lastNeed"] = self.time
        rt = 1.0 if (self.time - self.rulers["lastNeed"] < 1.1) else 0.0
        self.rulers["t"] += (rt - self.rulers["t"]) * min(1.0, dt * 8.0)
        if abs(rt - self.rulers["t"]) < 0.002:
            self.rulers["t"] = rt

        for pb in self.pixel_blocks:
            if pb["styled"] and pb["popP"] < 1.0:
                pb["popP"] = min(1.0, pb["popP"] + dt * 4.4 * spd)
            if pb["flash"] > 0.0:
                pb["flash"] = max(0.0, pb["flash"] - dt * 2.8 * spd)

        styled_tiles = 0
        for tile in self.tiles:
            if tile["flash"] > 0.0:
                tile["flash"] = max(0.0, tile["flash"] - dt * 3.0 * spd)
            if tile["styled"]:
                styled_tiles += 1
                if tile["revealP"] < 1.0:
                    tile["revealP"] = min(1.0, tile["revealP"] + dt * 2.9 * spd)
                    if tile["revealP"] >= 1.0 and not tile["committed"]:
                        self._commit_tile(tile)

        tile_done_ratio = styled_tiles / float(len(self.tiles)) if self.tiles else 0.0
        for ct in self.contours:
            if ct["done"] and (tile_done_ratio > 0.52 or self.grade_sweep["active"]):
                ct["fade"] = max(0.0, ct["fade"] - dt * 0.8 * spd)

        for g in self.guides:
            if not g["vis"]:
                continue
            if g["flash"] > 0.0:
                g["flash"] = max(0.0, g["flash"] - dt * 1.8)
            if not g["dragging"] and (self.grade_sweep["active"] or self.complete):
                g["op"] = max(0.0, g["op"] - dt * 1.3)

        self._update_phase_label()

        for c in self.cursors:
            c["trail"].append((c["x"], c["y"]))
            if len(c["trail"]) > 9:
                c["trail"].pop(0)

        if self.intro_hold > 0.0:
            self.intro_hold -= dt * spd
            self._follow_boids(dt, self.cursors, (self.layout["focalX"], self.layout["focalY"]), 0.88)
            if self.intro_hold <= 0.0:
                for c in self.cursors:
                    c["follow"] = False
                    self._set_gen(c, None)
            return

        if not self.flocking and self.started and self.wait_count == 0:
            for c in self.cursors:
                if not c["task"] and not c["follow"] and not c["leaving"]:
                    c["leaving"] = True
                    self._set_gen(c, self._leave(c))
                    c["ov"] = None
                    c["shape"] = "arrow"
            if all(not c["task"] for c in self.cursors) and not self.complete:
                self.complete = True
                self.flocking = True
                self.end_time = self.time

        if self.flocking:
            for c in list(self.cursors):
                if not c["leaving"]:
                    c["leaving"] = True
                    c["follow"] = False
                    self._set_gen(c, self._leave(c))
                if self._advance_gen(c, dt):
                    self.cursors.remove(c)
            return

        avail = self._available_tasks()
        if st < ACT_GATES["vector"]:
            target_cap = 22
        elif st < ACT_GATES["waveA"]:
            target_cap = 18
        elif st < ACT_GATES["waveB"]:
            target_cap = 28
        elif st < ACT_GATES["waveC"]:
            target_cap = 44 if self.cfg.get("density") == "cinema" else 40
        elif st < ACT_GATES["grade"]:
            target_cap = 24
        else:
            target_cap = 16

        want = int(clamp(10 + int(len(avail) * 0.65), 10, target_cap))
        self.spawn_cooldown -= dt
        active_count = sum(1 for c in self.cursors if not c["leaving"])
        busy_count = sum(1 for c in self.cursors if c["task"])
        if active_count < want and len(avail) > (active_count - busy_count) and self.spawn_cooldown <= 0.0:
            left = self.prng.random() < 0.5
            self.cursors.append(self._make_cursor(-36.0 if left else self.W + 36.0, self.prng.rand(0.12, 0.88) * self.H))
            self.spawn_cooldown = 0.032

        for c in self.cursors:
            if c["task"] or c["leaving"] or c["follow"]:
                continue
            t = self._pick_task(c, avail)
            if t is None:
                continue
            avail.remove(t)
            t["state"] = "active"
            self.wait_count -= 1
            c["task"] = t
            c["worked"] = True
            c["idleFor"] = 0.0
            self._set_gen(c, self._run_task(c, t))

        for c in list(self.cursors):
            if c["follow"]:
                continue
            c["press"] = max(0.0, c["press"] - dt * 6.5)
            if c["angle"] != 0.0:
                c["angle"] = 0.0 if abs(c["angle"]) < 0.4 else c["angle"] * (1.0 - min(1.0, dt * 10.0))
            if not c["task"]:
                c["idleFor"] += dt
                if not c["leaving"] and c["idleFor"] > 1.5 and sum(1 for m in self.cursors if not m["leaving"]) > 10 and not c["home"]:
                    c["leaving"] = True
                    self._set_gen(c, self._leave(c))
                if c["gen"] is None:
                    self._set_gen(c, self._idle(c))
            if c["gen"] is not None and self._advance_gen(c, dt):
                if c["task"]:
                    c["task"]["state"] = "done"
                    c["task"]["doneAt"] = self.time
                    self.done_count += 1
                    c["task"] = None
                    c["ov"] = None
                    c["sampleColor"] = None
                    c["shape"] = "arrow"
                self._set_gen(c, None)
                if c["leaving"] and c in self.cursors:
                    self.cursors.remove(c)

    def _update_phase_label(self) -> None:
        st = self.time * float(self.cfg.get("speed", 1.0))
        if self.complete:
            self.phase_code = "06 // LOOKBOOK READY"
        elif self.grade_sweep["active"] or st >= ACT_GATES["grade"]:
            self.phase_code = "05 // CLARITY FLASH"
        elif st < ACT_GATES["pixel"]:
            self.phase_code = "01 // GRID LOCK"
        elif st < ACT_GATES["vector"]:
            self.phase_code = "02 // PIXEL MATRIX"
        elif st < ACT_GATES["waveA"]:
            self.phase_code = "03 // VECTOR MESH"
        elif st < ACT_GATES["waveB"]:
            self.phase_code = "04A // DEPTH SYNC"
        elif st < ACT_GATES["waveC"]:
            self.phase_code = "04B // BEAT SURGE"
        else:
            self.phase_code = "04C // FOCAL BLOOM"

    def _follow_boids(self, dt: float, clist: list[dict[str, Any]], target: tuple[float, float], scale: float = 1.0) -> None:
        ox, oy = target
        t = self.time
        R = 145.0 * scale * (1.0 + 0.16 * math.sin(t * 0.6))
        swirl = math.tanh(math.cos(t * 0.14) * 3.0)
        want: list[tuple[float, float]] = []
        for c in clist:
            vx = c["x"] - ox
            vy = c["y"] - oy
            d = math.hypot(vx, vy) or 0.01
            nx, ny = vx / d, vy / d
            ang = math.atan2(vy, vx)
            rr = R * (1.0 + 0.26 * math.sin(3.0 * ang + t * 0.7)) + (c["orbit"] - 115.0) * 0.55 * scale
            tang = 310.0 * (0.7 + c["spin"] * 0.2) * swirl
            rad = clamp((rr - d) * 4.0, -2400.0, 1400.0)
            far = clamp((d - rr) / 560.0, 0.0, 1.0)
            want.append((-ny * tang + nx * rad - ny * c["swirl"] * 380.0 * far, nx * tang + ny * rad + nx * c["swirl"] * 380.0 * far))

        for i, c in enumerate(clist):
            ax = ay = wsum = 0.0
            for j, q in enumerate(clist):
                if j == i:
                    continue
                d = math.hypot(q["x"] - c["x"], q["y"] - c["y"])
                if d > 86.0:
                    continue
                w = 1.0 - d / 86.0
                ax += q["vx"] * w
                ay += q["vy"] * w
                wsum += w
            fx, fy = want[i]
            if wsum > 0.0:
                fx = fx * 0.7 + (ax / wsum) * 0.3
                fy = fy * 0.7 + (ay / wsum) * 0.3
            dist = max(0.0, math.hypot(c["x"] - ox, c["y"] - oy) - 180.0 * scale)
            max_v = c["speed"] * (1.25 + min(3.0, dist / 90.0))
            L_v = math.hypot(fx, fy)
            if L_v > max_v and L_v > 0.0:
                fx *= max_v / L_v
                fy *= max_v / L_v
            gx = (fx - c["vx"]) * 6.0
            gy = (fy - c["vy"]) * 6.0
            max_f = c["force"] * (1.4 + min(4.8, dist / 50.0))
            G_v = math.hypot(gx, gy)
            if G_v > max_f and G_v > 0.0:
                gx *= max_f / G_v
                gy *= max_f / G_v
            c["vx"] += gx * dt
            c["vy"] += gy * dt
            c["x"] += c["vx"] * dt
            c["y"] += c["vy"] * dt

        for c in clist:
            if math.hypot(c["vx"], c["vy"]) < 30.0:
                continue
            d_ang = ((((math.degrees(math.atan2(c["vy"], c["vx"])) + 128.0 - c["angle"] + 540.0) % 360.0) + 360.0) % 360.0) - 180.0
            c["angle"] += d_ang * min(1.0, dt * 8.0)
            c["press"] = max(0.0, c["press"] - dt * 6.0)

    # ------------------------------------------------------------------ Coroutines (1:1 with JS)

    def _wait(self, dur: float):
        n = 0.0
        while n < dur:
            dt = yield
            n += dt * self.phase_tempo

    def _move_to(self, c: dict[str, Any], target: Any, speed: float = 1.0, drag: bool = False, bend: float | None = None, on_step: Any = None):
        get_pt = target if callable(target) else (lambda: target)
        x0, y0 = c["x"], c["y"]
        px0, py0 = get_pt()
        dist = math.hypot(px0 - x0, py0 - y0)
        if dist < 0.6:
            c["x"], c["y"] = px0, py0
            if on_step:
                on_step()
            return
        dur = clamp(0.12 + math.sqrt(dist) * 0.02, 0.14, 0.85) / max(0.05, speed)
        b_coef = bend if bend is not None else ((-1.0 if self.prng.random() < 0.5 else 1.0) * self.prng.rand(0.04, 0.14))
        b_amp = b_coef * min(dist, 500.0)
        t = 0.0
        while t < dur:
            dt = yield
            t += dt * self.phase_tempo
            k = min(1.0, t / dur)
            e = ease_in_out(k) if (drag or k < 0.15) else ease_out(k)
            px, py = get_pt()
            dx, dy = px - x0, py - y0
            L_v = math.hypot(dx, dy) or 1.0
            off = math.sin(math.pi * e) * b_amp
            c["x"] = x0 + dx * e + (-dy / L_v) * off
            c["y"] = y0 + dy * e + (dx / L_v) * off
            if on_step:
                on_step()
        px, py = get_pt()
        c["x"], c["y"] = px, py
        if on_step:
            on_step()

    def _click(self, c: dict[str, Any]):
        c["press"] = 1.0
        yield from self._wait(0.06)

    def _idle(self, c: dict[str, Any]):
        P = self.layout["photo"]
        while True:
            tx = clamp(P["x"] + self.prng.rand(-65.0, P["w"] + 65.0), 30.0, self.W - 30.0)
            ty = clamp(P["y"] + self.prng.rand(-45.0, P["h"] + 45.0), 30.0, self.H - 30.0)
            yield from self._move_to(c, (tx, ty), speed=0.45)
            w = self.prng.rand(0.25, 0.85)
            while w > 0.0:
                dt = yield
                w -= dt

    def _leave(self, c: dict[str, Any]):
        right = c["x"] > self.W * 0.5
        tx = self.W + 75.0 if right else -75.0
        ty = clamp(c["y"] + self.prng.rand(-60.0, 60.0), 30.0, self.H - 30.0)
        yield from self._move_to(c, (tx, ty), speed=1.05)

    def _run_task(self, c: dict[str, Any], t: dict[str, Any]):
        s = t["spec"]
        tp = s["type"]
        if tp == "artboard":
            return self._act_artboard(c)
        if tp == "guide":
            return self._act_guide(c, s["g"])
        if tp == "pixel":
            return self._act_pixel(c, s["pb"])
        if tp == "swatch":
            return self._act_swatch(c, s["sw"])
        if tp == "contour":
            return self._act_contour(c, s["ct"])
        if tp == "tile":
            return self._act_tile(c, s["tile"], s["wave"])
        if tp == "zoomCard":
            return self._act_zoom_card(c, s["zc"])
        if tp == "grade":
            return self._act_grade(c)
        if tp == "text":
            return self._act_text(c, s["it"])
        return self._wait(0.05)

    def _act_artboard(self, c: dict[str, Any]):
        self.rulers["want"] += 1
        try:
            box = self.layout["card"] if self.cfg.get("mode") == "polaroid" else self.layout["photo"]
            c["shape"] = "cross"
            yield from self._move_to(c, (box["x"], box["y"]), speed=1.2)
            c["press"] = 1.0
            self.artboard["vis"] = True
            self.artboard["draw"] = {"x": box["x"], "y": box["y"], "w": 0.0, "h": 0.0}
            c["ov"] = lambda: [{
                "t": "box", "b": self.artboard["draw"] or box, "color": "red",
                "handles": True, "rulerLines": True,
                "badge": f"{int(round((self.artboard['draw'] or box)['w']))} × {int(round((self.artboard['draw'] or box)['h']))}",
            }]

            def on_s() -> None:
                self.artboard["draw"] = {"x": box["x"], "y": box["y"], "w": max(0.0, c["x"] - box["x"]), "h": max(0.0, c["y"] - box["y"])}

            yield from self._move_to(c, (box["x"] + box["w"], box["y"] + box["h"]), speed=0.78, drag=True, bend=0.0, on_step=on_s)
            self.artboard["draw"] = None
            self.artboard["styled"] = True
            c["shape"] = "arrow"
            yield from self._wait(0.24)
            c["ov"] = None
        finally:
            self.rulers["want"] -= 1

    def _act_guide(self, c: dict[str, Any], g: dict[str, Any]):
        self.rulers["want"] += 1
        try:
            P = self.layout["photo"]
            if g["axis"] == "x":
                pt_from = (RULER * 0.5, clamp(P["y"] + P["h"] * self.prng.rand(0.25, 0.65), 40.0, self.H - 40.0))
            else:
                pt_from = (clamp(P["x"] + P["w"] * self.prng.rand(0.25, 0.65), 40.0, self.W - 40.0), RULER * 0.5)
            c["shape"] = "arrow"
            yield from self._move_to(c, pt_from, speed=1.15)
            while self.rulers["t"] < 0.8:
                yield
            c["press"] = 1.0
            c["shape"] = "ew" if g["axis"] == "x" else "ns"
            g["vis"] = True
            g["dragging"] = True
            g["op"] = 1.0

            def upd() -> None:
                g["cur"] = c["x"] if g["axis"] == "x" else c["y"]

            upd()
            pt_to = (g["pos"], pt_from[1] + 30.0) if g["axis"] == "x" else (pt_from[0] + 24.0, g["pos"])
            yield from self._move_to(c, pt_to, speed=0.68, drag=True, bend=0.0, on_step=upd)
            g["cur"] = g["pos"]
            g["dragging"] = False
            g["flash"] = 1.0
            c["shape"] = "arrow"
            yield from self._wait(0.24)
        finally:
            self.rulers["want"] -= 1

    def _act_pixel(self, c: dict[str, Any], pb: dict[str, Any]):
        c["shape"] = "cross"
        yield from self._move_to(c, (pb["x"], pb["y"]), speed=1.25)
        c["press"] = 0.9
        pb["vis"] = True
        pb["draw"] = {"w": 0.0, "h": 0.0}
        show_hex = (pb["idx"] % 6 == 0)
        c["ov"] = lambda: [{
            "t": "box", "color": "red",
            "b": {"x": pb["x"], "y": pb["y"], "w": pb["draw"]["w"] if pb["draw"] else pb["w"], "h": pb["draw"]["h"] if pb["draw"] else pb["h"]},
            "handles": True, "rulerLines": False,
            "badge": pb["hex"] if show_hex else f"{int(round(pb['draw']['w'] if pb['draw'] else pb['w']))} × {int(round(pb['draw']['h'] if pb['draw'] else pb['h']))}",
        }]

        def on_s() -> None:
            pb["draw"] = {"w": max(0.0, c["x"] - pb["x"]), "h": max(0.0, c["y"] - pb["y"])}

        yield from self._move_to(c, (pb["x"] + pb["w"], pb["y"] + pb["h"]), speed=1.1, drag=True, bend=0.0, on_step=on_s)
        pb["draw"] = None
        pb["styled"] = True
        pb["flash"] = 1.0
        pb["done"] = True
        c["shape"] = "arrow"
        yield from self._wait(0.12)
        c["ov"] = None

    def _act_swatch(self, c: dict[str, Any], sw: dict[str, Any]):
        c["shape"] = "eyedropper"
        c["sampleColor"] = sw["rgb"]
        yield from self._move_to(c, (sw["sampleX"], sw["sampleY"]), speed=1.15)
        yield from self._click(c)
        yield from self._wait(0.16)
        yield from self._move_to(c, (sw["x"] + sw["w"] * 0.5, sw["y"] + sw["h"] * 0.5), speed=1.15)
        yield from self._click(c)
        sw["vis"] = True
        sw["styled"] = True
        sw["done"] = True
        c["sampleColor"] = None
        c["shape"] = "arrow"
        c["ov"] = lambda: [{"t": "box", "color": "red", "b": {"x": sw["x"], "y": sw["y"], "w": sw["w"], "h": sw["h"]}, "handles": False, "rulerLines": False, "badge": sw["hex"]}]
        yield from self._wait(0.3)
        c["ov"] = None

    def _act_contour(self, c: dict[str, Any], ct: dict[str, Any]):
        c["shape"] = "pen-add"
        yield from self._move_to(c, ct["pts"][0], speed=1.2)
        yield from self._click(c)
        ct["edit"] = True
        ct["placed"] = 1
        ct["owner"] = c
        c["shape"] = "pen"
        for i in range(1, len(ct["pts"])):
            yield from self._move_to(c, ct["pts"][i], speed=1.38, bend=self.prng.rand(-0.025, 0.025))
            c["press"] = 0.9
            ct["placed"] = i + 1
            yield from self._wait(0.05)
        ct["owner"] = None
        yield from self._wait(0.16)
        ct["edit"] = False
        ct["done"] = True

    def _act_tile(self, c: dict[str, Any], tile: dict[str, Any], wave: str):
        c["shape"] = "cross"
        is_surge = (wave == "B")
        is_finale = (wave == "C")
        spd_m = 2.2 if is_surge else (1.25 if is_finale else 1.5)
        yield from self._move_to(c, (tile["x"], tile["y"]), speed=spd_m)
        c["press"] = 0.9
        tile["vis"] = True
        tile["draw"] = {"w": 0.0, "h": 0.0}
        show_badge = (tile["w"] >= 36.0) or (is_finale and (c["id"] % 6 == 0))
        c["ov"] = lambda: [{
            "t": "box", "color": "red" if is_finale else "cyan",
            "b": {"x": tile["x"], "y": tile["y"], "w": tile["draw"]["w"] if tile["draw"] else tile["w"], "h": tile["draw"]["h"] if tile["draw"] else tile["h"]},
            "handles": tile["w"] >= 26.0, "rulerLines": tile["w"] >= 76.0,
            "badge": f"{int(round(tile['draw']['w'] if tile['draw'] else tile['w']))} × {int(round(tile['draw']['h'] if tile['draw'] else tile['h']))}" if show_badge else None,
        }]

        def on_s() -> None:
            tile["draw"] = {"w": max(0.0, c["x"] - tile["x"]), "h": max(0.0, c["y"] - tile["y"])}

        spd_d = 1.9 if is_surge else (1.05 if is_finale else 1.3)
        yield from self._move_to(c, (tile["x"] + tile["w"], tile["y"] + tile["h"]), speed=spd_d, drag=True, bend=0.0, on_step=on_s)
        tile["draw"] = None
        tile["styled"] = True
        tile["flash"] = 1.0 if is_finale else 0.55
        c["shape"] = "arrow"
        yield from self._wait(0.08 if is_surge else (0.16 if is_finale else 0.12))
        c["ov"] = None
        tile["done"] = True

    def _act_zoom_card(self, c: dict[str, Any], zc: dict[str, Any]):
        c["shape"] = "cross"
        yield from self._move_to(c, (zc["tx"], zc["ty"]), speed=1.6)
        yield from self._click(c)
        yield from self._move_to(c, (zc["x"] + zc["w"] * 0.5, zc["y"] + zc["h"] * 0.5), speed=1.4, drag=True)
        zc["vis"] = True
        zc["popP"] = 0.01
        c["shape"] = "arrow"
        yield from self._wait(0.35)

    def _act_grade(self, c: dict[str, Any]):
        P = self.layout["photo"]
        c["shape"] = "ew"
        yield from self._move_to(c, (P["x"], P["y"] + P["h"] * 0.45), speed=1.2)
        c["press"] = 1.0
        self.grade_sweep["active"] = True
        self.grade_sweep["progress"] = 0.0
        c["ov"] = lambda: [{
            "t": "box", "color": "red",
            "b": {"x": P["x"], "y": P["y"], "w": P["w"] * self.grade_sweep["progress"], "h": P["h"]},
            "handles": False, "rulerLines": False,
            "badge": f"CLARITY · {int(round(self.grade_sweep['progress'] * 100))}%",
        }]

        def on_s() -> None:
            prog = clamp((c["x"] - P["x"]) / max(1.0, P["w"]), 0.0, 1.0)
            self.grade_sweep["progress"] = prog
            self.final_blend = prog

        yield from self._move_to(c, (P["x"] + P["w"], P["y"] + P["h"] * 0.45), speed=0.56, drag=True, bend=0.0, on_step=on_s)
        self.grade_sweep["progress"] = 1.0
        self.final_blend = 1.0
        self.grade_sweep["done"] = True
        c["shape"] = "arrow"
        yield from self._wait(0.18)
        self.grade_sweep["active"] = False
        c["ov"] = None

    def _act_text(self, c: dict[str, Any], it: dict[str, Any]):
        c["shape"] = "cross"
        yield from self._move_to(c, (it["x"], it["y"]), speed=1.3)
        yield from self._click(c)
        it["vis"] = True
        it["editing"] = True
        it["shown"] = 0
        c["shape"] = "ibeam"
        yield from self._move_to(c, (it["x"] + 26.0, it["y"] + 16.0), speed=1.45)
        n_ch = len(it["text"])
        budget = 0.0
        i = 0
        while i < n_ch:
            dt = yield
            budget += dt * self.phase_tempo
            while i < n_ch and budget > 0.0:
                ch = it["text"][i]
                budget -= self.prng.rand(0.024, 0.056) + (0.018 if ch == " " else 0.0)
                i += 1
            it["shown"] = i
        yield from self._wait(0.12)
        it["editing"] = False
        it["done"] = True
        c["shape"] = "arrow"

    # ------------------------------------------------------------------ Frame Rendering

    def _jagged_polygon_px(self, amp: float) -> list[tuple[float, float]]:
        P = self.layout["photo"]
        d = self.dpr
        if amp <= 0.01:
            x0, y0 = P["x"] * d, P["y"] * d
            x1, y1 = (P["x"] + P["w"]) * d, (P["y"] + P["h"]) * d
            return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        pts: list[tuple[float, float]] = []
        for jx, jy in self.analysis["jagged"]:
            bx = clamp(jx, 0.0, 1.0)
            by = clamp(jy, 0.0, 1.0)
            nx = bx + (jx - bx) * amp
            ny = by + (jy - by) * amp
            pts.append(((P["x"] + nx * P["w"]) * d, (P["y"] + ny * P["h"]) * d))
        return pts

    def _render_perspective_grid(self, frame: np.ndarray) -> None:
        col = self.grid_col_blended
        vx = (self.W * 0.5 + math.sin(self.time * 0.45) * 14.0) * self.dpr
        vy = (self.H * 0.46 + math.cos(self.time * 0.35) * 10.0) * self.dpr
        W_px, H_px = float(self.vid_w), float(self.vid_h)

        if HAS_CV2:
            th = max(1, int(round(1.05 * self.dpr)))
            ivx, ivy = int(round(vx)), int(round(vy))
            for i in range(11):
                x = int(round((i / 10.0) * W_px))
                cv2.line(frame, (ivx, ivy), (x, 0), col, th, cv2.LINE_AA)
                cv2.line(frame, (ivx, ivy), (x, self.vid_h), col, th, cv2.LINE_AA)
            for j in range(1, 14):
                y = int(round((j / 14.0) * H_px))
                cv2.line(frame, (ivx, ivy), (0, y), col, th, cv2.LINE_AA)
                cv2.line(frame, (ivx, ivy), (self.vid_w, y), col, th, cv2.LINE_AA)
            drift = (self.time * 0.14) % 1.0
            for k in range(9):
                frac = ((k + drift) / 9.0) ** 1.65
                rx0 = int(round(vx - vx * frac))
                ry0 = int(round(vy - vy * frac))
                rx1 = int(round(rx0 + W_px * frac))
                ry1 = int(round(ry0 + H_px * frac))
                cv2.rectangle(frame, (rx0, ry0), (rx1, ry1), col, th, cv2.LINE_AA)
        else:
            pil = Image.fromarray(frame, mode="RGB")
            draw = ImageDraw.Draw(pil, "RGBA")
            gl_r, gl_g, gl_b, gl_a = self.theme["gridLine"]
            rgba = (int(gl_r), int(gl_g), int(gl_b), int(255 * gl_a))
            th = max(1, int(round(1.1 * self.dpr)))
            for i in range(11):
                x = (i / 10.0) * W_px
                draw.line([(vx, vy), (x, 0)], fill=rgba, width=th)
                draw.line([(vx, vy), (x, H_px)], fill=rgba, width=th)
            for j in range(1, 14):
                y = (j / 14.0) * H_px
                draw.line([(vx, vy), (0, y)], fill=rgba, width=th)
                draw.line([(vx, vy), (W_px, y)], fill=rgba, width=th)
            drift = (self.time * 0.14) % 1.0
            for k in range(9):
                frac = ((k + drift) / 9.0) ** 1.65
                rx0 = vx - vx * frac
                ry0 = vy - vy * frac
                draw.rectangle([rx0, ry0, rx0 + W_px * frac, ry0 + H_px * frac], outline=rgba, width=th)
            frame[:, :, :] = np.asarray(pil)

    def _blend_shadow_borders(self, frame: np.ndarray) -> None:
        """Blend only the 4 outer shadow strips around the opaque photo rect (~10x faster)."""
        sh_arr, sh_pad = self.shadow_photo
        sx = self.px_px - sh_pad
        sy = self.py_px - sh_pad
        sh_h, sh_w = sh_arr.shape[:2]
        # Top strip above photo
        _blend_rgba_onto_rgb(frame, sh_arr[:sh_pad, :, :], sx, sy)
        # Bottom strip below photo
        bot_start = sh_pad + self.ph_px
        if bot_start < sh_h:
            _blend_rgba_onto_rgb(frame, sh_arr[bot_start:, :, :], sx, sy + bot_start)
        # Left & right strips beside photo
        mid_end = min(sh_h, bot_start)
        _blend_rgba_onto_rgb(frame, sh_arr[sh_pad:mid_end, :sh_pad, :], sx, sy + sh_pad)
        r_start = sh_pad + self.pw_px
        if r_start < sh_w:
            _blend_rgba_onto_rgb(frame, sh_arr[sh_pad:mid_end, r_start:, :], sx + r_start, sy + sh_pad)

    def render_frame(self) -> np.ndarray:
        frame = self.bg_gradient.copy()
        self._render_perspective_grid(frame)

        L = self.layout
        P = L["photo"]
        C = L["card"]
        d = self.dpr
        mode = self.cfg.get("mode", "gridpop")
        theme = self.theme

        # 1. Top Telemetry Bar (GridPop mode)
        if mode == "gridpop" and self.artboard["vis"]:
            pct = int(round((self.done_count / float(len(self.tasks))) * 100)) if self.tasks else 0
            mm = int(self.time // 60)
            ss = self.time % 60.0
            ty = max(RULER + 16.0, P["y"] - 46.0)
            pill = self.stamps.render_pill(
                self.phase_code, (RED[0], RED[1], RED[2], 255), WHITE, "mono",
                int(round(8.8 * d)), int(round(7 * d)), int(round(16 * d)), int(round(3 * d)), shadow=False,
            )
            _blend_rgba_onto_rgb(frame, pill, int(round(P["x"] * d)), int(round((ty - 8.0) * d)))

            txt_col = (20, 22, 29, 255) if theme["textDark"] else (230, 238, 255, 255)
            time_str = f"{pct}% · {mm:02d}:{ss:04.1f}"
            t_stamp = self.stamps.render_text_stamp(time_str, txt_col, "mono", int(round(8.8 * d)))
            tx = int(round((P["x"] + P["w"]) * d)) - t_stamp.shape[1]
            ty_px = int(round(ty * d)) - t_stamp.shape[0] // 2
            _blend_rgba_onto_rgb(frame, t_stamp, tx, ty_px)

        overlay_keep = clamp(1.0 - ease_out(self.final_blend) * 1.15, 0.0, 1.0)
        jagged_amp = clamp(1.0 - ease_out(self.final_blend), 0.0, 1.0)

        # 2. Artboard Frame & Shadow
        if self.artboard["vis"]:
            if mode == "polaroid":
                b = self.artboard["draw"] or C
                bx, by, bw, bh = int(round(b["x"] * d)), int(round(b["y"] * d)), int(round(b["w"] * d)), int(round(b["h"] * d))
                _draw_rect_alpha(frame, bx, by, bw, bh, (250, 248, 244), 1.0 if self.artboard["styled"] else 0.35)
                if self.artboard["styled"]:
                    _draw_rect_alpha(frame, self.px_px, self.py_px, self.pw_px, self.ph_px, (24, 26, 34), 1.0)
            elif mode == "gridpop":
                if self.artboard["styled"]:
                    self._blend_shadow_borders(frame)
                else:
                    b = self.artboard["draw"] or P
                    _draw_rect_alpha(
                        frame, int(round(b["x"] * d)), int(round(b["y"] * d)),
                        int(round(b["w"] * d)), int(round(b["h"] * d)), (20, 22, 32), 0.45,
                    )
            else:
                b = self.artboard["draw"] or P
                _draw_rect_alpha(
                    frame, int(round(b["x"] * d)), int(round(b["y"] * d)),
                    int(round(b["w"] * d)), int(round(b["h"] * d)), (18, 20, 28), 1.0,
                )

        # 3. Photo Reconstruction Stage inside Clipped Cutout
        if self.artboard["styled"]:
            sx0, sy0, sx1, sy1 = self.stage_sx0, self.stage_sy0, self.stage_sx1, self.stage_sy1
            ox, oy = self.stage_ox, self.stage_oy
            stage = np.full((sy1 - sy0, sx1 - sx0, 3), (21, 23, 32), dtype=np.uint8)

            # 3a. Act 2 Pixel Matrix
            gap = 0.0 if self.final_blend > 0.05 else 1.0
            for pb in self.pixel_blocks:
                if not pb["vis"]:
                    continue
                w = pb["draw"]["w"] if pb["draw"] else pb["w"]
                h = pb["draw"]["h"] if pb["draw"] else pb["h"]
                lx = (pb["x"] - P["x"]) * d + ox
                ly = (pb["y"] - P["y"]) * d + oy
                if pb["styled"]:
                    sc = 0.88 + 0.12 * ease_out(pb["popP"])
                    rw = max(1.0, (w - gap) * d * sc)
                    rh = max(1.0, (h - gap) * d * sc)
                    cx = lx + w * d * 0.5
                    cy = ly + h * d * 0.5
                    rx0 = int(round(cx - rw * 0.5))
                    ry0 = int(round(cy - rh * 0.5))
                    _draw_rect_alpha(stage, rx0, ry0, int(round(rw)), int(round(rh)), pb["rgb"], 1.0)
                    if pb["flash"] > 0.02:
                        _draw_rect_stroke(stage, rx0 + 1, ry0 + 1, max(1, int(round(rw)) - 2), max(1, int(round(rh)) - 2), WHITE, max(1, int(round(1.6 * d))), pb["flash"] * 0.9)
                else:
                    _draw_rect_alpha(stage, int(round(lx)), int(round(ly)), max(1, int(round(w * d))), max(1, int(round(h * d))), RED, 0.16)

            # 3b. Act 4 Committed Crisp Photo Patches
            if np.any(self.reveal_mask):
                sub_stage = stage[oy : oy + self.ph_px, ox : ox + self.pw_px]
                sub_stage[self.reveal_mask] = self.reveal_buf[self.reveal_mask]

            # 3c. In-flight Quadtree Tiles
            for tile in self.tiles:
                if not tile["vis"] or tile["committed"]:
                    continue
                w = tile["draw"]["w"] if tile["draw"] else tile["w"]
                h = tile["draw"]["h"] if tile["draw"] else tile["h"]
                lx = int(round(tile["lx"] * d))
                ly = int(round(tile["ly"] * d))
                tw_px = max(1, int(round(w * d)))
                th_px = max(1, int(round(h * d)))
                a_fill = (0.5 * (1.0 - tile["revealP"])) if tile["styled"] else 0.4
                _draw_rect_alpha(stage, ox + lx, oy + ly, tw_px, th_px, tile["rgb"], a_fill)
                if tile["styled"] and tile["revealP"] > 0.0:
                    rh_px = max(1, int(round(tile["h"] * ease_out(tile["revealP"]) * d)))
                    tx0 = max(0, lx)
                    ty0 = max(0, ly)
                    tx1 = min(self.pw_px, lx + int(round(tile["w"] * d)) + 1)
                    ty1 = min(self.ph_px, ly + rh_px + 1)
                    if tx1 > tx0 and ty1 > ty0:
                        stage[oy + ty0 : oy + ty1, ox + tx0 : ox + tx1] = self.photo_px[ty0:ty1, tx0:tx1]
                if tile["flash"] > 0.05:
                    fcol = RED if tile["isFocus"] else CYAN
                    _draw_rect_stroke(stage, ox + lx, oy + ly, max(1, int(round(tile["w"] * d))), max(1, int(round(tile["h"] * d))), fcol, max(1, int(round(1.1 * d))), tile["flash"] * 0.75)

            # 3d. Vector Scan Pulse
            if self.vector_scan["active"] and self.vector_scan["alpha"] > 0.01:
                sy_line = oy + int(round(clamp(self.vector_scan["y"], 0.0, 1.0) * self.ph_px))
                band_h = int(round(26 * d))
                y_top = max(oy, sy_line - band_h)
                if sy_line > y_top:
                    ramp = np.linspace(0.0, 0.35 * self.vector_scan["alpha"] * 0.7, sy_line - y_top, dtype=np.float32)[:, None, None]
                    roi = stage[y_top:sy_line, ox : ox + self.pw_px].astype(np.float32)
                    stage[y_top:sy_line, ox : ox + self.pw_px] = np.clip(255.0 * ramp + roi * (1.0 - ramp), 0.0, 255.0).astype(np.uint8)
                _draw_line_aa(stage, (ox, sy_line), (ox + self.pw_px, sy_line), WHITE, 1.4 * d, self.vector_scan["alpha"] * 0.7)

            # 3e. Act 3 Pen-Tool Vector Contours
            for ct in self.contours:
                if ct["placed"] < 1 or ct["fade"] <= 0.01:
                    continue
                alpha_c = 0.98 if ct["edit"] else ct["fade"] * 0.92
                pts_sub = [((px - P["x"]) * d + ox, (py - P["y"]) * d + oy) for px, py in ct["pts"][: ct["placed"]]]
                if ct["owner"] is not None:
                    pts_sub.append(((ct["owner"]["x"] - P["x"]) * d + ox, (ct["owner"]["y"] - P["y"]) * d + oy))
                if len(pts_sub) >= 2:
                    _draw_polyline_aa(stage, pts_sub, WHITE if ct["edit"] else ct["color"], (1.8 if ct["edit"] else 1.35) * d, alpha_c)
                if ct["edit"] or ct["fade"] > 0.55:
                    rad_pt = (3.0 if ct["edit"] else 2.0) * d
                    for px, py in pts_sub[: ct["placed"]]:
                        _draw_circle_aa(stage, px, py, rad_pt, WHITE, RED, 1.3 * d, alpha_c)

            # 3f. Red Tracking Constellation Skeleton + Micro Pills
            if self.track_alpha > 0.02 and self.final_blend < 0.99 and len(self.analysis["trackNodes"]) >= 3:
                nodes = [(ox + n["nx"] * self.pw_px, oy + n["ny"] * self.ph_px, n["label"]) for n in self.analysis["trackNodes"]]
                for i in range(1, len(nodes)):
                    _draw_line_aa(stage, (nodes[0][0], nodes[0][1]), (nodes[i][0], nodes[i][1]), RED, 1.15 * d, self.track_alpha)
                    if i < len(nodes) - 1:
                        _draw_line_aa(stage, (nodes[i][0], nodes[i][1]), (nodes[i + 1][0], nodes[i + 1][1]), RED, 1.15 * d, self.track_alpha)
                for i, (nx, ny, lbl) in enumerate(nodes):
                    _draw_circle_aa(stage, nx, ny, 2.8 * d, WHITE, RED, 1.3 * d, self.track_alpha)
                    if i < 4:
                        pill = self.stamps.render_pill(
                            lbl, (218, 34, 42, 235), WHITE, "mono",
                            int(round(7.8 * d)), int(round(4 * d)), int(round(13 * d)), int(round(2.5 * d)),
                        )
                        px_p = int(clamp(nx + 7 * d, ox + 4 * d, ox + self.pw_px - pill.shape[1] - 4 * d))
                        py_p = int(clamp(ny - 7 * d, oy + 4 * d, oy + self.ph_px - pill.shape[0] - 4 * d))
                        _blend_rgba_onto_rgb(stage, pill, px_p, py_p, self.track_alpha)

            # 3g. Act 5 Luminous Clarity Sweep -> 100% Complete Original Photo
            if self.final_blend > 0.0:
                sw_px = int(round(self.pw_px * clamp(self.final_blend, 0.0, 1.0)))
                if sw_px > 0:
                    stage[oy : oy + self.ph_px, ox : ox + min(self.pw_px, sw_px)] = self.photo_px[:, : min(self.pw_px, sw_px)]
                if self.grade_sweep["active"] and self.final_blend < 0.995:
                    scan_x = ox + sw_px
                    gw_left = int(round(42 * d))
                    gw_right = int(round(10 * d))
                    gx0 = max(ox, scan_x - gw_left)
                    gx1 = min(ox + self.pw_px, scan_x + gw_right)
                    if gx1 > gx0:
                        xs = np.linspace(0.0, 1.0, gx1 - gx0, dtype=np.float32)
                        alpha_g = np.where(xs < 0.75, (xs / 0.75) * 0.28, 0.28 + ((xs - 0.75) / 0.25) * 0.64)[None, :, None]
                        roi = stage[oy : oy + self.ph_px, gx0:gx1].astype(np.float32)
                        stage[oy : oy + self.ph_px, gx0:gx1] = np.clip(255.0 * alpha_g + roi * (1.0 - alpha_g), 0.0, 255.0).astype(np.uint8)
                    _draw_line_aa(stage, (scan_x, oy), (scan_x, oy + self.ph_px), RED, 5.0 * d, 0.35)
                    _draw_line_aa(stage, (scan_x, oy), (scan_x, oy + self.ph_px), WHITE, 2.0 * d, 0.96)

            # Clip stage onto main frame (jagged pixel cutout morphing smoothly to straight edge!)
            if mode == "gridpop" and jagged_amp > 0.01:
                if jagged_amp >= 0.995:
                    poly_full = self.jagged_poly_1
                    mask_bool = self.jagged_mask_1
                else:
                    poly_full = self._jagged_polygon_px(jagged_amp)
                    mask_bool = self._build_stage_mask(poly_full)
                dst_roi = frame[sy0:sy1, sx0:sx1]
                dst_roi[mask_bool] = stage[mask_bool]
            else:
                poly_full = self._jagged_polygon_px(0.0)
                frame[self.py_px : self.py_px + self.ph_px, self.px_px : self.px_px + self.pw_px] = stage[oy : oy + self.ph_px, ox : ox + self.pw_px]

            # Ink Border + Perimeter Numbered Nodes
            if mode == "gridpop":
                if self.final_blend > 0.95:
                    b_col = (20, 22, 29) if theme["textDark"] else WHITE
                    b_alpha = 0.85 if theme["textDark"] else 0.35
                    b_w = 1.5 * d
                else:
                    b_col = (27, 28, 34) if theme["textDark"] else WHITE
                    b_alpha = 1.0 if theme["textDark"] else 0.75
                    b_w = 1.6 * d
                _draw_polyline_aa(frame, poly_full, b_col, b_w, b_alpha, closed=True)

                if overlay_keep > 0.01:
                    for nd in self.outer_nodes:
                        if nd["side"] == "top":
                            ex, ey = P["x"] + nd["t"] * P["w"], P["y"]
                            nx, ny = ex, P["y"] + nd["off"]
                        elif nd["side"] == "bottom":
                            ex, ey = P["x"] + nd["t"] * P["w"], P["y"] + P["h"]
                            nx, ny = ex, P["y"] + P["h"] + nd["off"]
                        elif nd["side"] == "left":
                            ex, ey = P["x"], P["y"] + nd["t"] * P["h"]
                            nx, ny = P["x"] + nd["off"], ey
                        else:
                            ex, ey = P["x"] + P["w"], P["y"] + nd["t"] * P["h"]
                            nx, ny = P["x"] + P["w"] + nd["off"], ey
                        _draw_line_aa(frame, (ex * d, ey * d), (nx * d, ny * d), RED, 1.0 * d, overlay_keep)
                        _draw_circle_aa(frame, nx * d, ny * d, 8.5 * d, WHITE, RED, 1.3 * d, overlay_keep)
                        num_st = self.stamps.render_text_stamp(nd["num"], (INK[0], INK[1], INK[2], 255), "mono", int(round(7.5 * d)))
                        _blend_rgba_onto_rgb(frame, num_st, int(round(nx * d)) - num_st.shape[1] // 2, int(round(ny * d)) - num_st.shape[0] // 2, overlay_keep)

        # 4. Pop-Up Red-Bordered Macro Zoom Callout Cards
        if overlay_keep > 0.01:
            for idx, zc in enumerate(self.zoom_cards):
                if not zc["vis"] or zc["popP"] <= 0.01:
                    continue
                sc = ease_out_back(zc["popP"]) * (0.9 + 0.1 * overlay_keep)
                cx = (zc["x"] + zc["w"] * 0.5) * d
                cy = (zc["y"] + zc["h"] * 0.5) * d
                tx, ty = zc["tx"] * d, zc["ty"] * d

                _draw_line_aa(frame, (cx, cy), (tx, ty), RED, 1.25 * d, overlay_keep)
                _draw_circle_aa(frame, tx, ty, 3.2 * d, WHITE, RED, 1.25 * d, overlay_keep)

                zw_px = max(4, int(round(zc["w"] * d * sc)))
                zh_px = max(4, int(round(zc["h"] * d * sc)))
                zx0 = int(round(cx - zw_px * 0.5))
                zy0 = int(round(cy - zh_px * 0.5))

                # Soft shadow behind card
                _draw_rect_alpha(frame, zx0 + int(3 * d), zy0 + int(6 * d), zw_px, zh_px, (0, 0, 0), 0.24 * overlay_keep)

                crop = self.zoom_crops[idx]
                if crop.shape[0] != zh_px or crop.shape[1] != zw_px:
                    crop_s = np.asarray(Image.fromarray(crop).resize((zw_px, zh_px), Image.Resampling.BILINEAR), dtype=np.uint8)
                else:
                    crop_s = crop

                # Blit crop with overlay_keep alpha
                fx0, fy0 = max(0, zx0), max(0, zy0)
                fx1, fy1 = min(self.vid_w, zx0 + zw_px), min(self.vid_h, zy0 + zh_px)
                if fx1 > fx0 and fy1 > fy0:
                    cs = crop_s[fy0 - zy0 : fy1 - zy0, fx0 - zx0 : fx1 - zx0].astype(np.float32)
                    if overlay_keep >= 0.99:
                        frame[fy0:fy1, fx0:fx1] = cs.astype(np.uint8)
                    else:
                        roi = frame[fy0:fy1, fx0:fx1].astype(np.float32)
                        frame[fy0:fy1, fx0:fx1] = np.clip(cs * overlay_keep + roi * (1.0 - overlay_keep), 0.0, 255.0).astype(np.uint8)

                # Center crosshair inside card
                _draw_line_aa(frame, (cx - 10 * d * sc, cy), (cx + 10 * d * sc, cy), RED, 1.0 * d, 0.55 * overlay_keep)
                _draw_line_aa(frame, (cx, cy - 10 * d * sc), (cx, cy + 10 * d * sc), RED, 1.0 * d, 0.55 * overlay_keep)
                # Red border
                _draw_rect_stroke(frame, zx0, zy0, zw_px, zh_px, RED, max(2, int(round(2.2 * d))), overlay_keep)
                # Top red tag header
                tag_st = self.stamps.render_pill(
                    zc["tag"], (RED[0], RED[1], RED[2], 255), WHITE, "mono",
                    int(round(8.0 * d)), int(round(5 * d)), int(round(14 * d)), 0,
                )
                _blend_rgba_onto_rgb(frame, tag_st, zx0 - int(round(1 * d)), zy0 - tag_st.shape[0], overlay_keep)

        # 5. Real 5-Color Palette Swatches (cached stamps)
        for idx, sw in enumerate(self.swatches):
            if not sw["vis"]:
                continue
            _blend_rgba_onto_rgb(frame, self.swatch_stamps[idx], int(round(sw["x"] * d)), int(round(sw["y"] * d)))

        # 6. Typewriter Lookbook Captions
        for it in self.texts:
            if not it["vis"]:
                continue
            shown_str = it["text"][: it["shown"]]
            if shown_str:
                ts = self.stamps.render_text_stamp(shown_str, it["color"], it["family"], int(round(it["size"] * d)))
                _blend_rgba_onto_rgb(frame, ts, int(round(it["x"] * d)), int(round(it["y"] * d)))
                tw_px = ts.shape[1]
            else:
                tw_px = 0
            if it["editing"] and (int(self.time * 2.8) % 2 == 0):
                _draw_rect_alpha(frame, int(round(it["x"] * d)) + tw_px + int(2 * d), int(round((it["y"] - 1) * d)), int(2 * d), int(14 * d), RED, 1.0)

        # 7. Crimson Composition Guides + Rotating FOCAL LOCK Reticle
        for g in self.guides:
            if not g["vis"] or g["op"] <= 0.01:
                continue
            gw = (1.0 + g["flash"] * 1.1) * d
            if g["axis"] == "x":
                _draw_line_aa(frame, (g["cur"] * d, 0), (g["cur"] * d, self.vid_h), RED, gw, g["op"] * 0.8)
            else:
                _draw_line_aa(frame, (0, g["cur"] * d), (self.vid_w, g["cur"] * d), RED, gw, g["op"] * 0.8)

        if len(self.guides) == 2 and self.guides[0]["vis"] and self.guides[1]["vis"] and self.guides[0]["op"] > 0.15:
            op = min(self.guides[0]["op"], self.guides[1]["op"]) * 0.94
            fx, fy = L["focalX"] * d, L["focalY"] * d
            r_px = 17.0 * d
            rot0 = self.time * 1.1
            # 12 dashed arc segments rotating smoothly
            for k in range(12):
                a0 = rot0 + (k * 2.0 * math.pi / 12.0)
                a1 = a0 + (2.0 * math.pi / 22.0)
                p_a = (fx + math.cos(a0) * r_px, fy + math.sin(a0) * r_px)
                p_b = (fx + math.cos(a1) * r_px, fy + math.sin(a1) * r_px)
                _draw_line_aa(frame, p_a, p_b, RED, 1.4 * d, op)
            _draw_circle_aa(frame, fx, fy, 2.6 * d, RED, None, 1.0, op)
            fl_pill = self.stamps.render_pill(
                "FOCAL LOCK", (RED[0], RED[1], RED[2], 255), WHITE, "mono",
                int(round(8.5 * d)), int(round(6 * d)), int(round(16 * d)), int(round(3 * d)),
            )
            _blend_rgba_onto_rgb(frame, fl_pill, int(round(fx + 21 * d)), int(round(fy - 8 * d)), op)

        # 8. Live Selection Boxes & Dimension/HEX Badges
        ruler_hi_x: list[tuple[float, float]] = []
        ruler_hi_y: list[tuple[float, float]] = []
        badge_budget = 5
        for c in self.cursors:
            if not c["ov"]:
                continue
            for v in c["ov"]():
                if v.get("t") != "box":
                    continue
                b = v["b"]
                col = RED if v.get("color") == "red" else BLUE_SEL
                bx, by, bw, bh = b["x"] * d, b["y"] * d, b["w"] * d, b["h"] * d
                if v.get("rulerLines") and self.rulers["t"] > 0.08 and b["w"] > 10 and b["h"] > 10:
                    _draw_dashed_line_aa(frame, (RULER * d, by + bh * 0.5), (bx, by + bh * 0.5), col, 1.0 * d, self.rulers["t"] * 0.52)
                    _draw_dashed_line_aa(frame, (bx + bw * 0.5, RULER * d), (bx + bw * 0.5, by), col, 1.0 * d, self.rulers["t"] * 0.52)
                    ruler_hi_x.append((b["x"], b["w"]))
                    ruler_hi_y.append((b["y"], b["h"]))
                _draw_rect_stroke(frame, int(round(bx)), int(round(by)), max(1, int(round(bw))), max(1, int(round(bh))), col, max(1, int(round(1.1 * d))), 1.0)
                if v.get("handles"):
                    hs = int(round(5.6 * d))
                    hh = hs // 2
                    for hx, hy in ((bx, by), (bx + bw, by), (bx, by + bh), (bx + bw, by + bh)):
                        _draw_rect_alpha(frame, int(round(hx)) - hh, int(round(hy)) - hh, hs, hs, WHITE, 1.0)
                        _draw_rect_stroke(frame, int(round(hx)) - hh, int(round(hy)) - hh, hs, hs, col, max(1, int(round(1.1 * d))), 1.0)
                if v.get("badge") and b["w"] > 8 and badge_budget > 0:
                    badge_budget -= 1
                    bp = self.stamps.render_pill(
                        str(v["badge"]), (col[0], col[1], col[2], 255), WHITE, "mono",
                        int(round(9.5 * d)), int(round(5 * d)), int(round(16 * d)), int(round(3 * d)),
                    )
                    px_b = int(clamp(bx + bw * 0.5 - bp.shape[1] * 0.5, (RULER + 4) * d, self.vid_w - bp.shape[1] - 4 * d))
                    py_b = int(clamp(by + bh + 7 * d, (RULER + 4) * d, self.vid_h - bp.shape[0] - 4 * d))
                    _blend_rgba_onto_rgb(frame, bp, px_b, py_b)

        # 9. Animated 20px Canvas Rulers
        if self.rulers["t"] > 0.01:
            self._render_rulers(frame, ruler_hi_x, ruler_hi_y)

        # 10. 40+ Multiplayer Cursors + Trails + Name Badges
        show_names = bool(self.cfg.get("show_names", True))
        for c in self.cursors:
            self._render_cursor(frame, c, show_names)

        return frame

    def _render_rulers(self, frame: np.ndarray, hi_x: list[tuple[float, float]], hi_y: list[tuple[float, float]]) -> None:
        t = self.rulers["t"]
        d = self.dpr
        r_px = int(round(RULER * d))
        rb_r, rb_g, rb_b, rb_a = self.theme["rulerBg"]
        rb_col = (int(rb_r), int(rb_g), int(rb_b))

        # Top ruler
        ty0 = int(round((t - 1.0) * r_px))
        _draw_rect_alpha(frame, 0, ty0, self.vid_w, r_px, rb_col, rb_a)
        for rx, rw in hi_x:
            _draw_rect_alpha(frame, int(round(rx * d)), ty0, int(round(rw * d)), r_px, RED, 0.28)
        for x in range(0, int(self.W), 50):
            major = (x % 100 == 0)
            y_tick = ty0 + int(round((12 if major else 15) * d))
            _draw_line_aa(frame, (x * d, y_tick), (x * d, ty0 + r_px), WHITE, 1.0, 0.28)
            if major and x >= RULER:
                ts = self.stamps.render_text_stamp(str(x), (255, 255, 255, 174), "mono", int(round(8.0 * d)))
                _blend_rgba_onto_rgb(frame, ts, int(round((x + 3) * d)), ty0 + int(round(2 * d)))

        # Left ruler
        lx0 = int(round((t - 1.0) * r_px))
        _draw_rect_alpha(frame, lx0, 0, r_px, self.vid_h, rb_col, rb_a)
        for ry, rh in hi_y:
            _draw_rect_alpha(frame, lx0, int(round(ry * d)), r_px, int(round(rh * d)), RED, 0.28)
        for y in range(0, int(self.H), 50):
            major = (y % 100 == 0)
            x_tick = lx0 + int(round((12 if major else 15) * d))
            _draw_line_aa(frame, (x_tick, y * d), (lx0 + r_px, y * d), WHITE, 1.0, 0.28)

        _draw_rect_alpha(frame, 0, 0, r_px, r_px, rb_col, rb_a * t)

    def _render_cursor(self, frame: np.ndarray, c: dict[str, Any], show_names: bool) -> None:
        d = self.dpr
        col = c["color"]

        # Motion trail
        if show_names and len(c["trail"]) >= 2:
            tr = c["trail"]
            n_tr = len(tr)
            for i in range(1, n_tr):
                x0, y0 = tr[i - 1]
                x1, y1 = tr[i]
                dist = math.hypot(x1 - x0, y1 - y0)
                if dist < 0.8 or dist > 170.0:
                    continue
                f = i / float(n_tr)
                _draw_line_aa(frame, (x0 * d, y0 * d), (x1 * d, y1 * d), col, (1.1 + f * 2.5) * d, f * f * 0.44)

        sprite, hx, hy = self.stamps.cursor_sprite(c["shape"], col, c.get("sampleColor"), d)
        ang = c.get("angle", 0.0)
        sc = 1.0 - c.get("press", 0.0) * 0.13
        if abs(ang) > 1.5 or abs(sc - 1.0) > 0.03:
            im = Image.fromarray(sprite, mode="RGBA")
            if abs(sc - 1.0) > 0.03:
                nw = max(4, int(round(im.width * sc)))
                nh = max(4, int(round(im.height * sc)))
                im = im.resize((nw, nh), Image.Resampling.BILINEAR)
                hx *= sc
                hy *= sc
            if abs(ang) > 1.5:
                # Rotate around center, adjusting hotspot
                cx0, cy0 = im.width * 0.5, im.height * 0.5
                dx, dy = hx - cx0, hy - cy0
                rad = math.radians(ang)
                im = im.rotate(-ang, resample=Image.Resampling.BILINEAR, expand=True)
                cx1, cy1 = im.width * 0.5, im.height * 0.5
                hx = cx1 + dx * math.cos(rad) - dy * math.sin(rad)
                hy = cy1 + dx * math.sin(rad) + dy * math.cos(rad)
            sprite = np.asarray(im, dtype=np.uint8)

        _blend_rgba_onto_rgb(frame, sprite, int(round(c["x"] * d - hx)), int(round(c["y"] * d - hy)))

        if show_names and c["showTag"] and not c["leaving"]:
            pill = self.stamps.render_pill(
                c["name"], (col[0], col[1], col[2], 255), WHITE, "mono",
                int(round(9.5 * d)), int(round(5 * d)), int(round(15 * d)), int(round(4 * d)), shadow=True,
            )
            _blend_rgba_onto_rgb(frame, pill, int(round((c["x"] + 13.0) * d)) - 6, int(round((c["y"] + 14.0) * d)) - 6)


def save_keyframes_qa_sheet(out_path: Path, captured: list[tuple[float, str, np.ndarray]]) -> None:
    """Save a crisp 3x2 visual QA contact sheet across all 6 acts."""
    if not captured:
        return
    cols = 3
    rows = (len(captured) + cols - 1) // cols
    thumb_w = 360
    sample_h, sample_w = captured[0][2].shape[:2]
    thumb_h = max(160, int(round(thumb_w * sample_h / float(max(1, sample_w)))))
    gap = 12
    header_h = 28
    sheet_w = cols * thumb_w + (cols + 1) * gap
    sheet_h = rows * (thumb_h + header_h) + (rows + 1) * gap
    sheet = Image.new("RGB", (sheet_w, sheet_h), (18, 20, 28))
    draw = ImageDraw.Draw(sheet)

    for idx, (t_sec, phase, arr) in enumerate(captured):
        r = idx // cols
        c = idx % cols
        x0 = gap + c * (thumb_w + gap)
        y0 = gap + r * (thumb_h + header_h + gap)
        draw.text((x0 + 4, y0 + 6), f"t={t_sec:04.1f}s  {phase}", fill=(235, 240, 255))
        tile_im = Image.fromarray(arr, mode="RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        sheet.paste(tile_im, (x0, y0 + header_h))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG", optimize=True)
