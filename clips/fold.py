#!/usr/bin/env python3
"""19 · FOLD — a folded note opens into a poster, then collapses into an accordion."""
from kit import *

DUR, FPS = 9.0, 60
TABLE, PAPERB, INK = rgb("#CEC8BD"), rgb("#EEE7DA"), rgb("#141414")
YEL, BLU, RED = rgb("#F5C400"), rgb("#1E3FBF"), rgb("#E8412B")
PW, PH = 1200, 760
PX, PY = W / 2 - PW / 2, H / 2 - PH / 2

def poster_surface():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, PW, PH); c = cairo.Context(s)
    c.set_source_rgb(0.97, 0.95, 0.90); c.paint()
    c.set_source_rgb(*YEL); c.rectangle(0, 0, PW / 2, PH / 2); c.fill()
    c.set_source_rgb(*BLU); c.arc(PW * 0.75, PH * 0.27, 150, 0, 2 * math.pi); c.fill()
    c.set_source_rgb(*RED); c.move_to(0, PH); c.arc(0, PH, 330, -math.pi / 2, 0); c.close_path(); c.fill()
    c.set_source_rgb(*INK)
    for k in range(7): c.rectangle(PW * 0.55 + k * 34, PH * 0.56, 16, PH * 0.38); c.fill()
    font(c, "URW Gothic", 190, True); c.move_to(48, PH * 0.47); c.show_text("unfold")
    for i, line in enumerate(("A PAPER STUDY", "NO. 19 · AUGUST 2026", "FOUR FOLDS, ONE SHEET")):
        plain(c, line, 52, PH * 0.47 + 50 + i * 26, 16, INK, face="Nimbus Sans", track=4)
    return s
POSTER = poster_surface()

def face(c, sx0, sy0, sw, sh, quad, frontside, shade):
    """draw the parallelogram already set up in c's matrix: a poster region or the paper back"""
    if frontside:
        c.save(); c.rectangle(0, 0, sw, sh); c.clip()
        c.set_source_surface(POSTER, -sx0, -sy0); c.paint(); c.restore()
    else:
        c.set_source_rgb(*PAPERB); c.rectangle(0, 0, sw, sh); c.fill()
    if shade:
        c.set_source_rgba(0, 0, 0, shade); c.rectangle(0, 0, sw, sh); c.fill()

def flap_h(c, hinge_x, y, w, h, ang, src_x, src_y, mirror):
    """flap hinged on a vertical line; ang 0 = lying open to the right of the hinge, pi = folded over to the left"""
    k = math.cos(ang); front = k >= 0
    c.save(); c.translate(hinge_x, y)
    if front: c.scale(max(1e-3, k), 1)
    else: c.scale(min(-1e-3, k), 1)
    face(c, src_x, src_y, w, h, None, front, 0.35 * abs(math.sin(ang)) if front else 0.18 * abs(math.sin(ang)))
    c.restore()

def flap_v(c, x, hinge_y, w, h, ang, src_x, src_y):
    k = math.cos(ang); front = k >= 0
    c.save(); c.translate(x, hinge_y)
    c.scale(1, max(1e-3, k) if front else min(-1e-3, k))
    face(c, src_x, src_y, w, h, None, front, 0.35 * abs(math.sin(ang)) if front else 0.18 * abs(math.sin(ang)))
    c.restore()

