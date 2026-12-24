"""Mix the pilot: the user's recording cut to 20.6 s, plus a synthesised board bed.

Voice: cut, band-limit below 70 Hz, gentle compression, sits on top.
Bed: 50 Hz drone with tremolo (AC), relay clicks at the arrivals, one bell, a noise sweep
for the pull-out. The bed is ducked under the voice by an envelope follower.
"""
import sys
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly

SRC = "/home/rohadi/Projects/tts-narasi/videos/uji-enzo/assets/audio/scene_01.wav"
OUT = "/home/rohadi/Projects/tts-narasi/pilot-circuit/out/mix.wav"
DUR = 20.6
SR = 48000

voice, sr = sf.read(SRC, dtype="float32")
if voice.ndim > 1:
    voice = voice.mean(1)
voice = resample_poly(voice, SR, sr)
voice = voice[: int(DUR * SR)]
n = int(DUR * SR)
voice = np.pad(voice, (0, max(0, n - len(voice))))

# --- voice chain: high-pass, presence lift, soft compression -------------------------------
sos = butter(2, 70, "hp", fs=SR, output="sos")
v = sosfilt(sos, voice)
sos2 = butter(1, [2600, 5200], "bp", fs=SR, output="sos")
v = v + 0.12 * sosfilt(sos2, voice)                       # a little air so it cuts through the drone
thr, ratio = 0.18, 3.0
env = np.abs(v)
k = 1.0 / (1.0 + np.exp(-(env - thr) * 40))
v = v / (1.0 + (ratio - 1.0) * k)
v *= 0.85 / max(1e-6, np.abs(v).max())

# --- bed -----------------------------------------------------------------------------------
t = np.arange(n) / SR
rng = np.random.default_rng(11)
bed = np.zeros(n, dtype=np.float32)

def add(sig, at, gain=1.0):
    i = int(at * SR)
    if i >= n:
        return
    seg = sig[: n - i]
    bed[i : i + len(seg)] += gain * seg

# drone: 50 Hz (mains hum, G1) + fifth + a slow beating upper tone; tremolo = alternating current
drone = (0.55 * np.sin(2 * np.pi * 49.0 * t) +
         0.22 * np.sin(2 * np.pi * 98.0 * t + 0.4) +
         0.12 * np.sin(2 * np.pi * 147.0 * t) +
         0.06 * np.sin(2 * np.pi * 196.5 * t))
trem = 0.72 + 0.28 * np.sin(2 * np.pi * 1.6 * t)
bed += (0.20 * drone * trem).astype(np.float32)
# the drone opens up when the chain starts (5.4 s) and drops for the verdict (14.0 s)
gain_curve = np.ones(n, dtype=np.float32)
gain_curve[int(5.4 * SR):] *= 1.35
gain_curve[int(14.0 * SR):] *= 0.55
bed *= gain_curve

# relay clicks: two transients, a small click and a body thump
def relay():
    L = int(0.22 * SR)
    tt = np.arange(L) / SR
    click = rng.normal(0, 1, L) * np.exp(-tt * 260) * 0.55
    click += np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt * 90) * 0.25
    thump = np.sin(2 * np.pi * 90 * tt) * np.exp(-tt * 26) * 0.35
    return (click + thump).astype(np.float32)

for at in (0.9, 5.7, 6.7, 8.0, 19.0):
    add(relay(), at, 0.7)

# bell at the valuation arrival
L = int(1.6 * SR)
tt = np.arange(L) / SR
bell = sum(a * np.sin(2 * np.pi * f * tt) * np.exp(-tt * d)
           for f, a, d in ((880, 0.20, 3.2), (1320, 0.10, 4.4), (1760, 0.05, 6.0)))
add(bell.astype(np.float32), 8.9, 0.55)

# noise sweep down for the pull-out
L = int(5.0 * SR)
tt = np.arange(L) / SR
noise = rng.normal(0, 1, L)
lo = sosfilt(butter(2, [180, 900], "bp", fs=SR, output="sos"), noise)
sweep = lo * np.hanning(L) ** 1.4 * np.linspace(1.0, 0.15, L)
add(sweep.astype(np.float32), 14.2, 0.16)

# silence: the bed steps down before each silence and back after (two real near-silences)
for a, b, g in ((4.7, 5.7, 0.18), (13.3, 14.0, 0.12)):
    bed[int(a * SR): int(b * SR)] *= g

# --- duck the bed under the voice ----------------------------------------------------------
def envelope(x, ms=90):
    a = np.exp(-1.0 / (ms * SR / 1000))
    e = np.empty_like(x)
    acc = 0.0
    for i, s in enumerate(np.abs(x)):
        acc = a * acc + (1 - a) * s
        e[i] = acc
    return e

# block-wise RMS is enough and much faster
blk = int(0.02 * SR)
nb = int(np.ceil(n / blk))
venv = np.sqrt(np.convolve(v ** 2, np.ones(blk) / blk, mode="same"))
duck = 1.0 / (1.0 + 14.0 * venv)
bed *= duck.astype(np.float32)

mix = v * 1.0 + bed * 0.9
mix *= 0.89 / max(1e-6, np.abs(mix).max())
sf.write(OUT, mix, SR, subtype="PCM_24")
print(f"mix: {DUR}s  voice peak {np.abs(v).max():.2f}  bed rms {np.sqrt((bed**2).mean()):.4f}  mix peak {np.abs(mix).max():.2f}")
