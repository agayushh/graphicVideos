#!/usr/bin/env python3
"""10 · INCOMING CALL — a call screen rings, gets answered, and the transcript writes itself."""
from kit import *

DUR, FPS = 9.0, 60
NAVY, NIGHT, CREAM, GREEN, RED, MUTE = (rgb(h) for h in ("#0E1630", "#05070F", "#F6F3EC", "#34C77B", "#F0524D", "#8C93A8"))
ANSWER = 4.0
LINE = "Can you start on Monday?"

def screen(c, w, h, t):
    g = cairo.LinearGradient(0, 0, 0, h); g.add_color_stop_rgb(0, 0.11, 0.14, 0.26); g.add_color_stop_rgb(1, 0.03, 0.04, 0.09)
    c.set_source(g); c.paint(); status_bar(c, w, CREAM)
    live = prog(t, ANSWER, ANSWER + 0.5)
    cx = w / 2
    ay = lerp(300, 190, eio_cubic(live)); ar = lerp(96, 60, eio_cubic(live))
    if live < 1:                                            # ringing pulses
        for k in range(3):
            p = ((t * 0.9) + k / 3) % 1
            c.set_source_rgba(*CREAM, 0.22 * (1 - p) * (1 - live)); c.set_line_width(2)
            c.arc(cx, ay, ar + 120 * p, 0, 2 * math.pi); c.stroke()
    ag = cairo.LinearGradient(cx - ar, ay - ar, cx + ar, ay + ar)
    ag.add_color_stop_rgb(0, *rgb("#F2A541")); ag.add_color_stop_rgb(1, *rgb("#E26D5A"))
    c.set_source(ag); c.arc(cx, ay, ar, 0, 2 * math.pi); c.fill()
    centred(c, "NW", cx, ay + ar * 0.3, ar * 0.8, "URW Gothic", CREAM, bold=True)
    ny = ay + ar + 70
    centred(c, "Your next client", cx, ny, 40, "URW Gothic", CREAM, bold=True)
    if live < 1:
        dots = "." * (1 + int(t * 3) % 3)
        centred(c, "incoming call" + dots, cx, ny + 44, 24, "Nimbus Sans", MUTE, alpha=1 - live)
    else:
        sec = int(t - ANSWER - 0.5)
        centred(c, f"00:{max(0, sec):02d}", cx, ny + 44, 24, "Nimbus Sans", GREEN)
    if live < 1:                                            # buttons
        by = h - 150
        for bx, col, ang in ((w * 0.27, RED, math.pi * 0.75), (w * 0.73, GREEN, 0.0)):
            wig = 0.18 * math.sin(t * 22) * (math.sin(t * 3) > 0.3) if col == GREEN else 0
            pr = 1 - 0.12 * math.sin(math.pi * prog(t, ANSWER - 0.15, ANSWER)) if col == GREEN else 1
            c.save(); c.translate(bx, by); c.rotate(wig); c.scale(pr * (1 - live), pr * (1 - live))
            c.set_source_rgb(*col); c.arc(0, 0, 50, 0, 2 * math.pi); c.fill()
            c.rotate(ang); c.set_source_rgb(*CREAM); c.set_line_width(9); c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.arc(0, 6, 20, math.pi * 1.1, math.pi * 1.9); c.stroke(); c.restore()
    else:                                                   # live waveform + transcript
        wy = ny + 120
        for i in range(24):
            amp = (0.25 + 0.75 * abs(math.sin(t * 7 + i * 0.7) * math.sin(t * 3.1 + i * 0.3))) * prog(t, ANSWER + 0.4, ANSWER + 0.8)
            bh = 10 + 70 * amp
            sp = (w - 70) / 24
            rrect(c, 35 + i * sp + sp * 0.25, wy - bh / 2, sp * 0.5, bh, sp * 0.25); c.set_source_rgba(*GREEN, 0.9); c.fill()
        n = int(clamp((t - ANSWER - 1.0) * 16, 0, len(LINE)))
        if n > 0:
            ty = wy + 80
            rrect(c, 30, ty, w - 60, 140, 24); c.set_source_rgba(1, 1, 1, 0.08); c.fill()
            plain(c, "LIVE TRANSCRIPT", 56, ty + 38, 15, MUTE, face="Nimbus Sans", track=3)
            words = LINE[:n]
            font(c, "URW Gothic", 30, True); lines, cur = [], ""
            for wd in words.split(" "):
                if text_w(c, (cur + " " + wd).strip()) > w - 120: lines.append(cur); cur = wd
                else: cur = (cur + " " + wd).strip()
            lines.append(cur)
            for k, ln in enumerate(lines): plain(c, ln, 56, ty + 80 + k * 38, 30, CREAM, face="URW Gothic", bold=True)
        by = h - 58
        c.set_source_rgb(*RED); c.arc(cx, by, 36 * live, 0, 2 * math.pi); c.fill()
        c.save(); c.translate(cx, by); c.scale(live * 0.75, live * 0.75); c.rotate(math.pi * 0.75)
        c.set_source_rgb(*CREAM); c.set_line_width(9); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.arc(0, 6, 20, math.pi * 1.1, math.pi * 1.9); c.stroke(); c.restore()

