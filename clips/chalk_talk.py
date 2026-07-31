#!/usr/bin/env python3
"""14 · CHALK TALK — chalk lettering written stroke by stroke, with dust, doodles and an arrow."""
from kit import *

DUR, FPS = 8.0, 60
BOARD = rgb("#25332D")
CHALK = (0.95, 0.94, 0.90)
TITLE, SUB = "big ideas", "start small."
TX, TY, TS = 300, 430, 200
SX, SY, SS = 760, 790, 120

def letters(c, s, x0, y0, size, face, t0, dur_per):
    font(c, face, size, True, True); out, x = [], x0
    for i, ch in enumerate(s):
        adv = c.text_extents(ch).x_advance
        out.append((ch, x, adv, t0 + i * dur_per)); x += adv
    return out, x

def write_text(c, s, x0, y0, size, face, t0, dur_per, t):
    """letter-by-letter wipe that follows the chalk; returns the tip position (or None)"""
    lets, _ = letters(c, s, x0, y0, size, face, t0, dur_per)
    tip = None
    for ch, x, adv, ts in lets:
        p = prog(t, ts, ts + dur_per)
        if p <= 0 or ch == " ": continue
        c.save(); c.rectangle(x - 10, y0 - size, (adv + 20) * p, size * 1.4); c.clip()
        font(c, face, size, True, True); c.move_to(x, y0); c.set_source_rgb(*CHALK); c.show_text(ch); c.restore()
        if p < 1: tip = (x + adv * p, y0 - size * (0.25 + 0.2 * math.sin(p * 9)))
    return tip

def stroke_path(c, pts, frac, width):
    n = max(2, int(len(pts) * frac))
    if frac <= 0: return None
    c.move_to(*pts[0])
    for p in pts[1:n]: c.line_to(*p)
    c.set_source_rgb(*CHALK); c.set_line_width(width); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    return pts[n - 1] if frac < 1 else None

UNDER = bezier((TX - 10, TY + 40), (TX + 400, TY + 70), (TX + 800, TY + 20), (TX + 1080, TY + 55), 60)
r_ = random.Random(2)
LOOP = [(SX + 515 + 200 * math.cos(a) + r_.uniform(-3, 3), SY - 38 + 90 * math.sin(a) + r_.uniform(-3, 3))
        for a in np.linspace(-0.4, 2 * math.pi + 0.5, 90)]
ARROW = bezier((TX + 1150, TY - 60), (TX + 1480, TY + 20), (TX + 1420, SY - 260), (SX + 640, SY - 150), 60)
HEAD = [(SX + 640, SY - 150), (SX + 668, SY - 196)], [(SX + 640, SY - 150), (SX + 694, SY - 140)]
STARS = [(TX - 120, TY - 170, 0.0), (TX + 1150, TY - 200, 0.15), (TX + 60, TY + 160, 0.3)]

SCHEDULE = []     # (t0, t1) when the chalk is on the board, for dust and sound
def build_schedule():
    c = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4))
    SCHEDULE.append((0.3, 0.3 + len(TITLE) * 0.17)); SCHEDULE.append((2.0, 2.6))
    SCHEDULE.append((2.8, 2.8 + len(SUB) * 0.11)); SCHEDULE.append((4.3, 5.0)); SCHEDULE.append((5.1, 5.8))
build_schedule()

def chalk_layer(c, t):
    tips = []
    tips.append(write_text(c, TITLE, TX, TY, TS, "URW Bookman", 0.3, 0.17, t))
    tips.append(stroke_path(c, UNDER, prog(t, 2.0, 2.6), 9))
    tips.append(write_text(c, SUB, SX, SY, SS, "URW Bookman", 2.8, 0.11, t))
    tips.append(stroke_path(c, LOOP, prog(t, 4.3, 5.0), 7))
    tips.append(stroke_path(c, ARROW, prog(t, 5.1, 5.65), 7))
    for k, hd in enumerate(HEAD): stroke_path(c, hd, prog(t, 5.65 + k * 0.08, 5.8 + k * 0.08), 7)
    for x, y, d in STARS:
        p = prog(t, 6.0 + d, 6.25 + d)
        for i in range(4):
            a = i * math.pi / 4; L = 30 * eo_back(p, 2)
            if p > 0:
                c.move_to(x - L * math.cos(a), y - L * math.sin(a)); c.line_to(x + L * math.cos(a), y + L * math.sin(a))
        c.set_source_rgb(*CHALK); c.set_line_width(5); c.stroke()
    return [tp for tp in tips if tp]

