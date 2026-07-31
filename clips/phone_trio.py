#!/usr/bin/env python3
"""08 · PHONE TRIO — three phones fan in, each running a live screen, then the hero takes over."""
from kit import *

DUR, FPS = 10.0, 60
BG1, BG2 = rgb("#E7E1D6"), rgb("#D9D2C4")
INK, CREAM, SUN, LEAF, SKY, ROSE = rgb("#171614"), rgb("#FBF8F2"), rgb("#F2A541"), rgb("#2E6B4F"), rgb("#8FB8DE"), rgb("#E98A7A")
PW, PH = 340, 700

def screen_feed(c, w, h, t):
    c.set_source_rgb(*CREAM); c.paint(); status_bar(c, w, INK)
    plain(c, "Discover", 32, 112, 38, INK, face="URW Gothic", bold=True)
    off = -((t - 1.0) * 70 if t > 1.0 else 0) % 600
    cols = [SUN, LEAF, SKY, ROSE, rgb("#C9B7E8"), SUN]
    for k in range(-1, 7):
        y = 140 + k * 200 + off - 600 + 600
        y = 140 + ((k * 200 + off) % 1200) - 200
        rrect(c, 24, y, w - 48, 170, 22); c.set_source_rgb(*cols[k % len(cols)]); c.fill()
        c.set_source_rgba(1, 1, 1, 0.85); rrect(c, 44, y + 120, 120, 14, 7); c.fill()
        rrect(c, 44, y + 142, 80, 10, 5); c.fill()

def screen_ring(c, w, h, t):
    c.set_source_rgb(*INK); c.paint(); status_bar(c, w, CREAM)
    plain(c, "Today", 32, 112, 38, CREAM, face="URW Gothic", bold=True)
    cx, cy, R = w / 2, 320, 112
    for k, (col, val, rr) in enumerate(((SUN, 0.82, R), (LEAF, 0.64, R - 28), (SKY, 0.47, R - 56))):
        p = eo_cubic(prog(t, 1.6 + k * 0.2, 3.4 + k * 0.2)) * val
        c.set_line_width(20); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_source_rgba(*col, 0.18); c.arc(cx, cy, rr, 0, 2 * math.pi); c.stroke()
        if p > 0: c.set_source_rgb(*col); c.arc(cx, cy, rr, -math.pi / 2, -math.pi / 2 + 2 * math.pi * p); c.stroke()
    c.set_line_cap(cairo.LINE_CAP_BUTT)
    steps = int(12480 * eo_cubic(prog(t, 1.6, 3.6)))
    centred(c, f"{steps:,}", cx, 520, 60, "URW Gothic", CREAM, bold=True)
    centred(c, "steps today", cx, 556, 22, "Nimbus Sans", lerpc(CREAM, INK, 0.4))
    for i in range(7):
        bh = [40, 64, 52, 90, 70, 104, 84][i] * eo_back(prog(t, 2.2 + i * 0.06, 2.7 + i * 0.06), 1.4)
        rrect(c, 40 + i * 40, 640 - bh, 22, bh, 6); c.set_source_rgb(*(SUN if i == 5 else lerpc(CREAM, INK, 0.65))); c.fill()

def screen_chat(c, w, h, t):
    c.set_source_rgb(*CREAM); c.paint(); status_bar(c, w, INK)
    plain(c, "Mira", 32, 112, 38, INK, face="URW Gothic", bold=True)
    msgs = [("Morning walk?", False, 1.8), ("Already out!", True, 2.6), ("Race you to 10k", False, 3.5),
            ("You're on.", True, 4.4)]
    y = 160
    for txt, me, t0 in msgs:
        p = eo_back(prog(t, t0, t0 + 0.35), 1.6)
        if p <= 0: continue
        font(c, "Nimbus Sans", 24); tw = text_w(c, txt) + 40
        x = w - 24 - tw if me else 24
        c.save(); c.translate(x + (tw if me else 0), y + 30); c.scale(p, p); c.translate(-(x + (tw if me else 0)), -(y + 30))
        rrect(c, x, y, tw, 60, 26); c.set_source_rgb(*(LEAF if me else rgb("#EDE6DA"))); c.fill()
        plain(c, txt, x + 20, y + 39, 24, CREAM if me else INK, face="Nimbus Sans")
        c.restore(); y += 84
    if t > 4.8:
        dots = int((t * 4) % 4)
        rrect(c, 24, y, 90, 50, 24); c.set_source_rgb(*rgb("#EDE6DA")); c.fill()
        for i in range(3):
            c.set_source_rgba(*INK, 0.8 if i < dots else 0.25); c.arc(48 + i * 20, y + 25, 5, 0, 2 * math.pi); c.fill()

