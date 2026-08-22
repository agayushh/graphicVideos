"""Shared helpers for the clips: shapes, type, phones, textures."""
import os, sys, math, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studies"))
from fxlib import *          # noqa: F401,F403  (W, H, new_ctx, arr, finish, main, easing, font, plain, reveal ...)
import numpy as np, cairo
import sfx                   # noqa: F401

def rrect(c, x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()

def rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

def text_size(c, s, face, size, bold=False, italic=False, track=0):
    font(c, face, size, bold, italic); return text_w(c, s, track)

def centred(c, s, cx, by, size, face, col, bold=False, italic=False, track=0, alpha=1.0, sx=1.0, sy=1.0, rot=0.0):
    font(c, face, size, bold, italic); w = text_w(c, s, track)
    c.save(); c.translate(cx, by); c.rotate(rot); c.scale(sx, sy)
    c.set_source_rgba(*col, alpha); x = -w / 2
    for ch in s:
        c.move_to(x, 0); c.show_text(ch); x += c.text_extents(ch).x_advance + track
    c.restore(); return w

def soft_shadow(c, build, dx=0, dy=14, blur_steps=6, spread=10, alpha=0.18):
    for k in range(blur_steps, 0, -1):
        c.save(); c.translate(dx, dy * k / blur_steps)
        build(k * spread / blur_steps); c.set_source_rgba(0, 0, 0, alpha / blur_steps); c.fill(); c.restore()

def phone(c, cx, cy, w, h, rot, screen, t, scale=1.0, shadow=True, frame=(0.07, 0.07, 0.08)):
    """Draw a phone centred on (cx, cy); `screen(c, w, h, t)` paints the display in local coords (0,0)-(w,h)."""
    c.save(); c.translate(cx, cy); c.rotate(rot); c.scale(scale, scale)
    R = w * 0.16
    if shadow:
        soft_shadow(c, lambda g: rrect(c, -w / 2 - g / 2, -h / 2 - g / 2 + 10, w + g, h + g, R + g), dy=26, alpha=0.32)
    rrect(c, -w / 2, -h / 2, w, h, R); c.set_source_rgb(*frame); c.fill()
    bz = w * 0.035
    c.save(); rrect(c, -w / 2 + bz, -h / 2 + bz, w - 2 * bz, h - 2 * bz, R - bz); c.clip()
    c.translate(-w / 2 + bz, -h / 2 + bz); screen(c, w - 2 * bz, h - 2 * bz, t)
    c.restore()
    rrect(c, -w * 0.13, -h / 2 + bz + h * 0.012, w * 0.26, h * 0.032, h * 0.016); c.set_source_rgb(0, 0, 0); c.fill()
    rrect(c, -w / 2 + 1, -h / 2 + 1, w - 2, h - 2, R); c.set_source_rgba(1, 1, 1, 0.12); c.set_line_width(2); c.stroke()
    c.restore()

def status_bar(c, w, col, time="10:08"):
    plain(c, time, 34, 44, 22, col, face="Nimbus Sans", bold=True)
    for i in range(4):
        c.set_source_rgba(*col, 1); c.rectangle(w - 110 + i * 9, 40 - i * 4, 6, 6 + i * 4); c.fill()
    rrect(c, w - 64, 26, 38, 18, 5); c.set_source_rgba(*col, 1); c.set_line_width(2); c.stroke()
    c.rectangle(w - 61, 29, 26, 12); c.fill()

_noise = {}
def noise_field(seed, scale, shape=(H, W)):
    """Smooth value noise in [-1, 1] at full resolution (cached)."""
    key = (seed, scale, shape)
    if key not in _noise:
        from scipy.ndimage import zoom
        g = np.random.default_rng(seed)
        small = g.normal(0, 1, (shape[0] // scale + 2, shape[1] // scale + 2))
        f = zoom(small, scale, order=3)[:shape[0], :shape[1]]
        _noise[key] = (f / (np.abs(f).max() + 1e-6)).astype(np.float32)
    return _noise[key]

def surface_from_rgba(rgb_bgr, alpha):
    """numpy BGR float (0-255) + alpha (0-1) -> premultiplied cairo surface (keep the returned buffer alive)."""
    buf = np.empty((H, W, 4), np.uint8)
    a = np.clip(alpha, 0, 1)[..., None]
    buf[..., :3] = np.clip(rgb_bgr * a, 0, 255).astype(np.uint8); buf[..., 3] = (a[..., 0] * 255).astype(np.uint8)
    return cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, W, H, W * 4), buf

def bezier(p0, p1, p2, p3, n=40):
    return [tuple((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * cc + u ** 3 * d
                  for a, b, cc, d in zip(p0, p1, p2, p3)) for u in np.linspace(0, 1, n)]

def overlay(img, surf):
    """composite a cairo surface (premultiplied, drawn over transparency) onto a float BGR image"""
    surf.flush(); a = np.ndarray((H, W, 4), np.uint8, surf.get_data()).astype(np.float32)
    return img * (1 - a[:, :, 3:4] / 255) + a[:, :, :3]

def bloom(img, threshold=170, amount=1.0, radii=(5, 18)):
    """soft glow from the bright parts of a float BGR image"""
    from scipy.ndimage import gaussian_filter
    hi = np.clip(img - threshold, 0, None)
    small = hi.reshape(H // 4, 4, W // 4, 4, 3).mean((1, 3))
    g = sum(gaussian_filter(small, (r, r, 0)) for r in radii)
    return img + np.repeat(np.repeat(g, 4, 0), 4, 1) * amount

def endcard_line(c, s, y, size, col, t, t0, face="URW Gothic", bold=True, italic=False, track=0, align="center", x=None):
    reveal(c, s, W / 2 if x is None else x, y, size, t, t0, col, face=face, bold=bold, italic=italic,
           stagger=0.02, dur=0.55, align=align, track=track)
