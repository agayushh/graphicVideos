#!/usr/bin/env python3
"""KINETIC — a type study. Every word does what it says."""
from fxlib import *
import sfx

DUR, FPS = 10.0, 60
PAPER = (0.949, 0.941, 0.922); BLACK = (0.07, 0.07, 0.07); RED = (0.91, 0.20, 0.11)
GOTH, NARROW, SERIF = "URW Gothic", "Nimbus Sans Narrow", "C059"

def word(c, s, cx, by, size, face=GOTH, bold=True, italic=False, col=BLACK, sx=1.0, sy=1.0, rot=0.0,
         track=0, alpha=1.0):
    """Draw a word centred on cx, sitting on baseline by; scale/rotate about the baseline centre."""
    font(c, face, size, bold, italic); w = text_w(c, s, track)
    c.save(); c.translate(cx, by); c.rotate(rot); c.scale(sx, sy)
    c.set_source_rgba(*col, alpha); x = -w / 2
    for ch in s:
        c.move_to(x, 0); c.show_text(ch); x += c.text_extents(ch).x_advance + track
    c.restore(); return w

def width(c, s, size, face=GOTH, bold=True, italic=False, track=0):
    font(c, face, size, bold, italic); return text_w(c, s, track)

def drop(t, t0, dur=0.62, h=700):
    """y offset for a word dropped from above that bounces on the baseline; returns (dy, squash)"""
    p = prog(t, t0, t0 + dur)
    if p <= 0: return -h - 200, 1.0
    y = -(1 - eo_bounce(p)) * h
    imp = max(math.exp(-((p - 1 / 2.75) / 0.03) ** 2), 0.6 * math.exp(-((p - 2 / 2.75) / 0.025) ** 2))
    return y, 1 - 0.18 * imp

def s_count(c, t):                   # 0.0 – 1.0   "one,  two —"
    c.set_source_rgb(*PAPER); c.paint()
    size = 250
    w1, w2 = width(c, "one,", size), width(c, "two —", size)
    gap = 90; x0 = W / 2 - (w1 + gap + w2) / 2
    for s, t0, cx, col in (("one,", 0.0, x0 + w1 / 2, BLACK), ("two —", 0.5, x0 + w1 + gap + w2 / 2, RED)):
        p = prog(t, t0, t0 + 0.2)
        if p <= 0: continue
        k = 1 + 1.8 * (1 - eo_back(p, 2.2))
        word(c, s, cx, 620, size, col=col, sx=k, sy=k, alpha=min(1, p * 4))

def s_dance(c, t):                   # 1.0 – 2.5   "type can dance"
    c.set_source_rgb(*PAPER); c.paint()
    size = 210; base = 640
    ws = [width(c, s, size) for s in ("type", "can", "dance")]
    gap = 70; x = W / 2 - (sum(ws) + 2 * gap) / 2
    for k, (s, w) in enumerate(zip(("type", "can", "dance"), ws)):
        dy, sq = drop(t, 1.0 + k * 0.13)
        cx = x + w / 2
        if s != "dance" or t < 1.9:
            word(c, s, cx, base + dy, size, col=RED if s == "dance" else BLACK, sx=2 - sq, sy=sq)
        else:                         # letters dance individually once it lands
            font(c, GOTH, size, True); lx = cx - w / 2
            for i, ch in enumerate(s):
                a = c.text_extents(ch).x_advance
                bob = -abs(math.sin((t - 1.9) * 9 + i * 0.9)) * 38
                rot = 0.12 * math.sin((t - 1.9) * 9 + i * 0.9 + 0.8)
                c.save(); c.translate(lx + a / 2, base + bob); c.rotate(rot)
                c.set_source_rgb(*RED); c.move_to(-a / 2, 0); c.show_text(ch); c.restore()
                lx += a
        x += w + gap

def s_letit(c, t):                   # 2.5 – 3.5   "if you let it."  revealed behind a red bar
    c.set_source_rgb(*PAPER); c.paint()
    size = 190; base = 620
    w = width(c, "if you let it.", size, SERIF, False, True)
    x0 = W / 2 - w / 2
    bx = lerp(x0 - 200, x0 + w + 60, eio_cubic(prog(t, 2.55, 3.0)))
    c.save(); c.rectangle(0, 0, bx, H); c.clip()
    word(c, "if you let it.", W / 2, base, size, SERIF, False, True)
    c.restore()
    bw = 70 * (1 - prog(t, 3.0, 3.15))
    if bw > 0.5:
        c.set_source_rgb(*RED); c.rectangle(bx, base - size * 0.82, bw, size * 1.08); c.fill()