def draw(c, t):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *BG1); g.add_color_stop_rgb(1, *BG2)
    c.set_source(g); c.paint()
    merge = eio_cubic(prog(t, 7.0, 8.2))
    specs = [(-1, screen_feed, 0.0), (0, screen_ring, 0.12), (1, screen_chat, 0.24)]
    order = [0, 2, 1]
    for idx in order:
        side, scr, d = specs[idx]
        e = eo_back(prog(t, 0.2 + d, 1.2 + d), 1.1)
        if e <= 0: continue
        float_y = 10 * math.sin(t * 1.3 + idx * 1.7)
        x = W / 2 + side * 430 * (1 - merge) - side * 0
        y = H / 2 + 30 + (1 - e) * 900 + float_y - merge * 0
        rot = side * 0.12 * (1 - merge) * e
        sc = 1.0 + (0.18 * merge if side == 0 else -0.25 * merge)
        alpha_side = 1 - merge if side != 0 else 1
        if alpha_side <= 0.02: continue
        c.push_group()
        phone(c, x - (0 if side == 0 else side * 140 * merge), y - merge * 40 * (side == 0), PW, PH, rot, scr, t, sc)
        c.pop_group_to_source(); c.paint_with_alpha(alpha_side)
    a = prog(t, 8.1, 8.6)
    if a > 0:
        reveal(c, "One app.", 330, 470, 96, t, 8.1, INK, face="URW Gothic", align="center", stagger=0.03, dur=0.5)
        reveal(c, "Every day.", 1590, 470, 96, t, 8.3, LEAF, face="URW Gothic", align="center", stagger=0.03, dur=0.5)
        plain(c, "DAYLIGHT", 330, 540, 20, lerpc(INK, BG1, 0.4), face="Nimbus Sans", track=6, align="center", alpha=prog(t, 8.6, 9.0))
        plain(c, "FOR iOS & ANDROID", 1590, 540, 20, lerpc(INK, BG1, 0.4), face="Nimbus Sans", track=6, align="center", alpha=prog(t, 8.7, 9.1))

def render_frame(n):
    t = n / FPS
    if 0.15 <= t < 1.6 or 7.0 <= t < 8.2:
        img = sum(_raw(t + (i / 3 - 0.5) * 0.5 / FPS) for i in range(4)) / 4
    else:
        img = _raw(t)
    return finish(img, n, paper=0.2, grain_amt=2.5, vignette=0.1).tobytes()

def _raw(t):
    s, c = new_ctx(); draw(c, t); return arr(s)

def make_audio(path):
    m = sfx.Mix(DUR)
    for k, t0 in enumerate((0.2, 0.32, 0.44)): m.add(sfx.whoosh(0.7, 300, 5000), t0, 0.22, (-0.6, 0, 0.6)[k])
    for k, t0 in enumerate((1.05, 1.17, 1.29)): m.add(sfx.thud(0.25), t0, 0.35, (-0.6, 0, 0.6)[k])
    chords = [[60, 64, 67, 71], [57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 67]]
    for bar in range(5):
        for n_ in chords[bar % 4]: m.add(sfx.rhodes(sfx.note(n_), 2.2), 1.0 + bar * 2, 0.05, rev=0.3)
        m.add(sfx.bass(sfx.note(chords[bar % 4][0] - 12), 1.6, 450), 1.0 + bar * 2, 0.3)
    for b in np.arange(1.0, 10.0, 0.5): m.add(sfx.kick(0.35, 120, 45), b, 0.4)
    for b in np.arange(1.5, 10.0, 1.0): m.add(sfx.clap(), b, 0.2, rev=0.2)
    for b in np.arange(1.25, 10.0, 0.5): m.add(sfx.hat(), b, 0.07, 0.3)
    for t0 in (1.8, 2.6, 3.5, 4.4): m.add(sfx.bell(sfx.note(88), 0.4), t0, 0.08, 0.5)
    m.add(sfx.whoosh(1.0, 200, 3000), 7.0, 0.25)
    m.add(sfx.bell(sfx.note(84), 2.0), 8.1, 0.1, rev=0.4); m.add(sfx.bell(sfx.note(91), 2.0), 8.3, 0.08, rev=0.4)
    m.master(path, rt=1.3, wet=0.22)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "08_phone_trio", make_audio)
