#!/usr/bin/env python3
"""09 · STICKER BOMB — die-cut stickers slapped down on the beat."""
from kit import *

DUR, FPS = 8.0, 60
BG = rgb("#1C1B1A")
ORANGE, MINT, LILAC, YELLOW, PINK, CREAM, INK = (rgb(h) for h in
    ("#FF5A1F", "#7CF2C1", "#B9A8FF", "#FFD23F", "#FF8FC7", "#FFF8EE", "#141313"))
# (time, text, x, y, size, kind, fill, text colour, rotation)
STICKERS = [
    (0.50, "hey", 520, 330, 150, "pill", ORANGE, INK, -0.12),
    (0.75, "you", 1380, 300, 130, "circle", MINT, INK, 0.16),
    (1.25, "yes,", 760, 640, 120, "word", YELLOW, INK, 0.06),
    (1.50, "YOU", 1240, 700, 170, "burst", PINK, INK, -0.1),
    (2.00, "new", 360, 800, 110, "pill", LILAC, INK, 0.1),
    (2.25, "drop", 1600, 560, 120, "pill", CREAM, INK, -0.08),
    (2.75, "limited", 980, 420, 100, "word", MINT, INK, -0.04),
    (3.00, "free", 300, 520, 110, "circle", YELLOW, INK, -0.2),
    (3.25, "10:00", 1520, 860, 90, "pill", ORANGE, CREAM, 0.12),
    (3.50, "wow", 1650, 220, 110, "burst", LILAC, INK, 0.08),
    (3.75, "ok", 620, 150, 100, "circle", PINK, INK, 0.2),
]
FINAL_T = 4.5

def sticker_path(c, kind, w, h, pad):
    if kind == "pill": rrect(c, -w / 2 - pad, -h / 2 - pad, w + 2 * pad, h + 2 * pad, h / 2 + pad)
    elif kind == "circle":
        r = max(w, h) / 2 + pad; c.new_sub_path(); c.arc(0, 0, r, 0, 2 * math.pi)
    elif kind == "burst":
        r = max(w, h) / 2 + pad; n = 18
        for i in range(2 * n):
            rr = r * (1.0 if i % 2 == 0 else 0.84); a = i * math.pi / n
            (c.move_to if i == 0 else c.line_to)(rr * math.cos(a), rr * math.sin(a))
        c.close_path()

def sticker(c, text, size, kind, fill, tcol, land):
    """`land` 0..1: falling onto the surface (big + high shadow) -> stuck."""
    font(c, "URW Gothic", size, True); e = c.text_extents(text)
    w, h = e.x_advance, size * 0.78
    lift = 1 - land
    sc = 1 + 0.7 * lift
    c.save(); c.scale(sc, sc)
    sq = 1 + 0.08 * math.sin(min(1, land * 1.3) * math.pi) * (land < 1)
    c.scale(sq, 1 / sq)
    def body(pad_extra=0):
        if kind == "word":
            c.move_to(-w / 2, h / 2 - size * 0.12); c.text_path(text)
        else:
            sticker_path(c, kind, w, h, size * 0.22 + pad_extra)
    # shadow
    c.save(); c.translate(6 + 30 * lift, 10 + 50 * lift)
    if kind == "word":
        c.set_line_width(size * 0.26); c.set_line_join(cairo.LINE_JOIN_ROUND); body(); c.set_source_rgba(0, 0, 0, 0.35 * (1 - 0.5 * lift))
        c.stroke()
    else:
        body(size * 0.08); c.set_source_rgba(0, 0, 0, 0.35 * (1 - 0.5 * lift)); c.fill()
    c.restore()
    # white die-cut border
    if kind == "word":
        c.set_line_width(size * 0.24); c.set_line_join(cairo.LINE_JOIN_ROUND); body(); c.set_source_rgb(*CREAM); c.stroke()
        body(); c.set_source_rgb(*fill); c.fill()
        c.set_line_width(2); body(); c.set_source_rgba(0, 0, 0, 0.25); c.stroke()
    else:
        body(size * 0.08); c.set_source_rgb(*CREAM); c.fill()
        body(); c.set_source_rgb(*fill); c.fill()
        c.move_to(-w / 2, h / 2 - size * 0.12); c.set_source_rgb(*tcol); c.show_text(text)
    # sheen
    g = cairo.LinearGradient(-w, -h, w, h)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.0); g.add_color_stop_rgba(0.45, 1, 1, 1, 0.16); g.add_color_stop_rgba(0.55, 1, 1, 1, 0)
    if kind != "word": body(size * 0.08); c.set_source(g); c.fill()
    c.restore()