def s_stretch(c, t):                 # 3.5 – 4.5
    c.set_source_rgb(*PAPER); c.paint()
    size = 330; w = width(c, "STRETCH", size, NARROW)
    target = 1620 / w
    k = lerp(0.32, target, eo_elastic(prog(t, 3.55, 4.25), 0.38))
    word(c, "STRETCH", W / 2, 690, size, NARROW, sx=k, sy=1 - 0.12 * (k - 1) / (target - 1 + 1e-6))
    c.set_source_rgb(*RED); lw = w * k
    c.rectangle(W / 2 - lw / 2, 730, lw, 16); c.fill()

def s_squash(c, t):                  # 4.5 – 5.5
    c.set_source_rgb(*RED); c.paint()
    size = 300; base = 720
    p = prog(t, 4.5, 4.78)
    y = base - (1 - p * p) * 900
    sx = sy = 1.0
    if t >= 4.78:
        e = eo_elastic(prog(t, 4.78, 5.4), 0.3)
        sy = lerp(0.48, 1.0, e); sx = lerp(1.5, 1.0, e)
    elif p > 0.7:
        sy = 1 + 0.25 * (p - 0.7) / 0.3; sx = 1 / sy
    word(c, "squash", W / 2, y, size, sx=sx, sy=sy)

def s_spin(c, t):                    # 5.5 – 6.5
    c.set_source_rgb(*BLACK); c.paint()
    size = 300; base = 650
    k = 1 - 0.55 * eio_cubic(prog(t, 6.0, 6.35))
    font(c, GOTH, size * k, True); w = text_w(c, "spin"); lx = W / 2 - w / 2
    for i, ch in enumerate("spin"):
        a = c.text_extents(ch).x_advance
        r = 2 * math.pi * eio_cubic(prog(t, 5.52 + i * 0.07, 5.95 + i * 0.07))
        cy = base - size * k * 0.36
        c.save(); c.translate(lx + a / 2, cy); c.rotate(r); c.set_source_rgb(*PAPER)
        c.move_to(-a / 2, size * k * 0.36); c.show_text(ch); c.restore(); lx += a
    ring = eo_expo(prog(t, 6.0, 6.3))
    if ring > 0:
        s = "spin · spin · spin · spin · "
        font(c, GOTH, 66, True); R = 330
        total = text_w(c, s, 6); ang0 = -(t - 6.0) * 2.4
        a = ang0
        for ch in s:
            adv = c.text_extents(ch).x_advance + 6
            c.save(); c.translate(W / 2 + R * math.cos(a), base - 110 + R * math.sin(a)); c.rotate(a + math.pi / 2)
            c.set_source_rgba(*RED, ring); c.move_to(-adv / 2, 0); c.show_text(ch); c.restore()
            a += adv / total * 2 * math.pi

def s_repeat(c, t):                  # 6.5 – 7.5
    c.set_source_rgb(*PAPER); c.paint()
    size = 132; rows = 10; rh = 108
    unit = "REPEAT  "
    font(c, NARROW, size, True); uw = text_w(c, unit, 2)
    for r in range(rows):
        p = eo_expo(prog(t, 6.5 + r * 0.035, 6.85 + r * 0.035))
        if p <= 0: continue
        y = 80 + r * rh + size * 0.72 - (1 - p) * 140
        d = 1 if r % 2 else -1
        off = (d * (t - 6.5) * 420) % uw - uw
        col = RED if r == 5 else BLACK
        for k in range(int(W / uw) + 3):
            plain(c, unit, off + k * uw, y, size, col, face=NARROW, bold=True, track=2, alpha=p)

def s_stop(c, t):                    # 7.5 – 8.5   nothing moves.
    c.set_source_rgb(*RED); c.paint()
    word(c, "stop.", W / 2, 690, 420, col=BLACK)

