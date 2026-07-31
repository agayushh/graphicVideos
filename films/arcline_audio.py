#!/usr/bin/env python3
"""Procedural soundtrack for arcline.py — 120 BPM, C minor, every sound on the picture's grid."""
import numpy as np, os
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile

SR, DUR = 44100, 20.6
N = int(SR * DUR)
rng = np.random.default_rng(5)
dry = np.zeros((N, 2)); send = np.zeros((N, 2))

def place(buf, sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N or i < 0: return
    sig = sig[: N - i]
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[i:i + len(sig), 0] += sig * gain * l * 1.414
    buf[i:i + len(sig), 1] += sig * gain * r * 1.414

def both(sig, t0, g, gs, pan=0.0): place(dry, sig, t0, g, pan); place(send, sig, t0, gs, pan)
def tt(d): return np.arange(int(d * SR)) / SR
def hp(x, f, o=2): return sosfilt(butter(o, f, "hp", fs=SR, output="sos"), x)
def lp(x, f, o=2): return sosfilt(butter(o, f, "lp", fs=SR, output="sos"), x)
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], "bp", fs=SR, output="sos"), x)
def note(n): return 440 * 2 ** ((n - 69) / 12)

def kick(d=0.5, f0=155, f1=45, k=30, dec=7):
    t = tt(d); f = f1 + (f0 - f1) * np.exp(-t * k)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * dec)
    return np.tanh((s + hp(rng.normal(0, 1, len(t)), 2500) * np.exp(-t * 400) * 0.3) * 1.7)

def hat(d=0.07, dec=75): t = tt(d); return hp(rng.normal(0, 1, len(t)), 7500, 4) * np.exp(-t * dec)

def clap(dec=14):
    t = tt(0.4); n = bp(rng.normal(0, 1, len(t)), 900, 4500); env = np.zeros_like(t)
    for o in (0, 0.01, 0.021):
        env += np.where(t >= o, np.exp(-(t - o) * (65 if o < 0.02 else dec)), 0)
    return n * env * 0.6

def bass(f, d=0.22):
    t = tt(d); s = sum(np.sin(2 * np.pi * f * h * t) / h for h in range(1, 8))
    return lp(s, 700) * np.minimum(1, t * 250) * np.exp(-t * 6)

def pluck(f, d=0.45, dec=10):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.1 * np.sin(6 * np.pi * f * t)) \
        * np.exp(-t * dec) * np.minimum(1, t * 500)

def bell(f, d=2.5):
    t = tt(d)
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * k) for a, r, k in
               [(1, 1, 1.5), (0.45, 2.76, 3.2), (0.22, 5.4, 6), (0.1, 8.9, 9)]) * np.minimum(1, t * 400)

def bloop(f0, f1, d=0.18):
    t = tt(d); f = f0 * (f1 / f0) ** (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) ** 0.6

def click(): t = tt(0.03); return bp(rng.normal(0, 1, len(t)), 2000, 6000) * np.exp(-t * 300)

def sweep_noise(d, f_lo, f_hi, shape=2.0):
    n = int(d * SR); x = rng.normal(0, 1, n); u = np.linspace(0, 1, n)
    a = 1 - np.exp(-2 * np.pi * (f_lo * (f_hi / f_lo) ** (u ** shape)) / SR)
    y = np.zeros(n); s = 0.0
    for i in range(n): s += a[i] * (x[i] - s); y[i] = s
    return y, u

def whoosh(d, lo=250, hi=7500):
    y, u = sweep_noise(d, lo, hi); return y * u ** 2.2 * np.minimum(1, (1 - u) * 50 + 1e-4)

def riser(d, f0=160, f1=1400):
    t = tt(d); u = t / d; f = f0 * (f1 / f0) ** (u ** 1.6)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25 + whoosh(d, 400, 9500) * 1.1) * u ** 1.4

def hit():
    t = tt(1.2)
    sub = np.sin(2 * np.pi * np.cumsum(40 + 120 * np.exp(-t * 20)) / SR) * np.exp(-t * 3)
    return np.tanh((sub + lp(rng.normal(0, 1, len(t)), 3000) * np.exp(-t * 9) * 0.7) * 1.5)

def impact():
    t = tt(2.8)
    sub = np.sin(2 * np.pi * np.cumsum(30 + 100 * np.exp(-t * 9)) / SR) * np.exp(-t * 1.5)
    return np.tanh((sub * 1.3 + lp(rng.normal(0, 1, len(t)), 2000) * np.exp(-t * 4.5) * 0.6) * 1.4)

