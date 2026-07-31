#!/usr/bin/env python3
"""13 · FILM GATE — Super 8 overlay: leader countdown, gate weave, dust, scratches, light leaks, burn-out."""
from kit import *

DUR, FPS = 8.0, 24
CREAM, BROWN = rgb("#FFF1D6"), rgb("#2A1A10")
SCENE_T, BURN_T = 1.6, 6.7

def leader(c, t):
    c.set_source_rgb(0.62, 0.60, 0.56); c.paint()
    cx, cy = W / 2, H / 2
    sec = t % 0.8 / 0.8
    c.set_source_rgb(0.42, 0.40, 0.37); c.move_to(cx, cy)
    c.arc(cx, cy, 700, -math.pi / 2, -math.pi / 2 + 2 * math.pi * sec); c.close_path(); c.fill()
    c.set_source_rgb(0.1, 0.1, 0.1); c.set_line_width(5)
    for r in (300, 360): c.arc(cx, cy, r, 0, 2 * math.pi); c.stroke()
    c.move_to(0, cy); c.line_to(W, cy); c.move_to(cx, 0); c.line_to(cx, H); c.stroke()
    num = "3" if t < 0.8 else "2"
    centred(c, num, cx, cy + 190, 540, "Nimbus Sans", (0.08, 0.08, 0.08), bold=True)

def scene(c, t):
    pan = (t - SCENE_T) * 14
    g = cairo.LinearGradient(0, 0, 0, H)
    for o, h in ((0, "#3B2B5A"), (0.35, "#C2577A"), (0.62, "#F39A54"), (0.78, "#FFD08A"), (1, "#FFD08A")):
        g.add_color_stop_rgb(o, *rgb(h))
    c.set_source(g); c.paint()
    sx, sy = 1260 - pan, 640
    rg = cairo.RadialGradient(sx, sy, 60, sx, sy, 420)
    rg.add_color_stop_rgba(0, 1, 0.93, 0.75, 0.9); rg.add_color_stop_rgba(1, 1, 0.8, 0.5, 0); c.set_source(rg); c.paint()
    c.set_source_rgb(*rgb("#FFE7B8")); c.arc(sx, sy, 120, 0, 2 * math.pi); c.fill()
    for base, amp, fr, ph, col, par in ((700, 60, 0.004, 0.4, "#7A3F5E", 0.4), (790, 50, 0.006, 2.0, "#4A2747", 0.7),
                                        (880, 40, 0.008, 3.1, "#26142A", 1.0)):
        c.move_to(-50, H)
        for x in range(-50, W + 60, 30):
            xx = x + pan * par
            c.line_to(x, base - amp * math.sin(xx * fr + ph) - 18 * math.sin(xx * fr * 3.3))
        c.line_to(W + 60, H); c.close_path(); c.set_source_rgb(*rgb(col)); c.fill()
    for k in range(18):                                     # lake glints
        y = 935 + k * 8
        c.set_source_rgba(1, 0.85, 0.6, 0.25 * (1 - k / 18)); c.set_line_width(2)
        x0 = sx - 150 + 40 * math.sin(t * 3 + k); c.move_to(x0, y); c.line_to(x0 + 300 - k * 10, y); c.stroke()
    a = prog(t, 2.3, 3.2)
    if a > 0:
        centred(c, "summer, ’98", W / 2 - 220, 470, 170, "Z003", CREAM, italic=True, alpha=a)
        centred(c, "home movies  ·  reel 4", W / 2 - 220, 545, 30, "Courier 10 Pitch", CREAM, alpha=prog(t, 3.2, 3.8) * 0.85)