def s_outro(c, t):                   # 8.5 – 10
    c.set_source_rgb(*PAPER); c.paint()
    words = ["stretch,", "squash,", "spin,", "repeat,", "stop."]
    size = 74; gap = 26
    ws = [width(c, s, size, SERIF, False, True) for s in words]
    x = W / 2 - (sum(ws) + gap * 4) / 2
    for k, (s, w) in enumerate(zip(words, ws)):
        p = eo_expo(prog(t, 8.6 + k * 0.13, 9.05 + k * 0.13))
        if p > 0:
            plain(c, s, x, 560 + (1 - p) * 30, size, RED if k == 4 else BLACK, face=SERIF, italic=True, alpha=p)
        x += w + gap
    a = prog(t, 9.35, 9.8)
    plain(c, "A  KINETIC  TYPE  STUDY  —  NO. 2", W / 2, 640, 20, lerpc(BLACK, PAPER, 0.45), face="Nimbus Sans",
          track=5, align="center", alpha=a)

SCENES = [(1.0, s_count), (2.5, s_dance), (3.5, s_letit), (4.5, s_stretch), (5.5, s_squash),
          (6.5, s_spin), (7.5, s_repeat), (8.5, s_stop), (99, s_outro)]

def render_frame(n):
    t = n / FPS
    s, c = new_ctx()
    for end, fn in SCENES:
        if t < end: fn(c, t); break
    return finish(arr(s), n, paper=0.18, grain_amt=2.5, vignette=0.08).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    m.add(sfx.kick(0.6, 160, 40), 0.0, 0.9); m.add(sfx.clap(), 0.0, 0.5, rev=0.3)
    m.add(sfx.kick(0.6, 160, 40), 0.5, 0.9); m.add(sfx.clap(), 0.5, 0.5, rev=0.3)
    for b in np.arange(1.0, 7.5, 0.5): m.add(sfx.kick(), b, 0.7)
    for b in np.arange(1.5, 7.5, 1.0): m.add(sfx.snare(), b, 0.45, rev=0.2)
    for b in np.arange(1.25, 7.5, 0.5): m.add(sfx.hat(), b, 0.12, 0.3)
    roots = [45, 41, 48, 43]
    for e in np.arange(1.0, 7.5, 0.25):
        if int(round(e * 4)) % 4 == 3: continue
        m.add(sfx.bass(sfx.note(roots[int(e // 2) % 4])), e, 0.3)
    for k in range(3):                                   # bounces: three per word
        for p, g in ((1 / 2.75, 1.0), (2 / 2.75, 0.5), (2.5 / 2.75, 0.25)):
            m.add(sfx.boing(520 - k * 60, 200 - k * 20), 1.0 + k * 0.13 + p * 0.62, 0.18 * g, -0.4 + k * 0.4)
    for i in range(5): m.add(sfx.glide(500 + i * 90, 900 + i * 120, 0.15), 1.9 + i * 0.11, 0.05)
    m.add(sfx.whoosh(0.45, 600, 7000), 2.55, 0.25, -0.3)
    m.add(sfx.glide(160, 900, 0.7, 0.06), 3.55, 0.22, rev=0.2)
    m.add(sfx.whoosh(0.28, 300, 4000), 4.5, 0.2); m.add(sfx.thud(), 4.78, 0.8)
    m.add(sfx.glide(300, 110, 0.35, 0.15), 4.8, 0.2)
    m.add(sfx.glide(300, 1600, 0.5, 0.25), 5.52, 0.14, -0.3); m.add(sfx.glide(1600, 400, 0.5, 0.25), 6.0, 0.1, 0.3)
    for k, e in enumerate(np.arange(6.5, 7.5, 0.0625)):  # stutter
        m.add(sfx.marimba(sfx.note([69, 72, 76][k % 3]), 0.08), e, 0.12, (-0.5, 0.5)[k % 2])
    m.add(sfx.glide(220, 40, 0.18), 7.32, 0.25)          # tape-stop into silence
    m.add(sfx.tock(1200, 0.05), 7.5, 0.4)
    m.add(sfx.kick(0.5), 8.5, 0.6)
    for k in range(5): m.add(sfx.typekey(), 8.6 + k * 0.13, 0.3, -0.4 + k * 0.2)
    m.add(sfx.bell(sfx.note(81), 2.0), 9.1, 0.12, rev=0.5); m.add(sfx.bell(sfx.note(76), 2.0), 9.25, 0.08, rev=0.5)
    m.master(path, rt=1.2, wet=0.2, silence=[(7.56, 8.5)])

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "02_kinetic", make_audio)
