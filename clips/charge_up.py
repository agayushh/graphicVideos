#!/usr/bin/env python3
"""15 · CHARGE UP — a liquid battery fills, bubbles rise, and the product lands."""
from kit import *

DUR, FPS = 9.0, 60
BG, CREAM, GREEN, LIME, MUTE = rgb("#0B0D10"), rgb("#F4F3EE"), rgb("#22C46E"), rgb("#C8FF3D"), rgb("#6E7480")
FULL = 4.8
BX, BY, BW, BH = 360, 400, 640, 300

r_ = random.Random(7)
BUBBLES = [(r_.uniform(0, 1), r_.uniform(0, 1), r_.uniform(4, 13), r_.uniform(0.5, 1.4)) for _ in range(70)]
SPARKS = [(r_.uniform(0, 2 * math.pi), r_.uniform(300, 900), r_.uniform(2, 5)) for _ in range(60)]

def level(t): return eio_cubic(prog(t, 0.8, FULL))

def battery(c, t, ox, oy, sc):
    c.save(); c.translate(ox, oy); c.scale(sc, sc)
    lv = level(t)
    glow = math.exp(-max(0, t - FULL) * 2.5) if t >= FULL else 0
    # liquid
    c.save(); rrect(c, BX + 16, BY + 16, BW - 32, BH - 32, 30); c.clip()
    c.set_source_rgb(*lerpc(BG, (0.1, 0.12, 0.14), 1)); c.paint()
    fx = BX + 16 + (BW - 32) * lv
    c.move_to(BX, BY + BH)
    for y in np.linspace(BY + BH, BY, 40):
        wob = 10 * math.sin(y / 30 + t * 6) * (1 - lv ** 6) + 5 * math.sin(y / 13 - t * 9) * (1 - lv ** 6)
        c.line_to(fx + wob, y)
    c.line_to(BX, BY); c.close_path()
    g = cairo.LinearGradient(BX, 0, BX + BW, 0); g.add_color_stop_rgb(0, *GREEN); g.add_color_stop_rgb(1, *LIME)
    c.set_source(g); c.fill()
    for bx, by, br, sp in BUBBLES:
        x = BX + 30 + bx * (fx - BX - 40); y = BY + BH - ((by + t * sp * 0.6) % 1) * BH
        if x > fx - 10: continue
        c.set_source_rgba(1, 1, 1, 0.35); c.set_line_width(2); c.arc(x, y, br, 0, 2 * math.pi); c.stroke()
    if glow > 0: c.set_source_rgba(1, 1, 1, 0.45 * glow); c.paint()
    c.restore()
    # shell + nub
    for wdt, a in ((26, 0.08 + 0.3 * glow), (6, 1.0)):
        rrect(c, BX, BY, BW, BH, 44); c.set_source_rgba(*lerpc(CREAM, LIME, glow), a); c.set_line_width(wdt); c.stroke()
    rrect(c, BX + BW + 14, BY + BH * 0.32, 34, BH * 0.36, 12); c.set_source_rgb(*lerpc(CREAM, LIME, glow)); c.fill()
    # bolt
    b = eo_back(prog(t, FULL, FULL + 0.4), 2.2)
    if b > 0:
        c.save(); c.translate(BX + BW / 2, BY + BH / 2); c.scale(b * 1.6, b * 1.6)
        c.move_to(10, -70); c.line_to(-38, 8); c.line_to(-4, 8); c.line_to(-14, 70); c.line_to(38, -10); c.line_to(4, -10); c.close_path()
        c.set_source_rgb(*BG); c.fill(); c.restore()
    c.restore()

def draw(c, t):
    c.set_source_rgb(*BG); c.paint()
    g = cairo.RadialGradient(680, 550, 50, 680, 550, 900)
    g.add_color_stop_rgba(0, *GREEN, 0.10 + 0.25 * level(t)); g.add_color_stop_rgba(1, *GREEN, 0); c.set_source(g); c.paint()
    move = eio_cubic(prog(t, 5.8, 6.6))
    battery(c, t, -40 * move, 30 * move, 1 - 0.12 * move)
    # sparks at full
    sp = prog(t, FULL, FULL + 0.9)
    if 0 < sp < 1:
        cx, cy = BX + BW / 2, BY + BH / 2
        for a, v, rr in SPARKS:
            d = v * eo_expo(sp) * 0.6
            c.set_source_rgba(*LIME, 1 - sp); c.arc(cx + d * math.cos(a), cy + d * math.sin(a) * 0.7, rr, 0, 2 * math.pi); c.fill()
    pct = int(round(100 * level(t)))
    a = prog(t, 0.4, 0.9) * (1 - prog(t, 5.6, 5.95))
    plain(c, f"{pct}%", 1180, 650, 260, lerpc(CREAM, LIME, prog(t, FULL - 0.2, FULL)), face="URW Gothic", bold=True, alpha=a)
    plain(c, "CHARGING" if t < FULL else "FULL", 1190, 720, 24, MUTE, face="Nimbus Sans", track=8, alpha=a)
    if t > 6.2:
        reveal(c, "Full in half an hour.", 1090, 500, 70, t, 6.2, CREAM, face="URW Gothic", align="left", stagger=0.02, dur=0.5)
        reveal(c, "volta", 1090, 660, 150, t, 6.7, LIME, face="URW Gothic", align="left", stagger=0.05, dur=0.6)
        plain(c, "CHARGE LESS. LIVE MORE.", 1096, 720, 22, MUTE, face="Nimbus Sans", track=6, alpha=prog(t, 7.2, 7.7))

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0, grain_amt=2.5, vignette=0.25).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    m.add(sfx.glide(80, 400, FULL - 0.8, 0.005) * np.linspace(0.3, 1, int((FULL - 0.8) * sfx.SR)), 0.8, 0.12, rev=0.2)
    r = np.random.default_rng(3)
    for tk in np.sort(r.uniform(0.9, FULL, 40)): m.add(sfx.boing(r.uniform(700, 1400), r.uniform(1500, 2500), 0.06), tk, 0.04, r.uniform(-0.6, 0.6))
    for b in np.arange(0.8, FULL, 0.5): m.add(sfx.kick(0.3, 110, 45), b, 0.25 + 0.3 * (b / FULL))
    m.add(sfx.thud(0.4), FULL, 0.8); m.add(sfx.clap(), FULL, 0.4, rev=0.4)
    for n_ in (72, 76, 79, 84): m.add(sfx.bell(sfx.note(n_), 2.0), FULL, 0.06, rev=0.5)
    for b in np.arange(FULL, 9.0, 0.5): m.add(sfx.kick(0.35, 120, 45), b, 0.45)
    for b in np.arange(FULL + 0.25, 9.0, 0.5): m.add(sfx.hat(), b, 0.08, 0.3)
    for e in np.arange(FULL, 9.0, 0.25): m.add(sfx.bass(sfx.note([40, 40, 43, 38][int((e - FULL) // 1) % 4]), 0.2, 700), e, 0.25)
    m.add(sfx.whoosh(0.6, 300, 5000), 5.8, 0.25)
    m.master(path, rt=1.2, wet=0.2)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "15_charge_up", make_audio)