def unfold(c, t):
    a1 = math.pi * (1 - eio_cubic(prog(t, 0.9, 2.1)))      # right half opens
    a2 = math.pi * (1 - eio_cubic(prog(t, 2.5, 3.7)))      # bottom half opens
    qw, qh = PW / 2, PH / 2
    # shadow under the paper
    vis_w = qw + qw * max(0, math.cos(a1)); vis_h = qh + qh * max(0, math.cos(a2))
    c.save(); c.translate((PW - vis_w) / 2, (PH - vis_h) / 2)
    soft_shadow(c, lambda g: rrect(c, PX - g / 2, PY - g / 2 + 8, vis_w + g, vis_h + g, 4), dy=18, alpha=0.25)
    # bottom half (both quadrants together), hinged at the middle line
    if a2 < math.pi - 1e-3:
        c.save(); c.translate(PX, PY + qh)
        k = math.cos(a2)
        if k >= 0:
            c.scale(1, max(1e-3, k))
            w_now = qw + qw * max(0, math.cos(a1))
            c.save(); c.rectangle(0, 0, w_now, qh); c.clip(); c.set_source_surface(POSTER, 0, -qh); c.paint(); c.restore()
            c.set_source_rgba(0, 0, 0, 0.35 * math.sin(a2)); c.rectangle(0, 0, w_now, qh); c.fill()
        else:
            c.scale(1, min(-1e-3, k)); c.set_source_rgb(*PAPERB); c.rectangle(0, 0, qw * (1 + max(0, math.cos(a1))), qh); c.fill()
            c.set_source_rgba(0, 0, 0, 0.18 * math.sin(a2)); c.rectangle(0, 0, qw * (1 + max(0, math.cos(a1))), qh); c.fill()
        c.restore()
    # top-left quadrant (always visible)
    c.save(); c.translate(PX, PY); c.rectangle(0, 0, qw, qh); c.clip(); c.set_source_surface(POSTER, 0, 0); c.paint(); c.restore()
    # top-right flap
    if a2 >= math.pi - 1e-3 or True:
        flap_h(c, PX + qw, PY, qw, qh, a1, qw, 0, False)
    # crease lines
    op = eio_cubic(prog(t, 3.7, 4.2))
    c.set_source_rgba(0, 0, 0, 0.12 * op); c.set_line_width(1.5)
    c.move_to(PX + qw, PY); c.line_to(PX + qw, PY + PH); c.move_to(PX, PY + qh); c.line_to(PX + PW, PY + qh); c.stroke()
    c.restore()

def accordion(c, t):
    n = 6; sw = PW / n
    a = (math.pi * 0.42) * eio_cubic(prog(t, 5.2, 6.4)) * (1 - eio_cubic(prog(t, 7.4, 8.2)))
    k = math.cos(a); total = PW * k
    x = W / 2 - total / 2
    soft_shadow(c, lambda g: rrect(c, x - g / 2, PY - g / 2 + 8, total + g, PH + g, 4), dy=18, alpha=0.25)
    for i in range(n):
        c.save(); c.translate(x, PY); c.scale(k, 1)
        c.rectangle(0, 0, sw, PH); c.clip(); c.set_source_surface(POSTER, -i * sw, 0); c.paint()
        light = (0.05 if i % 2 == 0 else 0.42) * math.sin(a) / math.sin(math.pi * 0.42)
        g = cairo.LinearGradient(0, 0, sw, 0)
        g.add_color_stop_rgba(0, 0, 0, 0, light * (0.6 if i % 2 else 1)); g.add_color_stop_rgba(1, 0, 0, 0, light)
        c.set_source(g); c.paint()
        c.restore()
        # tilted strips also rise and fall slightly, so the zig-zag reads in depth
        x += sw * k
    c.set_source_rgba(0, 0, 0, 0.18 * math.sin(a)); c.set_line_width(1.5)
    for i in range(1, n):
        xx = W / 2 - total / 2 + i * sw * k; c.move_to(xx, PY); c.line_to(xx, PY + PH); c.stroke()

def draw(c, t):
    c.set_source_rgb(*TABLE); c.paint()
    if t < 0.9:                                             # the folded note slides in
        e = eo_expo(prog(t, 0.0, 0.8))
        c.save(); c.translate((1 - e) * -700, 0); c.rotate((1 - e) * -0.2)
        unfold(c, 0); c.restore()
    elif t < 5.2: unfold(c, t)
    else: accordion(c, t)
    a = prog(t, 8.2, 8.7)
    if a > 0: plain(c, "fold", W / 2, 1010, 40, INK, face="C059", italic=True, align="center", alpha=a)

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0.4, grain_amt=2.5, vignette=0.15).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    m.add(sfx.paper(0.6), 0.0, 0.4, -0.4)
    for t0 in (0.9, 2.5): m.add(sfx.paper(1.1), t0, 0.5); m.add(sfx.thud(0.2), t0 + 1.15, 0.25)
    for t0, d in ((5.2, 1.2), (7.4, 0.8)):
        for k in range(6): m.add(sfx.paper(0.18), t0 + k * d / 6, 0.25, -0.6 + k * 0.24)
    for k, n_ in enumerate((60, 64, 67, 72, 67, 64, 65, 69, 72, 77, 72, 69)):
        m.add(sfx.marimba(sfx.note(n_), 0.4), 0.9 + k * 0.6, 0.08, (-0.3, 0.3)[k % 2], rev=0.25)
    m.add(sfx.bell(sfx.note(84), 1.8), 8.2, 0.1, rev=0.5)
    m.master(path, rt=1.3, wet=0.25)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "19_fold", make_audio)
