#!/usr/bin/env python3
"""Procedural soundtrack for reel.py — 120 BPM, cut-synced. Writes reel_audio.wav"""
import numpy as np, os
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile

SR, DUR = 44100, 32.6
N = int(SR * DUR)
rng = np.random.default_rng(11)
dry = np.zeros((N, 2)); send = np.zeros((N, 2))   # send -> reverb bus

def place(buf, sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N: return
    sig = sig[: N - i]
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[i:i + len(sig), 0] += sig * gain * l * 1.414
    buf[i:i + len(sig), 1] += sig * gain * r * 1.414

def tt(d): return np.arange(int(d * SR)) / SR
def hp(x, f, o=2): return sosfilt(butter(o, f, "hp", fs=SR, output="sos"), x)
def lp(x, f, o=2): return sosfilt(butter(o, f, "lp", fs=SR, output="sos"), x)
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], "bp", fs=SR, output="sos"), x)
def note(n): return 440 * 2 ** ((n - 69) / 12)

# ── instruments ──
def kick(d=0.5, f0=150, f1=44, k=28, dec=7):
    t = tt(d); f = f1 + (f0 - f1) * np.exp(-t * k)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * dec)
    click = hp(rng.normal(0, 1, len(t)), 2000) * np.exp(-t * 400) * 0.3
    return np.tanh((s + click) * 1.6)

def hat(d=0.08, dec=70):
    t = tt(d); return hp(rng.normal(0, 1, len(t)), 7000, 4) * np.exp(-t * dec)

def clap():
    t = tt(0.4); n = bp(rng.normal(0, 1, len(t)), 900, 4000)
    env = np.zeros_like(t)
    for o in (0, 0.011, 0.022):
        env += np.where(t >= o, np.exp(-(t - o) * (60 if o < 0.02 else 14)), 0)
    return n * env * 0.6

def bass(f, d=0.22):
    t = tt(d); s = sum(np.sin(2 * np.pi * f * h * t) / h for h in range(1, 7))
    return lp(s, 600) * np.minimum(1, t * 200) * np.exp(-t * 6)

def pluck(f, d=0.5):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 9) * np.minimum(1, t * 400)

def bell(f, d=3.0):
    t = tt(d)
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * dk) for a, r, dk in
               [(1, 1, 1.4), (0.5, 2.76, 3), (0.25, 5.4, 5), (0.12, 8.9, 8)]) * np.minimum(1, t * 300)

def whoosh(d, f_lo=250, f_hi=7000, rev=False):
    n = int(d * SR); x = rng.normal(0, 1, n)
    u = np.linspace(0, 1, n)
    cut = f_lo * (f_hi / f_lo) ** (u ** 2)
    a = 1 - np.exp(-2 * np.pi * cut / SR)
    y = np.zeros(n); s = 0.0
    for i in range(n):
        s += a[i] * (x[i] - s); y[i] = s
    env = u ** 2.2 * np.exp(-((u - 1) * 0) ) * np.minimum(1, (1 - u) * 60 + 0.0001)
    return y * env

def riser(d):
    t = tt(d); u = t / d
    f = 180 * (1300 / 180) ** (u ** 1.6)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
    return (tone + whoosh(d, 400, 9000) * 1.2) * u ** 1.5

def impact():
    t = tt(2.6)
    sub = np.sin(2 * np.pi * np.cumsum(30 + 90 * np.exp(-t * 9)) / SR) * np.exp(-t * 1.6)
    noise = lp(rng.normal(0, 1, len(t)), 1800) * np.exp(-t * 5)
    return np.tanh((sub * 1.3 + noise * 0.6) * 1.4)

