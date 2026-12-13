#!/usr/bin/env python3
"""Single-command fixed renderer for GridPop Motion Poster.

Pure local offline video & audio renderer with zero external network calls:
- Reads inline JSON via --config-json (or --config / --image shorthand)
- Normalizes source photo orientation & resolution
- Synthesizes deterministic 128 BPM electronic beat + UI foley (or pure UI SFX) WAV track
- Emits a 100% offline HyperFrames HTML/Canvas2D bundle (bundle/index.html + assets/)
- Directly renders 60fps H.264 + AAC MP4 (outputs/final.mp4) and 6-frame QA sheet (work/qa_keyframes.png)
"""
from __future__ import annotations

import argparse
import array
from datetime import datetime
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import wave

try:
    import numpy as np  # type: ignore
    HAS_NUMPY = True
except Exception:
    HAS_NUMPY = False

try:
    from PIL import Image, ImageOps  # type: ignore
    HAS_PIL = True
except Exception:
    HAS_PIL = False

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
SKILL_ROOT = SCRIPT_DIR.parent
ENGINE_JS = SKILL_ROOT / "assets" / "js" / "gridpop-engine.js"
FONTS_DIR = SKILL_ROOT / "assets" / "fonts"

ALLOWED_MODES = {"gridpop", "editorial", "polaroid", "pure"}
ALLOWED_THEMES = {"auto", "lilac", "lemon", "mint", "noir"}
ALLOWED_AUDIO = {"electro", "sfx", "mute"}
ALLOWED_ASPECTS = {"auto", "9:16", "1:1", "16:9"}
ALLOWED_DENSITIES = {"fast", "balanced", "cinema"}
ALLOWED_RENDERERS = {"auto", "python", "hyperframes"}
ALLOWED_TOP_KEYS = {
    "source", "image", "mode", "theme", "audio", "aspect", "density",
    "title", "subtitle", "fps", "duration", "hold_seconds", "speed",
    "seed", "show_names", "focal_point", "date_str", "renderer",
}

ACT_GATES = {
    "boot": 0.0,
    "pixel": 1.4,
    "vector": 4.6,
    "waveA": 8.0,
    "waveB": 10.4,
    "waveC": 13.0,
    "grade": 15.2,
}


class RenderError(ValueError):
    def __init__(self, code: str, message: str, remedy: str = "", details: dict | None = None):
        self.code = code
        self.message = message
        self.remedy = remedy
        self.details = details or {}
        super().__init__(f"{code}: {message}" + (f" {remedy}" if remedy else ""))


def artifact_relative_path(path: Path) -> str | None:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return None


