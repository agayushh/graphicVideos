#!/usr/bin/env python3
"""CUT & PASTE — a collage study. Stop-motion on twelves, riso inks, torn paper, rubber stamps."""
from fxlib import *
import random, sfx

DUR, FPS, ANIM = 10.0, 24, 12
NEWS = (0.953, 0.933, 0.886); PINK = (1.0, 0.33, 0.64); BLUE = (0.05, 0.47, 0.75); YELLOW = (1.0, 0.86, 0.12)
INKC = (0.16, 0.15, 0.15); KRAFT = (0.80, 0.66, 0.49); WHITE = (0.99, 0.985, 0.97)

def torn(c, pts, seed, amp=3.0, step=9):
    r = random.Random(seed); out = []
    n = len(pts)
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0); m = max(1, int(L / step))
        nx, ny = (y1 - y0) / (L + 1e-9), -(x1 - x0) / (L + 1e-9)
        for i in range(m):
            u = i / m; d = r.uniform(-amp, amp)
            out.append((x0 + (x1 - x0) * u + nx * d, y0 + (y1 - y0) * u + ny * d))
    c.move_to(*out[0])
    for p in out[1:]: c.line_to(*p)
    c.close_path()

def rect_pts(x, y, w, h): return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]

class Frame:
    """Per-stop-motion-frame randomness: boil + riso misregistration."""
    def __init__(self, t):
        self.f = int(t * ANIM); self.t = self.f / ANIM
        r = random.Random(self.f * 7919)
        self.reg = {PINK: (r.uniform(-2.5, 2.5), r.uniform(-2.5, 2.5)), BLUE: (r.uniform(-2.5, 2.5), r.uniform(-2.5, 2.5)),
                    YELLOW: (r.uniform(-2.5, 2.5), r.uniform(-2.5, 2.5)), INKC: (0, 0)}
    def boil(self, c, seed, amt=1.0):
        r = random.Random(self.f * 131 + seed * 17)
        c.translate(r.uniform(-1.3, 1.3) * amt, r.uniform(-1.3, 1.3) * amt); c.rotate(r.uniform(-0.004, 0.004) * amt)

def hop(F, t0, dur, frm, to):
    """stop-motion move: position quantised to the 12 fps grid, with an overshoot frame"""
    p = prog(F.t, t0, t0 + dur)
    if p <= 0: return None
    e = eo_back(p, 1.4)
    return (lerp(frm[0], to[0], e), lerp(frm[1], to[1], e))

def ink(c, F, col):
    c.set_operator(cairo.OPERATOR_MULTIPLY); c.set_source_rgb(*col)
    dx, dy = F.reg[col]; return dx, dy

def shadow_fill(c, build, col, op=cairo.OPERATOR_OVER):
    c.save(); c.translate(4, 6); build(); c.set_source_rgba(0.2, 0.15, 0.1, 0.25); c.fill(); c.restore()
    build(); c.set_operator(op); c.set_source_rgb(*col); c.fill(); c.set_operator(cairo.OPERATOR_OVER)

