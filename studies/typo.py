"""Easing curves and type-setting helpers shared by the studies."""
import cairo, math

SANS, SERIF, MONO = "Nimbus Sans", "Noto Serif Display", "Cascadia Mono"

# ───────────────────────── easing / math ─────────────────────────
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def prog(t, a, b): return clamp((t - a) / (b - a))
def lerp(a, b, k): return a + (b - a) * k
def lerpc(c1, c2, k): return tuple(lerp(a, b, k) for a, b in zip(c1, c2))
def eo_expo(x): return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)
def eio_expo(x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    return 2 ** (20 * x - 10) / 2 if x < 0.5 else (2 - 2 ** (-20 * x + 10)) / 2
def eo_cubic(x): return 1 - (1 - x) ** 3
def eio_cubic(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eo_back(x, s=1.70158):
    x = x - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2

# ───────────────────────── drawing helpers ─────────────────────────
def font(ctx, face, size, bold=False, italic=False):
    ctx.select_font_face(face,
                         cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)

def text_w(ctx, s, track=0):
    return sum(ctx.text_extents(c).x_advance for c in s) + track * (len(s) - 1)

def fill_bg(ctx, c):
    ctx.set_source_rgb(*c); ctx.paint()

def reveal(ctx, s, x, y, size, t, t0, color, face=SANS, bold=True, italic=False,
           stagger=0.035, dur=0.7, align="center", track=0, t_out=None, out_dur=0.55,
           alpha=1.0, stroke=None, clip=None):
    """Per-letter masked rise-in (and optional rise-out)."""
    font(ctx, face, size, bold, italic)
    w = text_w(ctx, s, track)
    x0 = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    ctx.save()
    top, bot = clip if clip else (y - size * 1.05, y + size * 0.36)
    ctx.rectangle(x0 - size, top, w + 2 * size, bot - top)
    ctx.clip()
    cx = x0
    for i, c in enumerate(s):
        adv = ctx.text_extents(c).x_advance
        p = eo_expo(prog(t, t0 + i * stagger, t0 + i * stagger + dur))
        dy = (1 - p) * size * 1.2
        if t_out is not None:
            q = eio_expo(prog(t, t_out + i * stagger * .6, t_out + i * stagger * .6 + out_dur))
            dy -= q * size * 1.2
        if p > 0 and c != " ":
            ctx.move_to(cx, y + dy)
            if stroke:
                ctx.text_path(c); ctx.set_source_rgba(*color, alpha)
                ctx.set_line_width(stroke); ctx.stroke()
            else:
                ctx.set_source_rgba(*color, alpha); ctx.show_text(c)
        cx += adv + track
    ctx.restore()
    return x0, w

def typewriter(ctx, s, x, y, size, t, t0, color, cps=38, track=2, alpha=1.0, align="left",
               cursor=True):
    font(ctx, MONO, size)
    n = int(clamp((t - t0) * cps, 0, len(s)))
    if t < t0: return
    w = text_w(ctx, s, track)
    x0 = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    cx = x0
    ctx.set_source_rgba(*color, alpha)
    for c in s[:n]:
        ctx.move_to(cx, y); ctx.show_text(c)
        cx += ctx.text_extents(c).x_advance + track
    if cursor and (n < len(s) or int(t * 4) % 2 == 0) and t - t0 < len(s) / cps + 0.8:
        ctx.rectangle(cx + 2, y - size * 0.8, size * 0.55, size * 0.95); ctx.fill()

def plain(ctx, s, x, y, size, color, face=MONO, bold=False, italic=False, track=0,
          align="left", alpha=1.0):
    font(ctx, face, size, bold, italic)
    w = text_w(ctx, s, track)
    x0 = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    ctx.set_source_rgba(*color, alpha)
    cx = x0
    for c in s:
        ctx.move_to(cx, y); ctx.show_text(c)
        cx += ctx.text_extents(c).x_advance + track
    return w