# ── harmony: Am – F – C – G, one chord per bar (2s) ──
CHORDS = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]]
ROOTS = [33, 29, 36, 31]
def chord_at(t): return int(t // 2) % 4

# pad (whole piece, swells), with sidechain from kick grid
pad = np.zeros(N); T = np.arange(N) / SR
for bar in range(16):
    t0 = bar * 2.0
    if t0 >= 27: break
    ch = CHORDS[bar % 4]; seg = tt(2.3)
    env = np.minimum(1, seg / 0.25) * np.minimum(1, (2.3 - seg) / 0.3)
    s = sum(np.sin(2 * np.pi * note(n) * (1 + dt) * seg + ph)
            for n in ch for dt, ph in ((0, 0), (0.004, 1.3), (-0.004, 2.1)))
    i = int(t0 * SR); pad[i:i + len(seg)] += (s * env)[: N - i]
# final chord: A minor add9, long
seg = tt(5.6); s = sum(np.sin(2 * np.pi * note(n) * (1 + dt) * seg) for n in (45, 57, 60, 64, 71)
                       for dt in (0, 0.003, -0.003))
i = int(28.2 * SR); pad[i:i + len(seg)] += (s * np.minimum(1, seg / 0.05) * np.exp(-seg * 0.45))[: N - i]
pad = lp(pad, 1400) * 0.035
vol = np.interp(T, [0, 2.5, 4, 22, 23, 27, 27.05, 28.2, 32.6], [0, .8, 1, 1, .9, .9, 0, 1.2, 0])
duck = np.ones(N)
for b in np.arange(4.0, 27.0, 0.5):
    i = int(b * SR); L = int(0.35 * SR)
    duck[i:i + L] *= 1 - 0.65 * np.exp(-np.arange(L) / SR * 9)
pad *= vol * duck
place(dry, pad, 0, 0.8); place(send, pad, 0, 0.6)

# ── intro (0–4) ──
place(dry, kick(0.9, 90, 40, 18, 4), 0.05, 0.55)              # dot heartbeat
place(send, bell(note(81), 2.5), 0.05, 0.07)
place(dry, whoosh(0.75, 300, 5000), 0.6, 0.18, -0.3)            # line draw
place(dry, kick(0.6, 120, 42), 1.45, 0.55)                       # headline lands
place(send, bell(note(76), 2.5), 1.45, 0.06)
for k, tk in enumerate(np.arange(2.0, 3.4, 0.0263)):             # typewriter ticks
    place(dry, hat(0.02, 300), tk + rng.uniform(0, 0.01), 0.05, 0.4 if k % 2 else -0.4)
place(dry, riser(1.3), 2.7, 0.35)

# ── groove (4–27) ──
for b in np.arange(4.0, 27.0, 0.5):
    place(dry, kick(), b, 0.75)
for b in np.arange(4.25, 27.0, 0.5):
    place(dry, hat(), b, 0.14, 0.25)
for b in np.arange(4.5, 27.0, 1.0):
    place(dry, clap(), b, 0.4, -0.05); place(send, clap(), b, 0.18)
for b in np.arange(23.0, 27.0, 0.125):                           # montage 16ths
    place(dry, hat(0.04, 120), b, 0.07, -0.35)
for e in np.arange(4.0, 27.0, 0.25):                              # bass 8ths (16th offbeat feel)
    if int(round(e * 4)) % 2 == 0 and int(round(e * 4)) % 8 != 0 and rng.random() < 0.5: continue
    place(dry, bass(note(ROOTS[chord_at(e)])), e, 0.32)
# arp shimmer, scenes 3–5
arp_seq = [0, 2, 1, 3, 2, 1, 3, 0]
for k, e in enumerate(np.arange(8.0, 22.5, 0.125)):
    n = CHORDS[chord_at(e)][arp_seq[k % 8]] + 12
    pan = -0.5 if k % 2 else 0.5
    place(dry, pluck(note(n)), e, 0.05, pan)
    place(dry, pluck(note(n)), e + 0.375, 0.02, -pan)
    place(send, pluck(note(n)), e, 0.04)
# montage cut blips
for c in range(8):
    place(dry, pluck(note([81, 84, 88, 86, 81, 79, 84, 93][c]), 0.3), 23 + c * 0.5, 0.12)
    place(send, pluck(note([81, 84, 88, 86, 81, 79, 84, 93][c]), 0.3), 23 + c * 0.5, 0.06)

# transitions
for t0, d in [(3.35, 0.65), (7.25, 0.75), (12.35, 0.65), (17.3, 0.7), (22.35, 0.65)]:
    place(dry, whoosh(d), t0, 0.33, -0.2); place(send, whoosh(d), t0, 0.12)
    place(dry, kick(0.7, 70, 32, 10, 3), t0 + d, 0.35)         # sub thump on landing

# ── resolve (27–32) ──
place(dry, riser(1.2), 27.0, 0.42)
place(dry, impact(), 28.2, 0.95); place(send, impact(), 28.2, 0.4)
place(dry, clap(), 28.2, 0.5); place(send, hat(1.5, 2.5), 28.2, 0.12)
for k, tk in enumerate(np.arange(28.55, 28.55 + 13 * 0.04, 0.04)):  # wordmark letters
    place(dry, hat(0.03, 200), tk, 0.05, (k / 6 - 1))
place(send, bell(note(81), 3.5), 29.9, 0.12); place(dry, bell(note(81), 3.5), 29.9, 0.08, 0.2)
place(send, bell(note(76), 3.0), 30.25, 0.09); place(dry, bell(note(76), 3.0), 30.25, 0.06, -0.2)

# ── reverb + master ──
irt = tt(2.4)
ir = np.stack([rng.normal(0, 1, len(irt)) * np.exp(-irt * 2.6) for _ in range(2)], 1)
ir[:, 0] = lp(ir[:, 0], 6000); ir[:, 1] = lp(ir[:, 1], 6000)
wet = np.stack([fftconvolve(send[:, c], ir[:, c])[:N] for c in range(2)], 1)
wet /= np.max(np.abs(wet)) + 1e-9
mix = dry + wet * 0.22 * np.max(np.abs(dry))
mix = hp(mix.T, 25).T
mix = np.tanh(mix / np.max(np.abs(mix)) * 1.5) / np.tanh(1.5)
fade = np.interp(T, [0, 31.4, 32.6], [1, 1, 0])[:, None]
mix = mix * fade * 0.89
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reel_audio.wav")
wavfile.write(out, SR, (mix * 32767).astype(np.int16))
print("wrote", out)