# ── pieces ──
def sun(c, F):
    pos = hop(F, 0.0, 0.6, (2300, -300), (1420, 640))
    if not pos: return
    c.save(); c.translate(*pos); F.boil(c, 1)
    dx, dy = ink(c, F, BLUE); c.translate(dx, dy)
    path = lambda: torn(c, [(250 * math.cos(a), 250 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 60, endpoint=False)], 11, 2.5)
    path(); c.set_source_rgba(*BLUE, 0.35); c.fill()
    c.save(); path(); c.clip(); c.set_source_rgb(*BLUE)
    for gx in range(-260, 270, 12):
        for gy in range(-260, 270, 12):
            rr = 4.9 * (0.55 + 0.45 * (1 - (gx + gy + 520) / 1040))
            c.arc(gx + (gy // 12 % 2) * 6, gy, rr, 0, 2 * math.pi); c.fill()
    c.restore(); c.restore(); c.set_operator(cairo.OPERATOR_OVER)

def hill(c, F):
    pos = hop(F, 0.35, 0.55, (0, 600), (0, 0))
    if not pos: return
    c.save(); c.translate(*pos); F.boil(c, 2)
    dx, dy = ink(c, F, PINK); c.translate(dx, dy)
    pts = [(-60, 1140), (-60, 780)] + [(x, 760 - 120 * math.sin(x / 300 + 0.6) - 40 * math.sin(x / 90))
                                       for x in range(0, 1981, 60)] + [(1980, 1140)]
    torn(c, pts, 22, 4); c.set_source_rgb(*PINK); c.fill()
    c.restore(); c.set_operator(cairo.OPERATOR_OVER)

def stripes(c, F):
    for i in range(3):
        pos = hop(F, 0.55 + i * 0.12, 0.4, (-900, 200 + i * 40), (0, 0))
        if not pos: continue
        c.save(); c.translate(*pos); F.boil(c, 3 + i)
        dx, dy = ink(c, F, YELLOW); c.translate(dx, dy)
        c.translate(140, 170 + i * 78); c.rotate(-0.16)
        torn(c, rect_pts(0, 0, 760 - i * 90, 44), 30 + i, 3); c.set_source_rgb(*YELLOW); c.fill()
        c.restore(); c.set_operator(cairo.OPERATOR_OVER)

def newspaper(c, F):
    pos = hop(F, 0.9, 0.5, (-700, 900), (150, 500))
    if not pos: return
    c.save(); c.translate(*pos); F.boil(c, 7); c.rotate(-0.09)
    build = lambda: torn(c, rect_pts(0, 0, 520, 300), 41, 3.5, 7)
    shadow_fill(c, build, (0.90, 0.88, 0.82))
    c.set_source_rgba(*INKC, 0.85); c.rectangle(28, 30, 300, 34); c.fill()
    r = random.Random(5)
    for row in range(9):
        x = 28
        while x < 490:
            w = r.uniform(18, 70)
            if x + w > 492: break
            c.set_source_rgba(*INKC, 0.38); c.rectangle(x, 92 + row * 21, w, 7); c.fill(); x += w + 8
    for (tx, ty, ta) in ((-30, -12, -0.5), (470, 250, 0.4)):
        c.save(); c.translate(tx, ty); c.rotate(ta)
        torn(c, rect_pts(0, 0, 110, 36), int(tx) + 900, 1.5, 6); c.set_source_rgba(1, 0.97, 0.86, 0.6); c.fill()
        c.restore()
    c.restore()

LETTERS_CUT = [("c", "URW Bookman", True, True, WHITE, BLUE, -0.07, 2.0),
               ("u", "URW Gothic", True, False, PINK, INKC, 0.05, 2.333),
               ("t", "C059", True, False, KRAFT, INKC, -0.03, 2.667)]
LETTERS_PASTE = [("p", "Nimbus Sans Narrow", True, False, (0.90, 0.88, 0.82), INKC, 0.06),
                 ("a", "URW Bookman", True, True, BLUE, WHITE, -0.05),
                 ("s", "URW Gothic", True, False, YELLOW, INKC, 0.04),
                 ("t", "C059", False, True, WHITE, PINK, -0.06),
                 ("e", "Courier 10 Pitch", True, False, PINK, INKC, 0.03)]

def scrap_letter(c, F, ch, face, bold, italic, paper, inkcol, rot, x, base, size, t0, seed):
    if F.t < t0: return 0
    font(c, face, size, bold, italic); e = c.text_extents(ch)
    pad = size * 0.12
    k = 1.18 if F.t - t0 < 1.5 / ANIM else 1.0
    c.save(); c.translate(x + e.x_advance / 2, base - size * 0.35); F.boil(c, seed); c.rotate(rot); c.scale(k, k)
    bx, by = -e.width / 2 - pad, -e.height / 2 - pad
    build = lambda: torn(c, rect_pts(bx, by, e.width + 2 * pad, e.height + 2 * pad), seed * 3, 3, 8)
    shadow_fill(c, build, paper)
    c.move_to(-e.width / 2 - e.x_bearing, -e.height / 2 - e.y_bearing)
    if inkcol in (PINK, BLUE): c.set_operator(cairo.OPERATOR_MULTIPLY)
    c.set_source_rgb(*inkcol); c.show_text(ch); c.set_operator(cairo.OPERATOR_OVER)
    c.restore()
    return e.x_advance

def word_cut(c, F):
    x = 190
    for i, (ch, face, b, it, pap, ic, rot, t0) in enumerate(LETTERS_CUT):
        adv = scrap_letter(c, F, ch, face, b, it, pap, ic, rot, x, 430, 250, t0, 50 + i)
        font(c, face, 250, b, it); x += c.text_extents(ch).x_advance + 46

def word_paste(c, F):
    x = 960
    for i, (ch, face, b, it, pap, ic, rot) in enumerate(LETTERS_PASTE):
        scrap_letter(c, F, ch, face, b, it, pap, ic, rot, x, 660, 165, 3.0 + i * 0.167, 70 + i)
        font(c, face, 165, b, it); x += c.text_extents(ch).x_advance + 34
    for k, (tx, ty, ta) in enumerate(((1000, 520, -0.12), (1330, 610, 0.1))):
        if F.t < 4.0 + k * 0.17: continue
        c.save(); c.translate(tx, ty); F.boil(c, 90 + k); c.rotate(ta)
        torn(c, rect_pts(0, 0, 300, 50), 95 + k, 1.5, 7); c.set_source_rgba(1, 0.97, 0.86, 0.55); c.fill()
        c.restore()

_grunge = {}
def grunge(seed):
    if seed not in _grunge:
        from scipy.ndimage import gaussian_filter
        g = np.random.default_rng(seed)
        a = gaussian_filter(g.normal(0, 1, (300, 800)), 2.2)
        a = (a > -0.55).astype(np.float32) * (g.random((300, 800)) > 0.05)
        a = (a * 255).astype(np.uint8)
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, 800)
        buf = np.zeros((300, stride), np.uint8); buf[:, :800] = a
        _grunge[seed] = (cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, 800, 300, stride), buf)
    return _grunge[seed][0]

