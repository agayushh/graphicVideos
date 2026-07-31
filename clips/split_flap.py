#!/usr/bin/env python3
"""12 · SPLIT-FLAP — a departures board that flips into a launch teaser."""
from kit import *

DUR, FPS = 10.0, 60
WALL, TILE, CHAR, ACCENT = rgb("#121212"), rgb("#1E1E1E"), rgb("#F3EEDF"), rgb("#FF8A1F")
COLS, ROWS = 14, 3
CHARS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:.-"
FLIP = 0.055
BOARDS = [(0.4, ["", "", ""]),
          (0.6, ["GOING LIVE", "FRIDAY", "8:00 PM"]),
          (5.6, ["SEE YOU", "THERE.", ""])]

def pad(s): return s.center(COLS)[:COLS]

def tile_sequence():
    """for every tile: list of (start_time, from_char, to_char) flips"""
    seq = {}
    rng = random.Random(9)
    for r in range(ROWS):
        for col in range(COLS):
            flips, cur = [], " "
            for t0, lines in BOARDS[1:]:
                target = pad(lines[r])[col]
                t = t0 + col * 0.045 + r * 0.12 + rng.uniform(0, 0.08)
                i = CHARS.index(cur)
                steps = (CHARS.index(target) - i) % len(CHARS)
                if steps == 0 and target != " ": steps = len(CHARS)
                for s in range(steps):
                    a, b = CHARS[(i + s) % len(CHARS)], CHARS[(i + s + 1) % len(CHARS)]
                    flips.append((t + s * FLIP, a, b))
                cur = target
            seq[(r, col)] = flips
    return seq
SEQ = tile_sequence()

def state(r, col, t):
    flips = SEQ[(r, col)]
    cur = " "
    for t0, a, b in flips:
        if t < t0: return cur, None, 0
        if t < t0 + FLIP: return a, b, (t - t0) / FLIP
        cur = b
    return cur, None, 0

def glyph(c, ch, x, y, w, h, half, col, shade=0.0):
    """draw top or bottom half of a character tile"""
    c.save()
    c.rectangle(x, y + (0 if half == "top" else h / 2), w, h / 2); c.clip()
    rrect(c, x, y, w, h, 10); c.set_source_rgb(*lerpc(TILE, (0, 0, 0), shade)); c.fill()
    if ch.strip():
        font(c, "Nimbus Sans Narrow", h * 0.78, True); e = c.text_extents(ch)
        c.move_to(x + w / 2 - e.x_advance / 2, y + h / 2 + h * 0.28); c.set_source_rgb(*lerpc(col, (0, 0, 0), shade)); c.show_text(ch)
    c.restore()

def draw(c, t):
    c.set_source_rgb(*WALL); c.paint()
    g = cairo.RadialGradient(W / 2, 300, 50, W / 2, 400, 1100)
    g.add_color_stop_rgba(0, 1, 0.95, 0.85, 0.10); g.add_color_stop_rgba(1, 0, 0, 0, 0); c.set_source(g); c.paint()
    tw, th, gap = 112, 168, 12
    bw = COLS * tw + (COLS - 1) * gap; bh = ROWS * th + (ROWS - 1) * (gap + 18)
    x0, y0 = W / 2 - bw / 2, H / 2 - bh / 2 - 20
    rrect(c, x0 - 34, y0 - 34, bw + 68, bh + 68, 22); c.set_source_rgb(0.06, 0.06, 0.06); c.fill()
    for r in range(ROWS):
        col = ACCENT if (r == 2 and t < 5.6) else CHAR
        for k in range(COLS):
            x, y = x0 + k * (tw + gap), y0 + r * (th + gap + 18)
            a, b, f = state(r, k, t)
            if b is None:
                glyph(c, a, x, y, tw, th, "top", col); glyph(c, a, x, y, tw, th, "bottom", col)
            else:
                glyph(c, b, x, y, tw, th, "top", col)          # next char waiting behind
                glyph(c, a, x, y, tw, th, "bottom", col)       # old bottom still showing
                hy = y + th / 2
                if f < 0.5:                                     # old top flap falls toward us
                    s = math.cos(f * math.pi)
                    c.save(); c.translate(0, hy); c.scale(1, s); c.translate(0, -hy)
                    glyph(c, a, x, y, tw, th, "top", col, shade=0.5 * (1 - s)); c.restore()
                else:                                           # new bottom flap lands
                    s = -math.cos(f * math.pi)
                    c.save(); c.translate(0, hy); c.scale(1, s); c.translate(0, -hy)
                    glyph(c, b, x, y, tw, th, "bottom", col, shade=0.5 * (1 - s)); c.restore()
            c.set_source_rgba(0, 0, 0, 0.9); c.rectangle(x, y + th / 2 - 1.5, tw, 3); c.fill()
            for sx in (x + 4, x + tw - 10):
                c.set_source_rgb(0.03, 0.03, 0.03); c.rectangle(sx, y + th / 2 - 8, 6, 16); c.fill()
    a = prog(t, 8.2, 8.8)
    if a > 0:
        plain(c, "LAUNCH  ·  NO. 01", W / 2, y0 + bh + 110, 22, lerpc(CHAR, WALL, 0.4), face="Nimbus Sans", track=8, align="center", alpha=a)

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0, grain_amt=3.0, vignette=0.3).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    r = np.random.default_rng(4)
    allflips = sorted(t0 for flips in SEQ.values() for t0, _, _ in flips)
    for t0 in allflips:
        m.add(sfx.tock(r.uniform(2600, 4200), 0.025), t0 + FLIP * 0.95, 0.045, r.uniform(-0.8, 0.8))
    m.add(sfx.lp(sfx.noise(DUR), 300) * 0.02, 0, 1.0)
    for b in np.arange(4.0, 9.5, 0.5): m.add(sfx.kick(0.35, 110, 45), b, 0.35)
    for n_ in (57, 60, 64): m.add(sfx.rhodes(sfx.note(n_), 3.5), 3.9, 0.05, rev=0.3)
    for n_ in (55, 59, 62): m.add(sfx.rhodes(sfx.note(n_), 3.5), 7.9, 0.05, rev=0.3)
    m.add(sfx.bell(sfx.note(81), 1.8), 8.2, 0.08, rev=0.4)
    m.master(path, rt=1.0, wet=0.15)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "12_split_flap", make_audio)