_tex = {}
def chalk_texture():
    if "t" not in _tex:
        from scipy.ndimage import gaussian_filter
        g = np.random.default_rng(8)
        fine = g.random((H, W)).astype(np.float32)
        streak = gaussian_filter(g.normal(0, 1, (H, W)), (0.6, 6)).astype(np.float32)
        _tex["t"] = np.clip(0.35 + 0.9 * fine * (0.6 + 0.8 * (streak > -0.2)), 0, 1)
    return _tex["t"]

def board(t):
    if "b" not in _tex:
        smudge = noise_field(4, 160) * 0.5 + noise_field(5, 60) * 0.3
        b = np.array(BOARD[::-1], np.float32) * 255
        img = np.ones((H, W, 3), np.float32) * b
        img += (np.clip(smudge, 0, 1) * 30)[..., None]
        _tex["b"] = img
    return _tex["b"].copy()

def dust(c, t):
    for (t0, t1) in SCHEDULE:
        for k in range(int((min(t, t1) - t0) * 60)):
            ts = t0 + k / 60; age = t - ts
            if age < 0 or age > 1.2: continue
            r = random.Random(int(ts * 1000))
            # approximate tip: re-evaluate the layer's tip cheaply by time
            x, y = tip_at(ts)
            if x is None: continue
            for j in range(3):
                vx, vy = r.uniform(-40, 40), r.uniform(-20, 30)
                px, py = x + vx * age, y + vy * age + 260 * age * age
                c.set_source_rgba(*CHALK, 0.55 * (1 - age / 1.2)); c.arc(px, py, r.uniform(0.8, 2.2), 0, 6.3); c.fill()

_tips = {}
def tip_at(ts):
    key = round(ts, 3)
    if key not in _tips:
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4); c = cairo.Context(s)
        tips = chalk_layer(c, ts)
        _tips[key] = tips[-1] if tips else (None, None)
    return _tips[key]

def render_frame(n):
    t = n / FPS
    s, c = new_ctx(); tips = chalk_layer(c, t); dust(c, t)
    layer = arr(s)[:, :, 0] / 255 * chalk_texture()
    img = board(t)
    img = img * (1 - layer[..., None] * 0.92) + np.array(CHALK[::-1], np.float32)[None, None] * 255 * layer[..., None] * 0.92
    s2, c2 = new_ctx()
    a = prog(t, 6.9, 7.4)
    if a > 0:
        plain(c2, "a chalk study", W - 140, H - 90, 26, (1, 1, 1), face="Courier 10 Pitch", align="right", alpha=a)
        m = arr(s2)[:, :, :1] / 255
        img = img * (1 - m * 0.6) + 230 * m * 0.6
    return finish(img, n, paper=0, grain_amt=3.0, vignette=0.3).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    for (t0, t1) in SCHEDULE:
        d = t1 - t0; y, u = sfx.sweep(d, 2500, 4500, 1.0)
        mod = 0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 9 * u * d))
        m.add(sfx.bp(sfx.noise(d), 2000, 7000) * mod * 0.6, t0, 0.22, 0.2)
    for x, y, d in STARS: m.add(sfx.tock(3000, 0.03), 6.0 + d, 0.2)
    for i, n_ in enumerate([67, 71, 74, 79, 74, 71, 72, 76, 79, 84, 79, 76, 74, 77, 81, 86]):
        m.add(sfx.marimba(sfx.note(n_), 0.3), 0.3 + i * 0.45, 0.07, (-0.4, 0.4)[i % 2], rev=0.2)
    for b in np.arange(0.3, 7.5, 0.9): m.add(sfx.bass(sfx.note(43), 0.5, 400), b, 0.18)
    m.add(sfx.bell(sfx.note(86), 1.8), 6.9, 0.08, rev=0.4)
    m.master(path, rt=1.2, wet=0.22)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "14_chalk_talk", make_audio)
