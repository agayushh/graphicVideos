"""Render pipeline shared by the studies: cairo frames -> numpy finish -> ffmpeg (with audio)."""
import cairo, numpy as np, math, os, sys, subprocess, argparse
from multiprocessing import Pool
from typo import (clamp, prog, lerp, lerpc, eo_expo, eio_expo, eo_cubic, eio_cubic, eo_back,  # noqa
                  font, text_w, plain, reveal)

W, H = 1920, 1080
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "videos")

def new_ctx():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_BEST)
    return s, c

def arr(surf):
    surf.flush()
    return np.ndarray((H, W, 4), np.uint8, surf.get_data())[:, :, :3].astype(np.float32)

def eo_bounce(x):
    n, d = 7.5625, 2.75
    if x < 1 / d: return n * x * x
    if x < 2 / d: x -= 1.5 / d; return n * x * x + 0.75
    if x < 2.5 / d: x -= 2.25 / d; return n * x * x + 0.9375
    x -= 2.625 / d; return n * x * x + 0.984375

def eo_elastic(x, p=0.32):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    return 2 ** (-10 * x) * math.sin((x - p / 4) * (2 * math.pi) / p) + 1

_tex = {}
def paper_texture(strength=1.0, seed=5):
    """Static multiplicative paper texture (blotches + fibres) — paper doesn't move."""
    key = (strength, seed)
    if key not in _tex:
        from scipy.ndimage import zoom, gaussian_filter
        g = np.random.default_rng(seed)
        blot = zoom(g.normal(0, 1, (H // 24 + 1, W // 24 + 1)), 24, order=3)[:H, :W]
        fine = gaussian_filter(g.normal(0, 1, (H, W)), 0.7)
        t = 1 + strength * (0.022 * blot + 0.018 * fine)
        s, c = new_ctx(); c.set_source_rgb(1, 1, 1); c.paint()
        for _ in range(int(500 * strength)):
            x, y = g.uniform(0, W), g.uniform(0, H); a = g.uniform(0, math.pi); L = g.uniform(6, 30)
            c.set_source_rgba(0.55, 0.5, 0.42, g.uniform(0.04, 0.12)); c.set_line_width(0.8)
            c.move_to(x, y); c.curve_to(x + L * 0.3 * math.cos(a + 0.4), y + L * 0.3 * math.sin(a + 0.4),
                                         x + L * 0.7 * math.cos(a - 0.3), y + L * 0.7 * math.sin(a - 0.3),
                                         x + L * math.cos(a), y + L * math.sin(a)); c.stroke()
        fib = arr(s)[:, :, 0] / 255
        _tex[key] = (t * fib)[..., None].astype(np.float32)
    return _tex[key]

_grain = {}
def grain(n, amt):
    if amt not in _grain:
        g = np.random.default_rng(11)
        _grain[amt] = [g.normal(0, amt, (H, W, 1)).astype(np.float32) for _ in range(8)]
    return _grain[amt][n % 8]

def finish(img, n, paper=0.0, grain_amt=3.0, vignette=0.12):
    if paper: img = img * paper_texture(paper)
    if vignette:
        if "v" not in _tex:
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
            _tex["v"] = np.clip(d - 0.4, 0, 1)[..., None] ** 1.5
        img = img * (1 - vignette * _tex["v"])
    if grain_amt: img = img + grain(n, grain_amt)
    return np.clip(img, 0, 255).astype(np.uint8)

def main(render_frame, dur, fps, name, make_audio):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills"); ap.add_argument("--outdir", default=".")
    a = ap.parse_args()
    if a.stills:
        for ts in a.stills.split(","):
            img = np.frombuffer(render_frame(int(round(float(ts) * fps))), np.uint8).reshape(H, W, 3)
            out = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
            np.ndarray((H, W, 4), np.uint8, out.get_data())[:, :, :3] = img
            out.mark_dirty(); out.write_to_png(os.path.join(a.outdir, f"{name}_{float(ts):05.2f}.png"))
        return
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, f"{name}.wav"); make_audio(wav)
    out = os.path.join(OUT, f"{name}.mp4")
    N = int(dur * fps)
    ff = subprocess.Popen(["ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                           "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-maxrate", "14M", "-bufsize", "28M",
                           "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out],
                          stdin=subprocess.PIPE)
    with Pool(int(os.environ.get("RENDER_PROCS", os.cpu_count() - 1))) as pool:
        for b in pool.imap(render_frame, range(N), chunksize=2): ff.stdin.write(b)
    ff.stdin.close(); ff.wait(); print("done", out)
