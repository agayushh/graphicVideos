#!/usr/bin/env python3
"""11 · SPRING WORDMARK — letters drop on springs, the dot becomes the mark, the end card settles."""
from kit import *

DUR, FPS = 8.0, 60
SAND, INK, CLAY, MUTE = rgb("#F1ECE4"), rgb("#1C1A17"), rgb("#C8553D"), rgb("#9A9187")
WORD = "kiln"

def spring(t, t0, k=9.0, damp=4.2):
    """0 -> 1 with a damped oscillation, like a weight on a spring."""
    if t < t0: return None
    u = t - t0
    return 1 - math.exp(-damp * u) * math.cos(k * u)

def draw(c, t):
    c.set_source_rgb(*SAND); c.paint()
    size = 300; base = 600
    font(c, "URW Gothic", size, True)
    advs = [c.text_extents(ch).x_advance for ch in WORD]
    dot_r = 34
    total = sum(advs) + 30 + dot_r * 2
    rise = eio_cubic(prog(t, 4.6, 5.3)) * 110
    x = W / 2 - total / 2
    for i, ch in enumerate(WORD):
        s = spring(t, 0.3 + i * 0.16)
        if s is not None:
            y = base - rise - (1 - s) * 760
            stretch = 1 + 0.25 * max(0, (1 - s)) * (s > 0.0)
            c.save(); c.translate(x + advs[i] / 2, y); c.scale(1 / stretch ** 0.5, stretch)
            # the string it hangs from, until it lands
            c.set_source_rgb(*INK); c.move_to(-advs[i] / 2, 0); c.show_text(ch); c.restore()
            sa = max(0, 1 - prog(t, 1.4 + i * 0.16, 1.8 + i * 0.16))
            if sa > 0:
                c.set_source_rgba(*INK, 0.35 * sa); c.set_line_width(2)
                c.move_to(x + advs[i] / 2, 0); c.line_to(x + advs[i] / 2, y - size * 0.72); c.stroke()
        x += advs[i]
    # the dot bounces in and becomes the mark
    dx = x + 30 + dot_r
    bt = prog(t, 1.3, 2.4)
    if bt > 0:
        bounce = abs(math.sin(bt * math.pi * 3)) * (1 - bt) ** 1.6
        y = base - rise - dot_r - bounce * 420
        sq = 1 + 0.35 * math.exp(-((bt * 3) % 1) * 12) * (1 - bt) if bt < 1 else 1
        morph = eio_cubic(prog(t, 3.0, 3.6))
        grow = 1 + 0.25 * morph
        c.save(); c.translate(dx, y); c.scale(sq * grow, grow / sq)
        r = dot_r; rr = lerp(r, r * 0.38, morph)
        rrect(c, -r, -r, 2 * r, 2 * r, rr); c.set_source_rgb(*CLAY); c.fill()
        if morph > 0.5:                                    # kiln mouth: an arch cut-out
            k = prog(morph, 0.5, 1)
            c.set_source_rgb(*SAND); c.move_to(-r * 0.42 * k, r * 0.62)
            c.line_to(-r * 0.42 * k, r * 0.05); c.arc(0, r * 0.05, r * 0.42 * k, math.pi, 0)
            c.line_to(r * 0.42 * k, r * 0.62); c.close_path(); c.fill()
        c.restore()
    # end card
    a = prog(t, 5.0, 5.5)
    if a > 0:
        reveal(c, "Made slowly. Built to last.", W / 2, 690, 46, t, 5.0, MUTE, face="URW Bookman", italic=True,
               bold=False, stagger=0.015, dur=0.5)
        k = eo_back(prog(t, 5.6, 6.0), 1.6)
        if k > 0:
            bw, bh = 420, 84
            hov = eio_cubic(prog(t, 6.7, 6.9)) * (1 - eio_cubic(prog(t, 7.5, 7.7)))
            c.save(); c.translate(W / 2, 800); c.scale(k * (1 + 0.04 * hov), k * (1 + 0.04 * hov))
            rrect(c, -bw / 2, -bh / 2, bw, bh, bh / 2); c.set_source_rgb(*lerpc(INK, CLAY, hov)); c.fill()
            centred(c, "Shop the collection", -18, 10, 28, "URW Gothic", SAND, bold=True)
            ax = 160 + 8 * hov
            c.set_source_rgb(*SAND); c.set_line_width(3.5); c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.move_to(ax - 18, 0); c.line_to(ax + 6, 0); c.move_to(ax - 4, -10); c.line_to(ax + 6, 0); c.line_to(ax - 4, 10); c.stroke()
            c.restore()
            # pointer
            px = lerp(1500, W / 2 + 120, eio_cubic(prog(t, 6.0, 6.7))); py = lerp(1000, 820, eio_cubic(prog(t, 6.0, 6.7)))
            if t > 6.0:
                c.save(); c.translate(px, py); c.scale(1.3, 1.3)
                c.move_to(0, 0); c.line_to(0, 22); c.line_to(6, 17); c.line_to(10, 26); c.line_to(14, 24); c.line_to(10, 15)
                c.line_to(17, 15); c.close_path(); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK)
                c.set_line_width(1.4); c.stroke(); c.restore()

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0.3, grain_amt=2.5, vignette=0.12).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    for i in range(len(WORD)):
        t0 = 0.3 + i * 0.16
        m.add(sfx.whoosh(0.25, 800, 3000), t0, 0.08)
        m.add(sfx.boing(300 + i * 40, 140 + i * 20, 0.5), t0 + 0.17, 0.25, -0.4 + i * 0.27)
    for k in range(3):
        m.add(sfx.tock(1500 - k * 200, 0.06), 1.3 + (k + 0.5) / 3 * 1.1 - 0.18, 0.4 * (1 - k * 0.25))
    m.add(sfx.glide(400, 900, 0.5), 3.0, 0.1, rev=0.3); m.add(sfx.bell(sfx.note(79), 1.6), 3.55, 0.12, rev=0.4)
    for n_ in (55, 59, 62, 67): m.add(sfx.rhodes(sfx.note(n_), 3.0), 5.0, 0.05, rev=0.3)
    m.add(sfx.boing(700, 400, 0.18), 5.62, 0.12)
    m.add(sfx.tock(2200, 0.03), 6.7, 0.25)
    m.master(path, rt=1.3, wet=0.25)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "11_spring_wordmark", make_audio)