STAMPS = [(4.667, 400, 910, -0.07, BLUE), (5.333, 960, 945, 0.05, INKC), (6.0, 1530, 905, -0.035, BLUE)]
def stamps(c, F):
    for k, (t0, x, y, rot, col) in enumerate(STAMPS):
        if F.t < t0: continue
        dx, dy = F.reg[col]
        c.save(); c.translate(x + dx, y + dy); F.boil(c, 120 + k, 0.6); c.rotate(rot)
        if F.t - t0 < 1.0 / ANIM: c.scale(1.05, 1.05)
        c.push_group()
        font(c, "Nimbus Sans Narrow", 128, True); w = text_w(c, "REPEAT", 4)
        c.set_source_rgb(*col)
        plain(c, "REPEAT", -w / 2, 45, 128, col, face="Nimbus Sans Narrow", bold=True, track=4)
        c.set_line_width(6); c.rectangle(-w / 2 - 26, -78, w + 52, 148); c.stroke()
        c.set_line_width(2.5); c.rectangle(-w / 2 - 15, -67, w + 30, 126); c.stroke()
        pat = c.pop_group()
        c.set_operator(cairo.OPERATOR_MULTIPLY); c.set_source(pat)
        c.mask_surface(grunge(k + 3), -400, -150)
        c.set_operator(cairo.OPERATOR_OVER); c.restore()

def scribble(c, F):
    p = prog(F.t, 7.6, 8.3)
    if p <= 0: return
    r = random.Random(F.f * 3 + 1)
    c.save(); c.translate(1530, 900)
    n = int(160 * p)
    for i in range(n):
        a = -0.6 + i / 160 * 2 * math.pi * 1.25
        rx, ry = 300 + 14 * math.sin(i * 0.13), 128 + 8 * math.sin(i * 0.21)
        x, y = rx * math.cos(a) + r.uniform(-1.4, 1.4), ry * math.sin(a) + r.uniform(-1.4, 1.4) - i * 0.12
        (c.move_to if i == 0 else c.line_to)(x, y)
    c.set_source_rgba(*INKC, 0.9); c.set_line_width(5); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke(); c.restore()