# Cm – Ab – Eb – Bb
CH = [[60, 63, 67, 72], [56, 60, 63, 68], [51, 58, 63, 67], [58, 62, 65, 70]]
ROOT = [36, 32, 39, 34]
def ci(t): return int(t // 2) % 4
T = np.arange(N) / SR

# ── pad ──
pad = np.zeros(N)
for bar in range(8):
    t0 = bar * 2.0
    if t0 >= 15.5: break
    seg = tt(2.3); env = np.minimum(1, seg / 0.2) * np.minimum(1, (2.3 - seg) / 0.3)
    s = sum(np.sin(2 * np.pi * note(n) * (1 + dt) * seg + ph) for n in CH[bar % 4]
            for dt, ph in ((0, 0), (0.005, 1.1), (-0.005, 2.3)))
    i = int(t0 * SR); pad[i:i + len(seg)] += (s * env)[: N - i]
seg = tt(4.0); s = sum(np.sin(2 * np.pi * note(n) * (1 + dt) * seg) for n in (36, 48, 55, 62, 63, 70)
                       for dt in (0, 0.003, -0.003))
i = int(16.62 * SR); pad[i:i + len(seg)] += (s * np.minimum(1, seg / 0.03) * np.exp(-seg * 0.55))[: N - i]
pad = lp(pad, 1500) * 0.032
vol = np.interp(T, [0, 1.5, 5, 15.2, 15.5, 16.6, 16.62, 20.6], [0.4, .8, 1, 1, .3, .6, 1.3, 0])
duck = np.ones(N)
for b in np.arange(5.0, 13.0, 0.5):
    i = int(b * SR); L = int(0.35 * SR); duck[i:i + L] *= 1 - 0.6 * np.exp(-np.arange(L) / SR * 9)
both(pad * vol * duck, 0, 0.8, 0.6)
drone = np.sin(2 * np.pi * note(36) * T) * 0.05 * np.interp(T, [0, 1, 2.4, 2.5], [0, 1, 1, 0])
place(dry, drone, 0)

# ── 1 · chaos (0–2.5): data chatter, then snap to grid ──
for k in range(70):
    tk = rng.uniform(0.05, 2.0)
    place(dry, bloop(note(rng.integers(84, 100)), note(rng.integers(84, 100)), 0.03), tk, 0.025,
          rng.uniform(-0.9, 0.9))
both(pluck(note(72), 1.0, 5), 0.2, 0.12, 0.1); both(pluck(note(79), 1.0, 5), 0.65, 0.12, 0.1)
rv, u = sweep_noise(0.6, 6000, 300, 1.0); place(dry, rv * u ** 2, 1.85, 0.25)
place(dry, kick(), 2.45, 0.8); both(click(), 2.45, 0.5, 0.2); both(bell(note(84), 1.5), 2.45, 0.06, 0.08)

# ── 2 · merge (2.5–5.0): half-time, blob bloops ──
for b in (3.0, 3.5, 4.0, 4.5): place(dry, kick(), b, 0.6)
for b in (3.5, 4.5): both(clap(), b, 0.3, 0.15)
for b in np.arange(2.75, 5.0, 0.5): place(dry, hat(), b, 0.1, 0.3)
for k in range(9): place(dry, bloop(note(70 + k), note(82 + k), 0.12), 2.47 + k * 0.03, 0.06, -0.8 + k * 0.2)
for tk, n in ((3.4, 67), (3.75, 70), (4.05, 72), (4.3, 75)): both(bloop(note(n + 12), note(n), 0.25), tk, 0.12, 0.1)
place(dry, riser(0.65, 200, 1600), 4.4, 0.35); place(dry, whoosh(0.6), 4.55, 0.3)

# ── 3 · product (5.0–9.75): full groove + UI foley ──
for b in np.arange(5.0, 12.5, 0.5): place(dry, kick(), b, 0.75)
for b in np.arange(5.25, 12.5, 0.5): place(dry, hat(), b, 0.13, 0.25)
for b in np.arange(5.5, 12.5, 1.0): both(clap(), b, 0.38, 0.18, -0.05)
for b in np.arange(9.75, 12.5, 0.125): place(dry, hat(0.03, 140), b, 0.045, -0.4)
for e in np.arange(5.0, 12.5, 0.25):
    q = int(round(e * 4))
    if q % 2 == 0 and q % 8 != 0 and rng.random() < 0.5: continue
    place(dry, bass(note(ROOT[ci(e)])), e, 0.32)
both(whoosh(0.35, 400, 6000), 5.0, 0.15, 0.08)
for tk in (5.95, 6.45): both(bloop(220, 110, 0.12), tk, 0.25, 0.05); place(dry, whoosh(0.3, 800, 7000), tk - 0.2, 0.1)
for k, tk in enumerate(np.arange(6.8, 7.8, 0.045)): place(dry, click(), tk, 0.06 * (1 - k / 25), 0.3)
for i in range(12): place(dry, bloop(note(88 + i % 5), note(94 + i % 5), 0.05), 6.9 + i * 0.045, 0.04, 0.6)
both(click(), 8.15, 0.6, 0.15); place(dry, kick(0.2, 300, 120, 50, 30), 8.15, 0.2)
both(bell(note(79), 1.6), 8.38, 0.1, 0.12, -0.2); both(bell(note(84), 1.8), 8.48, 0.1, 0.12, 0.2)
for i in range(4): place(dry, pluck(note(91), 0.15, 25), 8.32 + i * 0.07, 0.05, -0.6 + i * 0.4)
place(dry, whoosh(0.6, 200, 8000), 9.15, 0.38); place(dry, kick(0.8, 70, 30, 10, 3), 9.75, 0.45)

# ── 4 · global (9.75–12.5): arp shimmer + node pings ──
seq = [0, 2, 1, 3, 2, 3, 1, 0]
for k, e in enumerate(np.arange(9.75, 12.5, 0.125)):
    n = CH[ci(e)][seq[k % 8]] + 12; pan = -0.5 if k % 2 else 0.5
    place(dry, pluck(note(n)), e, 0.05, pan); place(dry, pluck(note(n)), e + 0.375, 0.02, -pan)
    place(send, pluck(note(n)), e, 0.04)
for k in range(16):
    both(bloop(note(96), note(91), 0.08), 10.2 + k * 0.1, 0.035, 0.05, rng.uniform(-0.8, 0.8))
place(dry, riser(0.5, 300, 2000), 12.5, 0.4)

# ── 5 · kinetic (13.0–15.5) ──
for tk in (13.0, 13.5, 14.0):
    both(hit(), tk, 0.9, 0.35); both(clap(8), tk, 0.45, 0.25); place(dry, kick(), tk, 0.7)
for tk, n in ((13.0, 72), (13.5, 75), (14.0, 79)): both(pluck(note(n), 0.5, 6), tk, 0.12, 0.12)
both(hit(), 14.5, 0.5, 0.3)
roll = np.concatenate([np.arange(14.5, 15.0, 0.125), np.arange(15.0, 15.25, 0.0625), np.arange(15.25, 15.45, 0.03125)])
for k, tk in enumerate(roll): place(dry, clap(30), tk, 0.08 + 0.2 * k / len(roll))
rv, u = sweep_noise(0.35, 8000, 400, 1.0); place(dry, rv * u ** 1.5, 15.15, 0.3)

# ── 6 · reveal (15.5–20) ──
sw, u = sweep_noise(1.1, 300, 5000, 1.3)
swirl = sw * u ** 1.3 * (0.6 + 0.4 * np.sin(2 * np.pi * (4 + 12 * u) * u))
place(dry, swirl, 15.5, 0.35, -0.3); place(dry, riser(1.1, 120, 1800), 15.5, 0.35, 0.3)
both(impact(), 16.62, 1.0, 0.45); both(clap(6), 16.62, 0.4, 0.3); place(send, hat(1.5, 2.2), 16.62, 0.15)
for k in range(7): place(dry, click(), 17.15 + k * 0.04, 0.15, -0.6 + k * 0.2)
both(bloop(note(79), note(91), 0.15), 17.3, 0.2, 0.15)
both(bell(note(84), 3.0), 17.75, 0.1, 0.14, -0.2); both(bell(note(91), 2.6), 17.95, 0.07, 0.12, 0.2)
both(bloop(note(72), note(84), 0.12), 18.3, 0.18, 0.12); both(click(), 18.3, 0.3, 0.1)

# ── reverb + master ──
irt = tt(2.2)
ir = np.stack([lp(rng.normal(0, 1, len(irt)) * np.exp(-irt * 2.8), 6500) for _ in range(2)], 1)
wet = np.stack([fftconvolve(send[:, c], ir[:, c])[:N] for c in range(2)], 1)
wet /= np.max(np.abs(wet)) + 1e-9
mix = dry + wet * 0.22 * np.max(np.abs(dry))
mix = hp(mix.T, 25).T
mix = np.tanh(mix / np.max(np.abs(mix)) * 1.6) / np.tanh(1.6)
mix *= np.interp(T, [0, 19.3, 20.4], [1, 1, 0])[:, None] * 0.89
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arcline_audio.wav")
wavfile.write(out, SR, (mix * 32767).astype(np.int16)); print("wrote", out)