def draw(c, t):
    c.set_source_rgb(*BG); c.paint()
    # concrete speckle
    r = random.Random(3)
    for _ in range(900):
        c.set_source_rgba(1, 1, 1, r.uniform(0.01, 0.05)); c.arc(r.uniform(0, W), r.uniform(0, H), r.uniform(0.5, 2.2), 0, 6.3); c.fill()
    shake = 0
    for (t0, *_rest) in STICKERS + [(FINAL_T, )]:
        if 0 <= t - t0 - 0.12 < 0.12: shake = 1 - (t - t0 - 0.12) / 0.12
    c.save()
    if shake: rr = random.Random(int(t * 120)); c.translate(rr.uniform(-6, 6) * shake, rr.uniform(-6, 6) * shake)
    off = eio_cubic(prog(t, 5.6, 6.5))
    for k, (t0, text, x, y, size, kind, fill, tcol, rot) in enumerate(STICKERS):
        if t < t0: continue
        land = eo_cubic(prog(t, t0, t0 + 0.14))
        fly = off * (1.0 + 0.3 * (k % 3))
        dx, dy = (x - W / 2 + 1) * fly * 3.4, (y - H / 2) * fly * 3.4 - 500 * fly
        c.save(); c.translate(x + dx, y + dy); c.rotate(rot + (1 - land) * 0.25 * (1 if k % 2 else -1) + fly * 2 * (k % 2 - 0.5))
        sticker(c, text, size, kind, fill, tcol, land); c.restore()
    if t >= FINAL_T:
        land = eo_cubic(prog(t, FINAL_T, FINAL_T + 0.16))
        c.save(); c.translate(W / 2, H / 2 + 20); c.rotate(-0.05 + (1 - land) * 0.2)
        sticker(c, "stick around.", 200 + 30 * prog(t, 5.6, 6.6), "pill", CREAM, INK, land); c.restore()
    c.restore()

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0, grain_amt=3.5, vignette=0.25).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    for k, (t0, *_r) in enumerate(STICKERS):
        m.add(sfx.thud(0.18), t0 + 0.12, 0.5, (-0.5, 0.5)[k % 2])
        y, u = sfx.sweep(0.12, 2000, 6000, 1.0); m.add(y * (1 - u), t0 + 0.11, 0.25, (-0.5, 0.5)[k % 2])
    m.add(sfx.thud(0.4), FINAL_T + 0.14, 1.0); m.add(sfx.clap(), FINAL_T + 0.14, 0.5, rev=0.3)
    for b in np.arange(0.5, 6.5, 0.5): m.add(sfx.kick(0.4, 140, 45), b, 0.55)
    for b in np.arange(1.0, 6.5, 1.0): m.add(sfx.snare(), b, 0.35, rev=0.15)
    for b in np.arange(0.5, 6.5, 0.25): m.add(sfx.hat(0.04, 120), b, 0.06, 0.3)
    roots = [45, 45, 48, 43]
    for e in np.arange(0.5, 6.5, 0.25): m.add(sfx.bass(sfx.note(roots[int(e // 1.5) % 4]), 0.2, 700), e, 0.25)
    m.add(sfx.whoosh(0.8, 300, 7000), 5.6, 0.4, rev=0.2)
    m.add(sfx.bell(sfx.note(81), 1.4), 7.3, 0.1, rev=0.4)
    m.master(path, rt=1.0, wet=0.18)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "09_sticker_bomb", make_audio)