def stage_source_photo(src_path: Path, assets_dir: Path) -> tuple[str, int, int]:
    """Copy (and EXIF-orient if PIL is available) the source image into bundle/assets/."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    if HAS_PIL:
        try:
            with Image.open(src_path) as im:
                im = ImageOps.exif_transpose(im)
                w, h = im.size
                max_side = max(w, h)
                if max_side > 2400:
                    scale = 2400.0 / max_side
                    try:
                        lanczos = Image.Resampling.LANCZOS
                    except AttributeError:
                        lanczos = Image.LANCZOS
                    im = im.resize((max(2, int(round(w * scale))), max(2, int(round(h * scale)))), lanczos)
                    w, h = im.size
                has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
                if has_alpha:
                    out_name = "photo.png"
                    im.convert("RGBA").save(assets_dir / out_name, format="PNG", optimize=True)
                else:
                    out_name = "photo.jpg"
                    im.convert("RGB").save(assets_dir / out_name, format="JPEG", quality=94, subsampling=0)
                return out_name, int(w), int(h)
        except Exception:
            pass

    ext = src_path.suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        ext = ".jpg"
    out_name = f"photo{ext}"
    shutil.copy2(src_path, assets_dir / out_name)
    return out_name, 1080, 1440


def resolve_canvas_size(aspect: str, img_w: int, img_h: int) -> tuple[int, int]:
    if aspect == "9:16":
        return 1080, 1920
    if aspect == "1:1":
        return 1080, 1080
    if aspect == "16:9":
        return 1920, 1080
    if img_h > img_w * 1.05:
        return 1080, 1920
    if img_w > img_h * 1.15:
        return 1920, 1080
    return 1080, 1080


# ---------------------------------------------------------------------------
# Procedural 128 BPM Electronic Beat + Tactile UI Foley WAV Synthesizer
# ---------------------------------------------------------------------------

def _mtof(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def synthesize_audio_wav(wav_path: Path, mode: str, duration: float, seed: int = 20260401) -> None:
    """Synthesize a crisp 44.1 kHz 16-bit stereo PCM WAV synchronized to ACT_GATES."""
    sr = 44100
    n_total = max(sr, int(round(duration * sr)))
    if HAS_NUMPY:
        _synthesize_audio_numpy(wav_path, mode, duration, sr, n_total, seed)
    else:
        _synthesize_audio_stdlib(wav_path, mode, duration, sr, n_total, seed)


def _synthesize_audio_numpy(wav_path: Path, mode: str, duration: float, sr: int, n_total: int, seed: int) -> None:
    rng = np.random.default_rng(seed)
    L = np.zeros(n_total, dtype=np.float32)
    R = np.zeros(n_total, dtype=np.float32)

    def mix(t0: float, sig: np.ndarray, pan: float = 0.0, gain: float = 1.0) -> None:
        i0 = int(round(t0 * sr))
        if i0 >= n_total or len(sig) == 0:
            return
        s0 = 0
        if i0 < 0:
            s0 = -i0
            i0 = 0
        rem = min(len(sig) - s0, n_total - i0)
        if rem <= 0:
            return
        p = max(-0.8, min(0.8, pan))
        gl = gain * math.cos((p + 1.0) * math.pi * 0.25)
        gr = gain * math.sin((p + 1.0) * math.pi * 0.25)
        seg = sig[s0 : s0 + rem]
        L[i0 : i0 + rem] += seg * gl
        R[i0 : i0 + rem] += seg * gr

    def make_kick(vel: float) -> np.ndarray:
        dur = 0.25
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        freq = 34.0 + 111.0 * np.exp(-t * 28.0)
        phase = 2.0 * math.pi * np.cumsum(freq) / sr
        env = np.minimum(1.0, t / 0.003) * np.exp(-t * 14.5)
        click = np.exp(-t * 220.0) * 0.35
        return (np.sin(phase) * env + click * np.sin(2.0 * math.pi * 920.0 * t)) * vel

    def make_noise_burst(dur: float, f_lo: float, f_hi: float, vel: float, decay: float) -> np.ndarray:
        n = max(64, int(sr * dur))
        t = np.arange(n, dtype=np.float32) / sr
        noise = rng.standard_normal(n).astype(np.float32)
        spec = np.fft.rfft(noise)
        freqs = np.fft.rfftfreq(n, d=1.0 / sr)
        mask = (freqs >= f_lo) & (freqs <= f_hi)
        spec *= mask.astype(np.float32)
        filt = np.fft.irfft(spec, n=n).astype(np.float32)
        rms = float(np.sqrt(np.mean(filt * filt)) + 1e-6)
        filt = filt / rms * 0.45
        env = np.minimum(1.0, t / 0.0015) * np.exp(-t * decay)
        return filt * env * vel

    def add_clap(t0: float, vel: float) -> None:
        for idx, off in enumerate((0.0, 0.011, 0.022)):
            dur = 0.14 if idx == 2 else 0.028
            dec = 28.0 if idx == 2 else 95.0
            v = vel * (1.0 if idx == 2 else 0.52)
            mix(t0 + off, make_noise_burst(dur, 900.0, 3400.0, v, dec), pan=(idx - 1) * 0.12)

    def add_hat(t0: float, length: float, vel: float) -> None:
        sig = make_noise_burst(length + 0.015, 7200.0, 15500.0, vel, 1.0 / max(0.012, length * 0.35))
        mix(t0, sig, pan=0.14)

    def add_bass(t0: float, freq: float, vel: float, dur: float) -> None:
        n = max(64, int(sr * (dur + 0.02)))
        t = np.arange(n, dtype=np.float32) / sr
        out = np.zeros(n, dtype=np.float32)
        for h in range(1, 7):
            if freq * h >= sr * 0.45:
                break
            h_env = np.exp(-t * (4.0 + h * 4.5))
            out += (np.sin(2.0 * math.pi * freq * h * t) / h) * h_env
        env = np.minimum(1.0, t / 0.005) * np.exp(-t / max(0.05, dur * 0.65))
        mix(t0, out * env * vel * 0.72, pan=0.0)

    def add_chord(t0: float, midis: list[int], vel: float, dur: float) -> None:
        n = max(64, int(sr * (dur + 0.04)))
        t = np.arange(n, dtype=np.float32) / sr
        env = np.minimum(1.0, t / 0.008) * np.exp(-t / max(0.08, dur * 0.55))
        out_l = np.zeros(n, dtype=np.float32)
        out_r = np.zeros(n, dtype=np.float32)
        for idx, m in enumerate(midis):
            f = _mtof(m)
            det = (idx - len(midis) * 0.5) * 0.0022
            sig = (
                np.sin(2.0 * math.pi * f * (1.0 + det) * t) * 0.65
                + np.sin(2.0 * math.pi * f * 2.0 * (1.0 - det) * t) * 0.25 * np.exp(-t * 6.0)
                + np.sin(2.0 * math.pi * f * 3.0 * t) * 0.12 * np.exp(-t * 10.0)
            )
            pan = -0.35 + (idx / max(1, len(midis) - 1)) * 0.70
            out_l += sig * math.cos((pan + 1.0) * math.pi * 0.25)
            out_r += sig * math.sin((pan + 1.0) * math.pi * 0.25)
        scale = vel / max(1.0, math.sqrt(len(midis))) * 0.65
        i0 = int(round(t0 * sr))
        rem = min(n, n_total - i0)
        if i0 >= 0 and rem > 0:
            L[i0 : i0 + rem] += (out_l[:rem] * env[:rem]) * scale
            R[i0 : i0 + rem] += (out_r[:rem] * env[:rem]) * scale

    def add_tick(t0: float, pan: float, f_center: float, vel: float, length: float) -> None:
        sig = make_noise_burst(length + 0.01, max(200.0, f_center * 0.65), min(16000.0, f_center * 1.45), vel, 1.0 / max(0.004, length * 0.35))
        mix(t0, sig, pan=pan)

    def add_pop_box(t0: float, pan: float) -> None:
        dur = 0.095
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        freq = 340.0 * ((880.0 / 340.0) ** np.minimum(1.0, t / 0.055))
        phase = 2.0 * math.pi * np.cumsum(freq) / sr
        env = np.minimum(1.0, t / 0.005) * np.exp(-t * 36.0)
        mix(t0, np.sin(phase) * env * 0.22, pan=pan)
        add_tick(t0, pan, 4600.0, 0.20, 0.012)

    def add_whoosh(t0: float, dur: float, rising: bool = True, vel: float = 0.16) -> None:
        n = max(64, int(sr * dur))
        t = np.arange(n, dtype=np.float32) / sr
        p = t / max(1e-4, dur)
        noise = rng.standard_normal(n).astype(np.float32)
        k = min(24, max(2, n // 4))
        csum = np.cumsum(np.insert(noise, 0, 0.0))
        smooth = (csum[k:] - csum[:-k]) / k
        smooth = np.pad(smooth, (0, k - 1))
        f_sweep = (280.0 * ((3200.0 / 280.0) ** p)) if rising else (2800.0 * ((360.0 / 2800.0) ** p))
        phase = 2.0 * math.pi * np.cumsum(f_sweep) / sr
        env = np.sin(math.pi * p) ** 1.35
        sig = smooth * np.sin(phase) * env * vel * 3.2
        mix(t0, sig, pan=0.0)

    if mode == "electro":
        bpm = 128.0
        step_dur = 60.0 / bpm / 4.0
        roots = [42, 38, 45, 40]
        step_idx = 0
        while True:
            st = step_idx * step_dur
            if st > min(duration - 0.3, ACT_GATES["grade"] + 2.3):
                break
            bar = step_idx // 16
            step = step_idx % 16
            if st < ACT_GATES["pixel"]:
                tier = 0
            elif st < ACT_GATES["vector"]:
                tier = 1
            elif st < ACT_GATES["waveA"]:
                tier = 2
            elif st < ACT_GATES["waveC"]:
                tier = 3
            elif st < ACT_GATES["grade"]:
                tier = 4
            else:
                tier = 5
            root = roots[bar % 4]

            kick_pat = {0: (0,), 1: (0, 6, 10), 2: (0, 4, 8, 12), 3: (0, 4, 8, 12, 14), 4: (0, 10), 5: (0,)}[tier]
            if step in kick_pat and not (tier == 5 and bar % 2 == 1 and step > 0):
                kvel = 0.78 if tier == 3 else (0.62 if tier == 4 else 0.56)
                mix(st, make_kick(kvel))

            if 1 <= tier <= 4 and step in (4, 12):
                add_clap(st, 0.34 if tier == 3 else 0.24)
            if tier == 2 and st > ACT_GATES["waveA"] - 1.4:
                if step % 2 == 0 or st > ACT_GATES["waveA"] - 0.65:
                    add_clap(st, 0.16 + ((st - (ACT_GATES["waveA"] - 1.4)) / 1.4) * 0.22)

            if tier <= 4:
                is_open = (step in (2, 10)) and tier >= 2
                if (step % 4 == 2) if tier == 0 else (step % 2 == 0 or (tier == 3 and step % 2 == 1)):
                    add_hat(st, 0.082 if is_open else 0.022, 0.15 if step % 4 == 2 else 0.08)

            bass_pat = {0: (), 1: (0, 3, 6, 10, 14), 2: (0, 4, 8, 12), 3: (0, 2, 6, 8, 10, 14), 4: (0, 10), 5: ()}[tier]
            if step in bass_pat:
                oct_jump = 12 if step in (6, 14) else (7 if step == 10 else 0)
                add_bass(st, _mtof(root + oct_jump), 0.28 if tier == 3 else 0.21, 0.22 if step == 0 else 0.13)

            if tier == 3 and step in (0, 6, 12):
                third = 28 if (bar % 4 in (1, 2)) else 27
                add_chord(st, [root + 24, root + third, root + 31, root + 34], 0.18, 0.24)
            elif tier == 1 and step == 0:
                add_chord(st, [root + 24, root + 31], 0.11, 0.18)
            elif tier == 4 and step == 0:
                add_chord(st, [root + 24, root + 31, root + 36], 0.15, 0.55)

            step_idx += 1

    add_whoosh(0.05, 0.50, rising=True, vel=0.14)
    add_tick(0.52, 0.0, 5200.0, 0.28, 0.012)
    add_tick(0.85, -0.25, 4200.0, 0.20, 0.010)
    add_tick(1.02, 0.25, 4200.0, 0.20, 0.010)

    for k in range(18):
        tk = ACT_GATES["pixel"] + 0.08 + k * 0.165
        pan = -0.55 + (k % 6) * 0.22
        add_tick(tk, pan, 3400.0 + (k % 5) * 260.0, 0.16 if mode == "electro" else 0.26, 0.009)

    add_whoosh(ACT_GATES["vector"] + 0.04, 0.65, rising=True, vel=0.15)
    for k in range(14):
        tk = ACT_GATES["vector"] + 0.25 + k * 0.21
        add_tick(tk, math.sin(k * 1.1) * 0.45, 4400.0 + (k % 4) * 320.0, 0.14 if mode == "electro" else 0.24, 0.008)

    add_whoosh(ACT_GATES["waveB"] - 0.35, 0.45, rising=True, vel=0.16)
    add_pop_box(ACT_GATES["waveB"] + 0.26, -0.45)
    add_pop_box(ACT_GATES["waveB"] + 1.06, 0.45)
    for k in range(20):
        tk = ACT_GATES["waveA"] + 0.12 + k * 0.33
        if tk < ACT_GATES["grade"] - 0.15:
            add_tick(tk, math.cos(k * 1.3) * 0.5, 3800.0 + (k % 4) * 350.0, 0.13 if mode == "electro" else 0.22, 0.009)

    add_whoosh(ACT_GATES["grade"] + 0.02, 0.85, rising=True, vel=0.17)
    for k in range(16):
        tk = ACT_GATES["grade"] + 0.36 + k * 0.072
        add_tick(tk, -0.2 + (k / 16.0) * 0.4, 4200.0 + (k % 3) * 500.0, 0.15 if mode == "electro" else 0.25, 0.008)

    shutter_t = ACT_GATES["grade"] + 2.02
    add_tick(shutter_t, 0.0, 4800.0, 0.36, 0.018)
    add_tick(shutter_t + 0.048, 0.0, 2200.0, 0.26, 0.024)
    if mode == "electro":
        mix(shutter_t + 0.04, make_kick(0.65))
        add_chord(shutter_t + 0.04, [66, 69, 73, 76, 81], 0.22, 1.55)

    fade_n = min(int(sr * 0.25), n_total)
    fade = np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    L[-fade_n:] *= fade
    R[-fade_n:] *= fade

    L = np.tanh(L * 1.15)
    R = np.tanh(R * 1.15)
    peak = max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
    target = 0.86
    if peak > target:
        scale = target / peak
        L *= scale
        R *= scale

    interleaved = np.empty(n_total * 2, dtype=np.int16)
    interleaved[0::2] = np.clip(L * 32767.0, -32767, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(R * 32767.0, -32767, 32767).astype(np.int16)

    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(interleaved.tobytes())


def _synthesize_audio_stdlib(wav_path: Path, mode: str, duration: float, sr: int, n_total: int, seed: int) -> None:
    """Pure-Python fallback synthesizer when numpy is unavailable."""
    prng = random.Random(seed)
    buf = [0.0] * n_total

    def add_kick(t0: float, vel: float) -> None:
        i0 = int(t0 * sr)
        n = int(sr * 0.22)
        ph = 0.0
        for k in range(n):
            idx = i0 + k
            if idx >= n_total:
                break
            t = k / sr
            f = 36.0 + 108.0 * math.exp(-t * 28.0)
            ph += 2.0 * math.pi * f / sr
            env = min(1.0, t / 0.003) * math.exp(-t * 15.0)
            buf[idx] += math.sin(ph) * env * vel

    def add_click(t0: float, vel: float, dur: float = 0.014, freq: float = 2800.0) -> None:
        i0 = int(t0 * sr)
        n = int(sr * dur)
        for k in range(n):
            idx = i0 + k
            if idx >= n_total:
                break
            t = k / sr
            env = math.exp(-t / max(0.003, dur * 0.35))
            buf[idx] += (prng.uniform(-1.0, 1.0) * 0.55 + math.sin(2.0 * math.pi * freq * t) * 0.45) * env * vel

    def add_tone(t0: float, freq: float, vel: float, dur: float) -> None:
        i0 = int(t0 * sr)
        n = int(sr * dur)
        w1 = 2.0 * math.pi * freq / sr
        for k in range(n):
            idx = i0 + k
            if idx >= n_total:
                break
            t = k / sr
            env = min(1.0, t / 0.006) * math.exp(-t / max(0.04, dur * 0.55))
            buf[idx] += (math.sin(w1 * k) * 0.7 + math.sin(w1 * 2.0 * k) * 0.25) * env * vel

    if mode == "electro":
        step_dur = 60.0 / 128.0 / 4.0
        roots = [42, 38, 45, 40]
        step_idx = 0
        while True:
            st = step_idx * step_dur
            if st > min(duration - 0.3, ACT_GATES["grade"] + 2.3):
                break
            bar = step_idx // 16
            step = step_idx % 16
            tier = 0 if st < 1.4 else (1 if st < 4.6 else (2 if st < 8.0 else (3 if st < 13.0 else (4 if st < 15.2 else 5))))
            root = roots[bar % 4]
            if step in {0: (0,), 1: (0, 6, 10), 2: (0, 4, 8, 12), 3: (0, 4, 8, 12, 14), 4: (0, 10), 5: (0,)}[tier]:
                add_kick(st, 0.72 if tier == 3 else 0.54)
            if 1 <= tier <= 4 and step in (4, 12):
                add_click(st, 0.28, 0.06, 1500.0)
            if tier <= 4 and (step % 2 == 0):
                add_click(st, 0.09, 0.018, 6500.0)
            if tier in (1, 2, 3) and step in (0, 6, 10):
                add_tone(st, _mtof(root), 0.22, 0.16)
            if tier == 3 and step in (0, 6, 12):
                for m in (root + 24, root + 27, root + 31):
                    add_tone(st, _mtof(m), 0.09, 0.22)
            step_idx += 1

    for k in range(12):
        add_click(1.5 + k * 0.24, 0.16, 0.010, 3800.0)
    add_tone(ACT_GATES["waveB"] + 0.26, 660.0, 0.18, 0.08)
    add_tone(ACT_GATES["waveB"] + 1.06, 740.0, 0.18, 0.08)
    shutter_t = ACT_GATES["grade"] + 2.02
    add_click(shutter_t, 0.34, 0.020, 4600.0)
    add_click(shutter_t + 0.048, 0.24, 0.026, 2200.0)
    if mode == "electro":
        add_kick(shutter_t + 0.04, 0.60)
        for m in (66, 69, 73, 76):
            add_tone(shutter_t + 0.04, _mtof(m), 0.09, 1.3)

    peak = max((abs(x) for x in buf), default=1.0) or 1.0
    scale = min(1.0, 0.85 / peak)
    pcm = array.array("h")
    for x in buf:
        v = max(-32767, min(32767, int(math.tanh(x * scale * 1.1) * 32767)))
        pcm.append(v)
        pcm.append(v)

    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# Offline HyperFrames Bundle Builder
# ---------------------------------------------------------------------------

def build_hyperframes_bundle(bundle_dir: Path, src_path: Path, cfg: dict) -> dict:
    if not ENGINE_JS.is_file():
        raise RenderError("ENGINE_MISSING", f"Canvas engine script not found: {ENGINE_JS}")

    bundle_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = bundle_dir / "assets"
    js_dir = assets_dir / "js"
    js_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ENGINE_JS, js_dir / "gridpop-engine.js")

    photo_name, img_w, img_h = stage_source_photo(src_path, assets_dir)
    vid_w, vid_h = resolve_canvas_size(cfg["aspect"], img_w, img_h)

    audio_rel = None
    if cfg["audio"] != "mute":
        wav_path = assets_dir / "audio.wav"
        synthesize_audio_wav(wav_path, cfg["audio"], cfg["duration"], cfg["seed"])
        audio_rel = "assets/audio.wav"

    bundle_cfg = {
        "imageSrc": f"assets/{photo_name}",
        "fileName": src_path.name,
        "mode": cfg["mode"],
        "theme": cfg["theme"],
        "audio": cfg["audio"],
        "aspect": cfg["aspect"],
        "density": cfg["density"],
        "title": cfg["title"],
        "subtitle": cfg["subtitle"],
        "dateStr": cfg["date_str"],
        "seed": cfg["seed"],
        "showNames": cfg["show_names"],
        "exitOnFinish": True,
        "hideHud": True,
        "speed": cfg["speed"],
        "holdSec": cfg["hold_seconds"],
        "duration": cfg["duration"],
        "exportW": vid_w,
        "exportH": vid_h,
        "exportDpr": 2,
        "hyperframes": True,
    }
    if cfg.get("focal_point"):
        bundle_cfg["focalPoint"] = cfg["focal_point"]

    audio_tag = (
        f'\n  <audio id="bgm" src="{audio_rel}" data-start="0" data-duration="{cfg["duration"]:.2f}"></audio>'
        if audio_rel
        else ""
    )
    cfg_json = json.dumps(bundle_cfg, ensure_ascii=False).replace("</", "<\\/")
    html_out = (
        "<!doctype html>\n"
        '<html lang="zh-CN">\n'
        "<head>\n"
        '<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0" />\n'
        "<title>GridPop Motion Poster</title>\n"
        "<style>\n"
        "  * { box-sizing: border-box; margin: 0; padding: 0; }\n"
        "  html, body { width: 100%; height: 100%; overflow: hidden; background: #08090f; }\n"
        "  #root { position: fixed; inset: 0; display: flex; align-items: center; justify-content: center; background: #08090f; overflow: hidden; }\n"
        "  #stage { display: block; width: 100%; height: 100%; }\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        f'<div id="root" data-composition-id="gridpop-poster" data-width="{vid_w}" data-height="{vid_h}" data-start="0" data-duration="{cfg["duration"]:.2f}">\n'
        f'  <img id="source-photo" src="assets/{photo_name}" alt="" style="display:none" />\n'
        f'  <canvas id="stage"></canvas>{audio_tag}\n'
        "</div>\n"
        f"<script>window.__GRIDPOP_CONFIG__ = {cfg_json};</script>\n"
        '<script src="assets/js/gridpop-engine.js"></script>\n'
        "</body>\n"
        "</html>\n"
    )

    if "://" in html_out:
        raise RenderError("EXTERNAL_URL_FORBIDDEN", "Generated offline bundle contained an external scheme.")

    index_path = bundle_dir / "index.html"
    index_path.write_text(html_out, encoding="utf-8")

    hf_meta = {
        "name": "gridpop-poster",
        "version": "2.0.0",
        "entry": "index.html",
        "width": vid_w,
        "height": vid_h,
        "fps": cfg["fps"],
        "duration": cfg["duration"],
    }
    (bundle_dir / "hyperframes.json").write_text(json.dumps(hf_meta, indent=2), encoding="utf-8")

    return {
        "entry_html": index_path,
        "audio_wav": (assets_dir / "audio.wav") if audio_rel else None,
        "canvas": [vid_w, vid_h],
        "source_size": [img_w, img_h],
    }


def validate_and_normalize_config(raw: dict, base_dir: Path) -> tuple[dict, Path]:
    if not isinstance(raw, dict):
        raise RenderError("INVALID_CONFIG", "Config must be a JSON object.")
    unknown = set(raw.keys()) - ALLOWED_TOP_KEYS
    if unknown:
        raise RenderError("INVALID_CONFIG", f"Unknown config keys: {sorted(unknown)}")

    src_raw = str(raw.get("source") or raw.get("image") or "").strip()
    if not src_raw:
        raise RenderError("FILE_NOT_FOUND", "Missing required 'source' image path.", "Pass the local path to the input image.")
    src_path = Path(src_raw).expanduser()
    src_path = (base_dir / src_path).resolve() if not src_path.is_absolute() else src_path.resolve()
    if not src_path.is_file():
        raise RenderError("FILE_NOT_FOUND", f"Source image not found: {src_raw}", "Check the input image file path.")

    mode = str(raw.get("mode", "gridpop")).strip().lower()
    if mode not in ALLOWED_MODES:
        raise RenderError("INVALID_CONFIG", f"Invalid mode {mode!r}; expected one of {sorted(ALLOWED_MODES)}.")
    if mode == "editorial":
        mode = "gridpop"

    theme = str(raw.get("theme", "auto")).strip().lower()
    if theme not in ALLOWED_THEMES:
        raise RenderError("INVALID_CONFIG", f"Invalid theme {theme!r}; expected one of {sorted(ALLOWED_THEMES)}.")

    audio = str(raw.get("audio", "electro")).strip().lower()
    if audio not in ALLOWED_AUDIO:
        raise RenderError("INVALID_CONFIG", f"Invalid audio {audio!r}; expected one of {sorted(ALLOWED_AUDIO)}.")

    aspect = str(raw.get("aspect", "auto")).strip().lower()
    if aspect not in ALLOWED_ASPECTS:
        raise RenderError("INVALID_CONFIG", f"Invalid aspect {aspect!r}; expected one of {sorted(ALLOWED_ASPECTS)}.")

    density = str(raw.get("density", "balanced")).strip().lower()
    if density not in ALLOWED_DENSITIES:
        raise RenderError("INVALID_CONFIG", f"Invalid density {density!r}; expected one of {sorted(ALLOWED_DENSITIES)}.")

    renderer = str(raw.get("renderer", "auto")).strip().lower()
    if renderer not in ALLOWED_RENDERERS:
        raise RenderError("INVALID_CONFIG", f"Invalid renderer {renderer!r}; expected one of {sorted(ALLOWED_RENDERERS)}.")

    fps = int(raw.get("fps", 60))
    if not (24 <= fps <= 60):
        raise RenderError("INVALID_CONFIG", f"fps must be 24..60, got {fps}.")

    duration = float(raw.get("duration", 19.5))
    if not (14.0 <= duration <= 24.0):
        raise RenderError("INVALID_CONFIG", f"duration must be 14.0..24.0, got {duration}.")

    focal_point = None
    if raw.get("focal_point") is not None:
        fp = raw["focal_point"]
        if isinstance(fp, dict) and "nx" in fp and "ny" in fp:
            focal_point = {
                "nx": max(0.1, min(0.9, float(fp["nx"]))),
                "ny": max(0.1, min(0.9, float(fp["ny"]))),
            }

    cfg = {
        "mode": mode,
        "theme": theme,
        "audio": audio,
        "aspect": aspect,
        "density": density,
        "title": str(raw.get("title", "") or "").strip()[:40],
        "subtitle": str(raw.get("subtitle", "") or "").strip()[:60],
        "fps": fps,
        "duration": duration,
        "hold_seconds": float(raw.get("hold_seconds", 1.8)),
        "speed": float(raw.get("speed", 1.0)),
        "seed": int(raw.get("seed", 20260401)),
        "show_names": bool(raw.get("show_names", True)),
        "date_str": str(raw.get("date_str", "") or "").strip() or datetime.now().strftime("%Y.%m.%d"),
        "focal_point": focal_point,
        "renderer": renderer,
    }
    return cfg, src_path


def locate_ffmpeg() -> str | None:
    env_bin = os.environ.get("FFMPEG_BINARY") or os.environ.get("FFMPEG_PATH")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in ("/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/opt/homebrew/bin/ffmpeg"):
        if Path(cand).is_file():
            return cand
    try:
        import imageio_ffmpeg  # type: ignore
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass
    return None


def _render_mp4_with_python_engine(
    src_staged: Path,
    file_name: str,
    vid_w: int,
    vid_h: int,
    cfg: dict,
    audio_wav: Path | None,
    final_mp4_path: Path,
    qa_keyframes_path: Path,
    ffmpeg_bin: str | None,
) -> dict:
    """Run the deterministic 6-act Python Canvas engine and encode MP4 via ffmpeg."""
    import gridpop_engine as gpe

    with Image.open(src_staged) as im:
        src_rgb = ImageOps.exif_transpose(im).convert("RGB")

    engine = gpe.GridPopRenderer(src_rgb, vid_w, vid_h, cfg, FONTS_DIR, file_name=file_name)
    fps = int(cfg["fps"])
    dur = float(cfg["duration"])
    total_frames = max(1, int(round(dur * fps)))

    qa_times = [1.0, 3.6, 6.8, 11.8, 16.0, min(dur - 0.5, 18.7)]
    qa_indices = {min(total_frames - 1, max(0, int(round(qt * fps)))): qt for qt in qa_times}
    captured: list[tuple[float, str, "np.ndarray"]] = []

    if ffmpeg_bin is None or cfg.get("renderer") == "hyperframes":
        # Fast QA keyframe capture only (no video encode) when falling back to HyperFrames
        sim_steps = 0
        dt_sim = 1.0 / 60.0
        for qt in qa_times:
            target_step = int(round(qt * 60.0))
            while sim_steps < target_step:
                engine.step(dt_sim)
                sim_steps += 1
            captured.append((qt, engine.phase_code, engine.render_frame()))
        gpe.save_keyframes_qa_sheet(qa_keyframes_path, captured)
        return {"encoded": False, "theme": engine.theme["name"], "tasks_total": len(engine.tasks)}

    final_mp4_path.parent.mkdir(parents=True, exist_ok=True)
    ff_cmd = [
        ffmpeg_bin, "-y",
        "-loglevel", "error",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{vid_w}x{vid_h}",
        "-pix_fmt", "rgb24",
        "-r", str(fps),
        "-i", "-",
    ]
    if audio_wav is not None and audio_wav.is_file():
        ff_cmd += ["-i", str(audio_wav), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    else:
        ff_cmd += ["-an"]
    ff_cmd += [
        "-vcodec", "libx264",
        "-preset", "veryfast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(final_mp4_path),
    ]

    ff_log_path = qa_keyframes_path.parent / "ffmpeg.log"
    ff_log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(ff_log_path, "wb") as ff_err:
        proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_err)
        assert proc.stdin is not None
        dt_sim = 1.0 / 60.0
        sim_steps = 0
        try:
            for f_idx in range(total_frames):
                target_step = int(round((f_idx / float(fps)) * 60.0))
                while sim_steps < target_step:
                    engine.step(dt_sim)
                    sim_steps += 1
                rgb_frame = engine.render_frame()
                if f_idx in qa_indices:
                    captured.append((qa_indices[f_idx], engine.phase_code, rgb_frame.copy()))
                proc.stdin.write(rgb_frame.tobytes())
            proc.stdin.close()
            ret = proc.wait()
        except Exception as exc:
            proc.kill()
            raise RenderError("VIDEO_ENCODE_FAILED", f"FFmpeg video encoding failed: {exc}") from exc

    if ret != 0 or not final_mp4_path.is_file() or final_mp4_path.stat().st_size < 1024:
        err_msg = ff_log_path.read_text(encoding="utf-8", errors="replace")[-400:] if ff_log_path.is_file() else ""
        raise RenderError("VIDEO_ENCODE_FAILED", f"FFmpeg exited with code {ret}: {err_msg}")

    gpe.save_keyframes_qa_sheet(qa_keyframes_path, captured)
    return {
        "encoded": True,
        "theme": engine.theme["name"],
        "tasks_total": len(engine.tasks),
        "tasks_done": engine.done_count,
        "complete": engine.complete,
        "final_cursors": len(engine.cursors),
    }


def run_pipeline(cfg: dict, src_path: Path, out_dir: Path) -> tuple[dict, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle_dir = out_dir / "bundle"
    work_dir = out_dir / "work"
    outputs_dir = out_dir / "outputs"
    work_dir.mkdir(parents=True, exist_ok=True)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    bundle_meta = build_hyperframes_bundle(bundle_dir, src_path, cfg)
    vid_w, vid_h = bundle_meta["canvas"]
    qa_keyframes_path = work_dir / "qa_keyframes.png"
    final_mp4_path = outputs_dir / "final.mp4"

    staged_photo = bundle_dir / "assets" / ("photo.png" if (bundle_dir / "assets" / "photo.png").is_file() else "photo.jpg")
    if not staged_photo.is_file():
        staged_photo = src_path

    ffmpeg_bin = locate_ffmpeg()
    use_python_direct = (cfg.get("renderer", "auto") != "hyperframes") and HAS_PIL and HAS_NUMPY and (ffmpeg_bin is not None)

    py_meta: dict = {"encoded": False}
    if HAS_PIL and HAS_NUMPY:
        py_meta = _render_mp4_with_python_engine(
            staged_photo,
            src_path.name,
            vid_w,
            vid_h,
            cfg,
            bundle_meta["audio_wav"],
            final_mp4_path,
            qa_keyframes_path,
            ffmpeg_bin if use_python_direct else None,
        )

    if py_meta.get("encoded"):
        report = {
            "status": "success",
            "artifact": {
                "path": str(final_mp4_path),
                "relative_path": artifact_relative_path(final_mp4_path),
                "format": "mp4",
                "canvas": [vid_w, vid_h],
                "fps": cfg["fps"],
                "duration": cfg["duration"],
                "bytes": final_mp4_path.stat().st_size,
            },
            "qa": {
                "keyframes_sheet": str(qa_keyframes_path),
                "keyframes_relative_path": artifact_relative_path(qa_keyframes_path),
            },
            "bundle": {
                "path": str(bundle_dir),
                "relative_path": artifact_relative_path(bundle_dir),
                "entry_html": str(bundle_meta["entry_html"]),
            },
            "composition": {
                "mode": cfg["mode"],
                "theme": py_meta.get("theme", cfg["theme"]),
                "audio": cfg["audio"],
                "aspect": cfg["aspect"],
                "title": cfg["title"],
                "source_size": bundle_meta["source_size"],
            },
            "checks": {
                "external_network_urls": 0,
                "offline_only": True,
                "deterministic_seed": cfg["seed"],
                "audio_wav_ready": bundle_meta["audio_wav"] is not None,
                "tasks_done": py_meta.get("tasks_done"),
                "tasks_total": py_meta.get("tasks_total"),
                "complete": py_meta.get("complete"),
                "final_cursors": py_meta.get("final_cursors"),
            },
            "visual_review": "not_performed",
        }
        (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report, 0

    report = {
        "status": "needs_hyperframes_render",
        "bundle": {
            "path": str(bundle_dir),
            "relative_path": artifact_relative_path(bundle_dir),
            "entry_html": str(bundle_meta["entry_html"]),
            "audio_wav": str(bundle_meta["audio_wav"]) if bundle_meta["audio_wav"] else None,
        },
        "render_params": {
            "Video": {"Quality": "standard"},
            "Output": {"Format": "mp4", "Fps": cfg["fps"]},
        },
        "qa": {
            "keyframes_sheet": str(qa_keyframes_path) if qa_keyframes_path.is_file() else None,
            "keyframes_relative_path": artifact_relative_path(qa_keyframes_path) if qa_keyframes_path.is_file() else None,
        },
        "video": {
            "format": "mp4",
            "width": vid_w,
            "height": vid_h,
            "fps": cfg["fps"],
            "duration": cfg["duration"],
        },
        "composition": {
            "mode": cfg["mode"],
            "theme": py_meta.get("theme", cfg["theme"]),
            "audio": cfg["audio"],
            "aspect": cfg["aspect"],
            "title": cfg["title"],
            "source_size": bundle_meta["source_size"],
        },
        "checks": {
            "external_network_urls": 0,
            "offline_only": True,
            "deterministic_seed": cfg["seed"],
            "audio_wav_ready": bundle_meta["audio_wav"] is not None,
        },
        "visual_review": "not_performed",
    }
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report, 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Build offline video project bundle for GridPop Motion Poster.")
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument("--config-json", help="Inline JSON configuration object")
    parser.add_argument("--config", help="Path to JSON configuration file")
    parser.add_argument("--image", help="Input image path (shorthand alternative to --config-json)")
    parser.add_argument("--mode", default="gridpop", help="gridpop | polaroid | pure")
    parser.add_argument("--theme", default="auto", help="auto | lilac | lemon | mint | noir")
    parser.add_argument("--audio", default="electro", help="electro | sfx | mute")
    parser.add_argument("--aspect", default="auto", help="auto | 9:16 | 1:1 | 16:9")
    parser.add_argument("--density", default="balanced", help="fast | balanced | cinema")
    parser.add_argument("--title", default="", help="Optional lookbook title")
    parser.add_argument("--subtitle", default="", help="Optional lookbook subtitle")
    parser.add_argument("--fps", type=int, default=60, help="Output fps (24-60)")
    parser.add_argument("--duration", type=float, default=19.5, help="Output duration in seconds")
    parser.add_argument("--renderer", default="auto", help="auto | python | hyperframes")
    args = parser.parse_args()

    out_dir = Path(args.out).expanduser()
    out_dir = out_dir.resolve() if out_dir.is_absolute() else (Path.cwd() / out_dir).resolve()

    try:
        if args.config_json is not None:
            try:
                raw_data = json.loads(args.config_json)
            except ValueError as exc:
                raise RenderError("INVALID_CONFIG", f"Malformed --config-json: {exc}", "Pass a valid JSON object.") from exc
            base_dir = Path.cwd()
        elif args.config is not None:
            cfg_path = Path(args.config).expanduser().resolve()
            raw_text, base_dir = cfg_path.read_text(encoding="utf-8"), cfg_path.parent
            try:
                raw_data = json.loads(raw_text)
            except ValueError as exc:
                raise RenderError("INVALID_CONFIG", f"Malformed JSON config: {exc}") from exc
        elif args.image is not None:
            raw_data = {
                "source": args.image,
                "mode": args.mode,
                "theme": args.theme,
                "audio": args.audio,
                "aspect": args.aspect,
                "density": args.density,
                "title": args.title,
                "subtitle": args.subtitle,
                "fps": args.fps,
                "duration": args.duration,
                "renderer": args.renderer,
            }
            base_dir = Path.cwd()
        else:
            raise RenderError("INVALID_CONFIG", "Provide --image, --config-json, or --config.")

        cfg, src_path = validate_and_normalize_config(raw_data, base_dir)
        result, code = run_pipeline(cfg, src_path, out_dir)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(code)
    except RenderError as err:
        fail_payload = {
            "status": "failed",
            "error": {
                "code": err.code,
                "message": err.message,
                "remedy": err.remedy,
                "details": err.details,
            },
        }
        print(json.dumps(fail_payload, ensure_ascii=False, indent=2))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