def draw(c, t, f):
    r = random.Random(f * 977)
    c.save()
    c.translate(r.uniform(-3, 3), r.uniform(-2, 2))         # gate weave
    if t < SCENE_T: leader(c, t)
    else: scene(c, t)
    c.restore()
    # light leaks
    for k in range(2):
        lx = W * (0.15 + 0.7 * ((t * 0.07 + k * 0.5) % 1)); ly = H * (0.2 + 0.6 * k)
        lg = cairo.RadialGradient(lx, ly, 10, lx, ly, 600)
        a = 0.22 + 0.15 * math.sin(t * 1.7 + k * 2)
        lg.add_color_stop_rgba(0, 1, 0.45, 0.15, a); lg.add_color_stop_rgba(1, 1, 0.3, 0.1, 0)
        c.set_operator(cairo.OPERATOR_SCREEN); c.set_source(lg); c.paint(); c.set_operator(cairo.OPERATOR_OVER)
    # dust and hair
    for _ in range(r.randint(4, 14)):
        x, y, s = r.uniform(0, W), r.uniform(0, H), r.uniform(1.5, 6)
        c.set_source_rgba(*((0, 0, 0) if r.random() < 0.7 else (1, 1, 1)), r.uniform(0.4, 0.9)); c.arc(x, y, s, 0, 6.3); c.fill()
    if r.random() < 0.35:
        x, y = r.uniform(0, W), r.uniform(0, H)
        c.set_source_rgba(0, 0, 0, 0.6); c.set_line_width(1.6); c.move_to(x, y)
        c.curve_to(x + r.uniform(-40, 40), y + r.uniform(10, 60), x + r.uniform(-60, 60), y + r.uniform(40, 90), x + r.uniform(-50, 50), y + 110); c.stroke()
    # scratches that linger for a few frames
    for k in range(2):
        rr = random.Random((f // 7) * 31 + k)
        if rr.random() < 0.6:
            x = rr.uniform(100, W - 100) + (f % 7) * rr.uniform(-2, 2)
            c.set_source_rgba(1, 1, 1, 0.25); c.set_line_width(1.2); c.move_to(x, 0); c.line_to(x + rr.uniform(-6, 6), H); c.stroke()
    # gate edge
    c.set_source_rgb(0, 0, 0); c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.rectangle(0, 0, W, H); rrect(c, 46, 30, W - 92, H - 60, 70); c.fill(); c.set_fill_rule(cairo.FILL_RULE_WINDING)

def burn(img, t):
    k = prog(t, BURN_T, DUR - 0.25)
    if k <= 0: return img
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - 1400) ** 2 + (yy - 380) ** 2) / 1500 + 0.12 * noise_field(21, 40)
    front = k * 1.25
    hole = np.clip((front - d) / 0.02, 0, 1)[..., None]
    rim = np.exp(-((d - front) / 0.03) ** 2)[..., None]
    scorch = np.clip(1 - (d - front) / 0.08, 0, 1)[..., None] * (1 - hole)
    img = img * (1 - 0.6 * scorch)
    img = img + rim * np.array([60, 160, 255], np.float32) * 1.4      # BGR orange glow
    white = np.array([235, 245, 255], np.float32)
    img = img * (1 - hole) + white * hole * (1 - prog(t, 7.6, DUR))
    return img

def render_frame(n):
    t = n / FPS; f = n
    s, c = new_ctx(); draw(c, t, f)
    img = arr(s)
    if 0 <= t - SCENE_T < 2 / FPS: img = img * 0 + 245                # flash frames at the splice
    flick = 1 + random.Random(f * 13).uniform(-0.06, 0.06)
    img = burn(img * flick, t)
    return finish(img, f, paper=0, grain_amt=7.0, vignette=0.45).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    T_ = sfx.tt(DUR)
    rattle = sfx.bp(sfx.noise(DUR), 800, 3000) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 18 * T_)))
    m.add(rattle * 0.04 + np.sin(2 * np.pi * 50 * T_) * 0.01, 0, 1.0)
    m.add(np.sin(2 * np.pi * 1000 * sfx.tt(0.04)), SCENE_T - 0.04, 0.2)          # the 2-pop
    for k in range(int(DUR * 2)): m.add(sfx.crackle(0.5, 30), k * 0.5, 0.25)
    chords = [[57, 61, 64, 69], [54, 57, 61, 66], [50, 54, 57, 62], [52, 56, 59, 64]]
    for i, ch in enumerate(chords):
        for n_ in ch: m.add(sfx.lp(sfx.rhodes(sfx.note(n_), 1.8, 1.5), 2500), SCENE_T + i * 1.3, 0.06, rev=0.3)
    y, u = sfx.sweep(1.3, 300, 6000, 1.0); m.add(y * u * 1.2, BURN_T, 0.35)
    m.add(sfx.crackle(1.3, 220) * 2, BURN_T, 0.4)
    m.master(path, rt=1.2, wet=0.2, drive=1.2)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "13_film_gate", make_audio)