LABEL = "collage study no. 3"
def label(c, F):
    pos = hop(F, 8.3, 0.25, (2400, 120), (1230, 120))
    if not pos: return
    c.save(); c.translate(*pos); F.boil(c, 200); c.rotate(0.025)
    shadow_fill(c, lambda: torn(c, rect_pts(0, 0, 590, 70), 201, 2.5, 7), WHITE)
    n = int(clamp((F.t - 8.5) / 0.05, 0, len(LABEL)))
    plain(c, LABEL[:n], 30, 47, 34, INKC, face="Courier 10 Pitch")
    c.restore()

def render_frame(n):
    t = n / FPS; F = Frame(t)
    s, c = new_ctx(); c.set_source_rgb(*NEWS); c.paint()
    c.save()
    if any(0 <= F.t - st[0] < 1.0 / ANIM for st in STAMPS):
        c.translate(random.Random(F.f).uniform(-5, 5), random.Random(F.f + 1).uniform(-5, 5))
    for fn in (sun, hill, stripes, newspaper, word_cut, word_paste, stamps, scribble, label):
        fn(c, F)
    c.restore()
    return finish(arr(s), F.f, paper=0.5, grain_amt=4.0, vignette=0.12).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR); B = 60 / 90
    m.add(sfx.crackle(DUR, 40), 0, 0.5)
    chords = [[51, 55, 58, 62], [48, 51, 55, 58], [44, 48, 51, 55], [46, 50, 53, 58]]
    for bar in range(4):
        for n in chords[bar]: m.add(lp_safe(sfx.rhodes(sfx.note(n), 2.8, 1.0)), bar * 4 * B, 0.07, rev=0.25)
    for bar in range(4):
        b0 = bar * 4 * B
        for s, g in ((0, 0.8), (2.5 * B, 0.55)): m.add(sfx.lp(sfx.kick(0.5, 120, 45), 1800), b0 + s, g)
        for s in (B, 3 * B): m.add(sfx.lp(sfx.snare(0.35, 180, 12), 5000), b0 + s, 0.4, rev=0.2)
        for k in range(8): m.add(sfx.hat(0.05, 90), b0 + k * B / 2 + (0.04 if k % 2 else 0), 0.07, 0.3)
        m.add(sfx.bass(sfx.note(chords[bar][0] - 12), 1.2, 400), b0, 0.35)
    for t0 in (0.0, 0.35, 0.55, 0.67, 0.79, 0.9): m.add(sfx.paper(0.3), t0, 0.35, random.uniform(-0.5, 0.5))
    for t0 in (2.0, 2.333, 2.667): m.add(sfx.snip(), t0 - 0.05, 0.6, -0.2); m.add(sfx.paper(0.12), t0, 0.3)
    for i in range(5): m.add(sfx.snip(), 3.0 + i * 0.167 - 0.04, 0.4, 0.3); m.add(sfx.paper(0.1), 3.0 + i * 0.167, 0.2)
    for k in range(2):
        y, u = sfx.sweep(0.22, 900, 6000, 0.8); m.add(y * (1 - u) ** 0.3, 4.0 + k * 0.17, 0.5, 0.2)
    for t0, *_ in STAMPS: m.add(sfx.thud(0.3), t0, 0.9); m.add(sfx.lp(sfx.noise(0.05), 3000), t0, 0.4)
    y, u = sfx.sweep(0.7, 2500, 5000, 1.0)
    m.add(y * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 7 * u * 0.7))), 7.6, 0.35, 0.4)
    m.add(sfx.paper(0.25), 8.28, 0.4, 0.5)
    for i in range(len(LABEL)): m.add(sfx.typekey(), 8.5 + i * 0.05, 0.3, 0.4)
    m.add(sfx.bell(sfx.note(96), 1.5), 8.5 + len(LABEL) * 0.05 + 0.05, 0.12, 0.4, rev=0.3)
    m.master(path, rt=1.4, wet=0.22, drive=1.3)

def lp_safe(x): return sfx.lp(x, 3500)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "03_cut_and_paste", make_audio)
