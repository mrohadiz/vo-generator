"""Mix satu scene: suara narator, drone papan, dan event yang jatuh di ketukan rencana.

Resepnya sama dengan pilot-circuit/mix.py: voice di-high-pass 70 Hz + sedikit presence +
kompresi lembut; bed 49 Hz dengan tremolo; relay saat arus tiba; sweep saat kamera menarik
keluar; bed di-duck di bawah suara. Master akhir tetap lewat mux.sh (-14 LUFS).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly

SR = 48000


def _read(path: str | Path) -> np.ndarray:
    x, sr = sf.read(str(path), dtype="float32")
    if x.ndim > 1:
        x = x.mean(1)
    if sr != SR:
        x = resample_poly(x, SR, sr)
    return x.astype(np.float32)


def mix(plan: dict, out_path: str | Path) -> Path:
    dur = float(plan["dur"])
    n = int(round(dur * SR))
    voice = _read(plan["source"]["wav"])[:n]
    voice = np.pad(voice, (0, max(0, n - len(voice))))

    # ---- voice: band-limit, presence, kompresi lembut -------------------------------------
    v = sosfilt(butter(2, 70, "hp", fs=SR, output="sos"), voice)
    air = sosfilt(butter(1, [2600, 5200], "bp", fs=SR, output="sos"), voice)
    v = v + 0.12 * air
    thr, ratio = 0.18, 3.0
    env = np.abs(v)
    k = 1.0 / (1.0 + np.exp(-(env - thr) * 40))
    v = v / (1.0 + (ratio - 1.0) * k)
    v *= 0.85 / max(1e-6, float(np.abs(v).max()))

    # ---- bed: drone papan ------------------------------------------------------------------
    t = np.arange(n) / SR
    rng = np.random.default_rng(11)
    drone = (0.55 * np.sin(2 * np.pi * 49.0 * t) + 0.22 * np.sin(2 * np.pi * 98.0 * t + 0.4) +
             0.12 * np.sin(2 * np.pi * 147.0 * t) + 0.06 * np.sin(2 * np.pi * 196.5 * t))
    trem = 0.72 + 0.28 * np.sin(2 * np.pi * 1.6 * t)
    bed = (0.20 * drone * trem).astype(np.float32)

    # kurva bed mengikuti kamera: menguat saat rantai berjalan, turun saat tarikan akhir
    g = np.ones(n, dtype=np.float32)
    pull = next((c["t0"] for c in plan["camera"] if c.get("move") == "pull_out"), dur - 5)
    g[int(2.4 * SR):] *= 1.3
    g[int(pull * SR):] *= 0.5
    bed *= g

    def add(sig: np.ndarray, at: float, gain: float = 1.0) -> None:
        i = int(at * SR)
        if i >= n:
            return
        seg = sig[: n - i]
        bed[i: i + len(seg)] += gain * seg

    def relay() -> np.ndarray:
        L = int(0.22 * SR)
        tt = np.arange(L) / SR
        click = rng.normal(0, 1, L) * np.exp(-tt * 260) * 0.55
        click += np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt * 90) * 0.25
        return (click + np.sin(2 * np.pi * 90 * tt) * np.exp(-tt * 26) * 0.35).astype(np.float32)

    def bell() -> np.ndarray:
        L = int(1.6 * SR)
        tt = np.arange(L) / SR
        return sum(a * np.sin(2 * np.pi * f * tt) * np.exp(-tt * d)
                   for f, a, d in ((880, 0.20, 3.2), (1320, 0.10, 4.4), (1760, 0.05, 6.0))).astype(np.float32)

    def sweep() -> np.ndarray:
        L = int(2.2 * SR)
        tt = np.arange(L) / SR
        f = 2200 * np.exp(-tt * 1.6) + 120
        ph = 2 * np.pi * np.cumsum(f) / SR
        tone = 0.16 * np.sin(ph) * np.exp(-tt * 1.1)
        noise = rng.normal(0, 1, L) * np.exp(-tt * 2.2) * 0.10
        noise = sosfilt(butter(2, [300, 3000], "bp", fs=SR, output="sos"), noise)
        return (tone + noise).astype(np.float32)

    for e in plan.get("audio") or []:
        kind = e.get("type")
        if kind == "relay":
            add(relay(), float(e["t"]), 0.7)
        elif kind == "ding":
            add(bell(), float(e["t"]), 0.55)
        elif kind == "sweep":
            add(sweep(), float(e["t"]), 0.5)

    # ---- ducking: bed turun saat suara bicara ----------------------------------------------
    win = int(0.10 * SR)
    env_v = np.convolve(np.abs(voice), np.ones(win) / win, mode="same")
    env_v = np.clip(env_v / max(1e-6, float(env_v.max())), 0, 1)
    bed *= (1.0 - 0.62 * env_v)

    master = v + bed
    peak = float(np.abs(master).max())
    if peak > 0.98:
        master *= 0.98 / peak
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), master, SR, subtype="PCM_24")
    print(f"mix: {out} ({len(master) / SR:.2f} dtk)")
    return out