def draw(c, t):
    g = cairo.RadialGradient(W / 2, H / 2, 50, W / 2, H / 2, 1200)
    g.add_color_stop_rgb(0, *NAVY); g.add_color_stop_rgb(1, *NIGHT); c.set_source(g); c.paint()
    for k, (bx, by, br, col) in enumerate(((420, 300, 380, "#3B4CCA"), (1500, 800, 420, "#E26D5A"), (1550, 250, 260, "#34C77B"))):
        x = bx + 60 * math.sin(t * 0.4 + k); y = by + 40 * math.cos(t * 0.5 + k)
        rg = cairo.RadialGradient(x, y, 10, x, y, br); rg.add_color_stop_rgba(0, *rgb(col), 0.28); rg.add_color_stop_rgba(1, *rgb(col), 0)
        c.set_source(rg); c.paint()
    e = eo_expo(prog(t, 0.0, 0.9))
    ring = 0.03 * math.sin(t * 30) * (t < ANSWER) * (math.sin(t * 3) > 0.3)
    phone(c, W / 2 + 240 * (prog(t, 7.0, 7.8) and eio_cubic(prog(t, 7.0, 7.8))), H / 2 + (1 - e) * 700,
          380, 790, ring, screen, t, 1.08)
    a = prog(t, 7.2, 7.7)
    if a > 0:
        reveal(c, "Never miss", 520, 500, 92, t, 7.2, CREAM, face="URW Gothic", align="center", stagger=0.03, dur=0.5)
        reveal(c, "the call.", 520, 610, 92, t, 7.35, GREEN, face="URW Gothic", align="center", stagger=0.03, dur=0.5)

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0, grain_amt=3.0, vignette=0.2).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    pattern = [(0, 76), (0.15, 79), (0.3, 84), (0.45, 79)]
    for cyc in np.arange(0.6, ANSWER - 0.2, 1.2):          # ringtone
        for o, n_ in pattern: m.add(sfx.marimba(sfx.note(n_), 0.4), cyc + o, 0.18, rev=0.25)
    m.add(sfx.tock(1800, 0.05), ANSWER - 0.08, 0.5)
    m.add(sfx.glide(500, 1200, 0.18), ANSWER + 0.05, 0.15); m.add(sfx.glide(900, 1600, 0.15), ANSWER + 0.2, 0.12)
    for n_ in (60, 64, 67, 71): m.add(sfx.rhodes(sfx.note(n_), 4.5), ANSWER + 0.4, 0.05, rev=0.4)
    for b in np.arange(ANSWER + 0.5, 9.0, 0.5): m.add(sfx.kick(0.35, 110, 45), b, 0.3)
    for b in np.arange(ANSWER + 0.75, 9.0, 0.5): m.add(sfx.hat(), b, 0.06, 0.3)
    for i in range(len(LINE)):
        if LINE[i] != " ": m.add(sfx.typekey(), ANSWER + 1.0 + i / 16, 0.08, 0.3)
    m.add(sfx.bell(sfx.note(84), 2.0), 7.2, 0.1, rev=0.5)
    m.master(path, rt=1.4, wet=0.22)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "10_incoming_call", make_audio)
