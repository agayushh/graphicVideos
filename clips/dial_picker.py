#!/usr/bin/env python3
"""07 · DIAL PICKER — a drum picker that spins with momentum and lands on the right word."""
from kit import *

DUR, FPS = 8.0, 60
BG, INK, BLUE, MUTE = rgb("#ECE8E1"), rgb("#151515"), rgb("#2F55FF"), rgb("#A9A49B")
WORDS = ["louder", "simpler", "faster", "bolder", "warmer", "sharper", "yours"]
# (time, target index) keyframes — each spin decelerates and snaps with a little overshoot
KEYS = [(0.0, -2.0), (1.0, -2.0), (2.7, 1.0), (3.4, 1.0), (4.9, 10.0), (5.5, 10.0), (6.9, 20.0)]

def pos(t):
    for (t0, p0), (t1, p1) in zip(KEYS, KEYS[1:]):
        if t < t1:
            if p0 == p1: return p0
            u = (t - t0) / (t1 - t0)
            return p0 + (p1 - p0) * eo_back(eo_cubic(u) if u < 1 else 1, 1.2)
    return KEYS[-1][1]

def word_at(i): return WORDS[int(i) % len(WORDS)]

def draw(c, t):
    c.set_source_rgb(*BG); c.paint()
    cy = 560; dx = 980; R = 470; step = 0.40
    intro = eo_expo(prog(t, 0.0, 0.8))
    # left label
    a = prog(t, 0.15, 0.6)
    plain(c, "make it", dx - 60, cy + 52, 150, INK, face="URW Gothic", bold=True, align="right", alpha=a)
    p = pos(t)
    # selection band
    c.set_source_rgba(*INK, 0.9 * intro); c.set_line_width(2)
    for y in (cy - 88, cy + 88): c.move_to(dx - 20, y); c.line_to(dx + 760 * intro, y)
    c.stroke()
    # drum
    base = math.floor(p)
    for k in range(-5, 6):
        i = base + k; ang = (i - p) * step
        if abs(ang) >= math.pi / 2 - 0.02: continue
        y = cy + R * math.sin(ang); sy = math.cos(ang)
        sel = abs(i - p) < 0.5 and abs(p - round(p)) < 0.08
        col = BLUE if sel else lerpc(INK, BG, 0.15 + 0.55 * (1 - sy))
        font(c, "URW Gothic", 140, True)
        c.save(); c.translate(dx + 10, y + 48 * sy); c.scale(1, sy)
        c.set_source_rgba(*col, intro * sy ** 0.6); c.move_to(0, 0); c.show_text(word_at(i)); c.restore()
    # dial scale on the right
    c.save(); c.translate(1790, cy)
    for k in range(-30, 31):
        v = k / 4 + (p * 4 % 1) / 4 * 0
        ang = (k - (p * 4 % 1)) * step / 4
        if abs(ang) > math.pi / 2: continue
        y = R * math.sin(ang); L = 30 if (k + int(p * 4)) % 4 == 0 else 14
        c.set_source_rgba(*INK, 0.7 * math.cos(ang) * intro); c.set_line_width(2)
        c.move_to(0, y); c.line_to(-L, y); c.stroke()
    c.set_source_rgb(*BLUE); c.move_to(14, -12); c.line_to(0, 0); c.line_to(14, 12); c.close_path(); c.fill()
    c.restore()
    # final flourish: full stop + underline on "yours"
    f = eo_back(prog(t, 7.0, 7.35), 2)
    if f > 0:
        w = text_size(c, "yours", "URW Gothic", 140, True)
        c.set_source_rgb(*BLUE); c.arc(dx + 10 + w + 26, cy + 40, 15 * f, 0, 2 * math.pi); c.fill()
        c.rectangle(dx + 10, cy + 86, w * eo_expo(prog(t, 7.1, 7.6)), 8); c.fill()
    # fades
    for y0, y1, up in ((0, 300, True), (820, H, False)):
        g = cairo.LinearGradient(0, y0, 0, y1)
        g.add_color_stop_rgba(0 if up else 1, *BG, 1); g.add_color_stop_rgba(1 if up else 0, *BG, 0)
        c.set_source(g); c.rectangle(0, y0, W, y1 - y0); c.fill()

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0.25, grain_amt=2.5, vignette=0.1).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    last = math.floor(pos(0) + 0.5)
    for i in range(int(DUR * 1000)):
        tt_ = i / 1000; k = math.floor(pos(tt_) + 0.5)
        if k != last:
            m.add(sfx.tock(2600 + 400 * (k % 2), 0.03), tt_, 0.22, 0.4); last = k
    for t0 in (2.7, 4.9, 6.9): m.add(sfx.thud(0.25), t0, 0.35); m.add(sfx.tock(1400, 0.06), t0, 0.3)
    for b in np.arange(1.0, 7.0, 0.5): m.add(sfx.kick(0.35, 120, 45), b, 0.35)
    for b, n_ in zip(np.arange(1.0, 7.0, 1.0), (57, 60, 64, 62, 65, 64)): m.add(sfx.bass(sfx.note(n_ - 12), 0.9, 500), b, 0.25)
    m.add(sfx.bell(sfx.note(84), 2.0), 7.0, 0.12, rev=0.4); m.add(sfx.bell(sfx.note(91), 1.8), 7.12, 0.08, rev=0.4)
    m.master(path, rt=1.2, wet=0.2)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "07_dial_picker", make_audio)
