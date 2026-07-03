"""Small synthesis kit shared by the four studies."""
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile

SR = 48000
rng = np.random.default_rng(1)

def tt(d): return np.arange(max(1, int(d * SR))) / SR
def noise(d): return rng.normal(0, 1, max(1, int(d * SR)))
def lp(x, f, o=2): return sosfilt(butter(o, f, "lp", fs=SR, output="sos"), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, "hp", fs=SR, output="sos"), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], "bp", fs=SR, output="sos"), x)
def note(n): return 440 * 2 ** ((n - 69) / 12)

class Mix:
    def __init__(self, dur):
        self.N = int(dur * SR); self.dry = np.zeros((self.N, 2)); self.send = np.zeros((self.N, 2))
    def add(self, sig, t0, g=1.0, pan=0.0, rev=0.0):
        i = int(t0 * SR)
        if i >= self.N or i < 0: return
        sig = sig[: self.N - i] * g
        l, r = np.cos((pan + 1) * np.pi / 4) * 1.414, np.sin((pan + 1) * np.pi / 4) * 1.414
        self.dry[i:i + len(sig), 0] += sig * l; self.dry[i:i + len(sig), 1] += sig * r
        if rev:
            self.send[i:i + len(sig), 0] += sig * l * rev; self.send[i:i + len(sig), 1] += sig * r * rev
    def mute(self, t0, t1):
        self.dry[int(t0 * SR):int(t1 * SR)] = 0; self.send[int(t0 * SR):int(t1 * SR)] = 0
    def master(self, path, rt=1.8, wet=0.25, drive=1.5, fade=0.4, silence=None):
        irt = tt(rt)
        ir = np.stack([lp(rng.normal(0, 1, len(irt)) * np.exp(-irt * 6.9 / rt), 7000) for _ in range(2)], 1)
        w = np.stack([fftconvolve(self.send[:, c], ir[:, c])[:self.N] for c in range(2)], 1)
        w /= np.max(np.abs(w)) + 1e-9
        m = self.dry + w * wet * np.max(np.abs(self.dry))
        m = hp(m.T, 22).T
        m = np.tanh(m / (np.max(np.abs(m)) + 1e-9) * drive) / np.tanh(drive)
        if silence:
            for a, b in silence: m[int(a * SR):int(b * SR)] = 0
        n = int(fade * SR); m[-n:] *= np.linspace(1, 0, n)[:, None]
        wavfile.write(path, SR, (m * 0.9 * 32767).astype(np.int16))

# ── instruments ──
def kick(d=0.45, f0=150, f1=45, k=30, dec=7, click=0.3):
    t = tt(d); f = f1 + (f0 - f1) * np.exp(-t * k)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * dec)
    return np.tanh((s + hp(noise(d), 2500) * np.exp(-t * 400) * click) * 1.6)

def snare(d=0.3, tone=190, dec=16):
    t = tt(d)
    return (bp(noise(d), 1200, 7000) * np.exp(-t * dec) * 0.7 + np.sin(2 * np.pi * tone * t) * np.exp(-t * 30) * 0.5)

def clap(d=0.35):
    t = tt(d); n = bp(noise(d), 900, 4500); env = np.zeros_like(t)
    for o in (0, 0.01, 0.022):
        env += np.where(t >= o, np.exp(-(t - o) * (60 if o < 0.02 else 13)), 0)
    return n * env * 0.6

def hat(d=0.06, dec=80): t = tt(d); return hp(noise(d), 7000, 4) * np.exp(-t * dec)

def tock(f=2400, d=0.05):
    t = tt(d)
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 90) * 0.6 + bp(noise(d), 1500, 6000) * np.exp(-t * 600) * 0.5

def marimba(f, d=0.6):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 7) + 0.25 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 22)
            + 0.08 * np.sin(2 * np.pi * f * 9.2 * t) * np.exp(-t * 45)) * np.minimum(1, t * 900)

def bell(f, d=2.0):
    t = tt(d)
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * k) for a, r, k in
               ((1, 1, 1.6), (0.45, 2.76, 3.4), (0.2, 5.4, 6.5), (0.1, 8.9, 10))) * np.minimum(1, t * 500)

def rhodes(f, d=1.4, wow=0.0):
    t = tt(d); ph = 2 * np.pi * f * (t + wow * np.sin(2 * np.pi * 0.7 * t) * 0.004)
    return (np.sin(ph + 0.8 * np.sin(ph) * np.exp(-t * 4)) * np.exp(-t * 1.8)) * np.minimum(1, t * 200)

def bass(f, d=0.25, cut=600):
    t = tt(d); s = sum(np.sin(2 * np.pi * f * h * t) / h for h in range(1, 8))
    return lp(s, cut) * np.minimum(1, t * 250) * np.exp(-t * 6)

def sweep(d, lo, hi, shape=2.0):
    n = max(2, int(d * SR)); x = rng.normal(0, 1, n); u = np.linspace(0, 1, n)
    a = 1 - np.exp(-2 * np.pi * (lo * (hi / lo) ** (u ** shape)) / SR)
    y = np.zeros(n); s = 0.0
    for i in range(n): s += a[i] * (x[i] - s); y[i] = s
    return y, u

def whoosh(d, lo=250, hi=6000):
    y, u = sweep(d, lo, hi); return y * np.sin(np.pi * u) ** 1.5

def boing(f0=500, f1=180, d=0.22):
    t = tt(d); f = f1 + (f0 - f1) * np.exp(-t * 18)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 10) * (1 + 0.3 * np.sin(2 * np.pi * 30 * t))

def glide(f0, f1, d, vib=0.0):
    t = tt(d); f = f0 * (f1 / f0) ** (t / d) * (1 + vib * np.sin(2 * np.pi * 9 * t))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) ** 0.5

def thud(d=0.35):
    t = tt(d)
    return np.tanh((np.sin(2 * np.pi * np.cumsum(60 + 80 * np.exp(-t * 25)) / SR) * np.exp(-t * 9)
                    + lp(noise(d), 1200) * np.exp(-t * 30) * 0.8) * 1.4)

def crackle(d, density=30):
    out = np.zeros(int(d * SR))
    for _ in range(int(d * density)):
        i = rng.integers(0, len(out) - 200); out[i:i + 60] += hp(noise(60 / SR), 3000)[:60] * rng.uniform(0.2, 1)
    return out + lp(noise(d), 4000) * 0.02

def snip():
    s = np.zeros(int(0.12 * SR))
    for o in (0, 0.045):
        t = tt(0.03); c = bp(noise(0.03), 3000, 9000) * np.exp(-t * 200) + np.sin(2 * np.pi * 5200 * t) * np.exp(-t * 120) * 0.3
        i = int(o * SR); s[i:i + len(c)] += c
    return s

def paper(d=0.25):
    y, u = sweep(d, 800, 4000, 1.0); return y * np.sin(np.pi * u) * (1 + 0.5 * rng.normal(0, 1, len(u)).clip(-1, 1))

def typekey():
    t = tt(0.06); return bp(noise(0.06), 1500, 6000) * np.exp(-t * 140) + np.sin(2 * np.pi * 900 * t) * np.exp(-t * 90) * 0.3
