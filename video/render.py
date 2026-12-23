"""SHARRI CENTER -- brand film renderer.

Every frame is drawn from the client's own photographs with a virtual camera:
true 3-D perspective warps of each flyer, parallax bed, animated the Albanian
typography, light passes, film grain and a beat-locked score.

    python3 render.py --aspect tall  --out films/sharri_9x16.mp4

Aspects: tall (1080x1920) | square (1080x1080) | wide (1920x1080)
"""
import argparse
import math
import os
import subprocess
import sys
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import timeline as TL

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
FONT_DIR = os.path.join(ROOT, "fonts")

FONT_FILES = {
    "black": "Montserrat-Black.ttf",
    "extra": "Montserrat-ExtraBold.ttf",
    "bold": "Montserrat-Bold.ttf",
    "semi": "Montserrat-SemiBold.ttf",
    "med": "Montserrat-Medium.ttf",
    "reg": "Montserrat-Regular.ttf",
    "light": "Montserrat-Light.ttf",
    "ital": "Montserrat-Italic.ttf",
}
DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

RED = TL.BRAND_RED
GOLD = TL.GOLD
GOLD_L = TL.GOLD_LIGHT
IVORY = TL.IVORY


# --------------------------------------------------------------- utilities
def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def smoothstep(a, b, x):
    if b == a:
        return 1.0 if x >= b else 0.0
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def ease_out_back(x, k=1.6):
    x = clamp01(x) - 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2


def lerp(a, b, t):
    return a + (b - a) * t


@lru_cache(maxsize=256)
def font(kind, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, FONT_FILES[kind]), int(max(8, size)))


@lru_cache(maxsize=8)
def glyph_font(size):
    return ImageFont.truetype(DEJAVU, int(max(8, size)))


def cover(im, w, h, zoom=1.0, cx=0.5, cy=0.5):
    w, h = max(2, int(w)), max(2, int(h))
    sw, sh = im.size
    k = max(w / sw, h / sh) * zoom
    nw, nh = max(w, int(sw * k + 0.5)), max(h, int(sh * k + 0.5))
    im2 = im.resize((nw, nh), Image.LANCZOS)
    x = int(clamp01(cx) * (nw - w))
    y = int(clamp01(cy) * (nh - h))
    return im2.crop((x, y, x + w, y + h))


def fit(im, w, h):
    w, h = max(2, int(w)), max(2, int(h))
    sw, sh = im.size
    k = min(w / sw, h / sh)
    return im.resize((max(2, int(sw * k + 0.5)), max(2, int(sh * k + 0.5))), Image.LANCZOS)


def round_mask(size, r):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], int(r), fill=255)
    return m


def round_rgb(im, r):
    out = im.convert("RGBA")
    out.putalpha(round_mask(im.size, r))
    return out


def find_coeffs(dst, src):
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        B += [u, v]
    try:
        return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()
    except np.linalg.LinAlgError:
        return [1, 0, 0, 0, 1, 0, 0, 0]


def project(cw, ch, cx, cy, ry=0.0, rx=0.0, rz=0.0, f=2.4):
    """Corners of a cw x ch plane rotated in 3-D and projected, TL TR BR BL."""
    pts = [(-cw / 2, -ch / 2, 0), (cw / 2, -ch / 2, 0), (cw / 2, ch / 2, 0), (-cw / 2, ch / 2, 0)]
    sy_, cy_ = math.sin(math.radians(ry)), math.cos(math.radians(ry))
    sx_, cx_ = math.sin(math.radians(rx)), math.cos(math.radians(rx))
    sz_, cz_ = math.sin(math.radians(rz)), math.cos(math.radians(rz))
    dist = f * max(cw, ch)
    out = []
    for x, y, z in pts:
        x, y = x * cz_ - y * sz_, x * sz_ + y * cz_          # roll
        x, z = x * cy_ + z * sy_, -x * sy_ + z * cy_          # yaw
        y, z = y * cx_ - z * sx_, y * sx_ + z * cx_           # pitch
        k = dist / max(1.0, dist - z)
        out.append((cx + x * k, cy + y * k))
    return out


def warp(src, quad, pad=8):
    xs = [p[0] for p in quad]
    ys = [p[1] for p in quad]
    x0 = int(math.floor(min(xs))) - pad
    y0 = int(math.floor(min(ys))) - pad
    x1 = int(math.ceil(max(xs))) + pad
    y1 = int(math.ceil(max(ys))) + pad
    bw, bh = x1 - x0, y1 - y0
    if bw < 4 or bh < 4:
        return None, (0, 0)
    dst = [(p[0] - x0, p[1] - y0) for p in quad]
    w, h = src.size
    coeffs = find_coeffs(dst, [(0, 0), (w, 0), (w, h), (0, h)])
    out = src.transform((bw, bh), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    return out, (x0, y0)


def add_screen(base, patch, pos, mult=1.0):
    """Screen-blend a small patch onto a full frame without touching the rest."""
    x, y = int(pos[0]), int(pos[1])
    w, h = patch.size
    bx0, by0 = max(0, x), max(0, y)
    bx1, by1 = min(base.width, x + w), min(base.height, y + h)
    if bx1 <= bx0 or by1 <= by0:
        return base
    sub = patch.crop((bx0 - x, by0 - y, bx1 - x, by1 - y))
    if mult != 1.0:
        sub = sub.point(lambda v: int(min(255, v * mult)))
    region = ImageChops.screen(base.crop((bx0, by0, bx1, by1)), sub)
    base.paste(region, (bx0, by0))
    return base


def add_add(base, patch, pos, mult=1.0):
    x, y = int(pos[0]), int(pos[1])
    w, h = patch.size
    bx0, by0 = max(0, x), max(0, y)
    bx1, by1 = min(base.width, x + w), min(base.height, y + h)
    if bx1 <= bx0 or by1 <= by0:
        return base
    sub = patch.crop((bx0 - x, by0 - y, bx1 - x, by1 - y))
    if mult != 1.0:
        sub = sub.point(lambda v: int(min(255, v * mult)))
    region = ImageChops.add(base.crop((bx0, by0, bx1, by1)), sub)
    base.paste(region, (bx0, by0))
    return base


# ----------------------------------------------------------------- layout
class Layout:
    """Per-aspect composition.  True re-framing, not a crop of the 9:16 cut."""

    SPEC = {
        "tall": dict(
            size=(1080, 1920), tscale=1.0,
            card=(0.500, 0.430, 0.920, 0.600),
            float_card=(0.500, 0.520, 0.800, 0.520),
            txt=(0.500, 0.752),
            mark_y=0.072, safe=(0.062, 0.100, 0.938, 0.845),
            final_logo=(0.500, 0.245, 0.400),
            final_txt=(0.500, 0.375),
        ),
        "square": dict(
            size=(1080, 1080), tscale=0.92,
            card=(0.690, 0.500, 0.510, 0.790),
            float_card=(0.660, 0.500, 0.560, 0.760),
            txt=(0.235, 0.400),
            mark_y=0.075, safe=(0.055, 0.090, 0.945, 0.910),
            final_logo=(0.500, 0.250, 0.330),
            final_txt=(0.500, 0.395),
        ),
        "wide": dict(
            size=(1920, 1080), tscale=0.96,
            card=(0.735, 0.500, 0.318, 0.875),
            float_card=(0.735, 0.500, 0.300, 0.800),
            txt=(0.280, 0.400),
            mark_y=0.085, safe=(0.045, 0.090, 0.955, 0.910),
            final_logo=(0.245, 0.480, 0.230),
            final_txt=(0.620, 0.400),
        ),
    }

    def __init__(self, mode):
        self.mode = mode
        s = self.SPEC[mode]
        self.W, self.H = s["size"]
        self.ts = (min(self.W, self.H) / 1080.0) * s["tscale"]
        self.card = s["card"]
        self.float_card = s["float_card"]
        self.txt = s["txt"]
        self.mark_y = s["mark_y"]
        self.safe = s["safe"]
        self.final_logo = s["final_logo"]
        self.final_txt = s["final_txt"]

    TALL_SPEC = {
        "food":    (0.500, 0.415, 0.940, 0.632),
        "drinks":  (0.500, 0.505, 0.820, 0.556),
        "nuts":    (0.500, 0.398, 0.885, 0.604),
        "sweets":  (0.500, 0.415, 0.855, 0.620),
        "hygiene": (0.500, 0.402, 0.925, 0.626),
    }

    def card_spec(self, key):
        if self.mode == "tall":
            return self.TALL_SPEC[key]
        if self.mode == "square":
            return (0.690, 0.500, 0.510, 0.790)
        return (0.735, 0.500, 0.318, 0.875)

    def card_geom(self, spec, aspect):
        fx, fy, fw, fh = spec
        maxw, maxh = self.W * fw, self.H * fh
        cw = min(maxw, maxh * aspect)
        ch = cw / aspect
        return self.W * fx, self.H * fy, cw, ch


# --------------------------------------------------------------- textures
class Textures:
    def __init__(self, L):
        self.L = L
        W, H = L.W, L.H
        # vignette
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        nx = (xx - W / 2) / (W / 2)
        ny = (yy - H / 2) / (H / 2)
        r = np.sqrt(nx ** 2 * 0.82 + ny ** 2 * 1.0)
        v = 1.0 - 0.46 * np.clip((r - 0.42) / 1.05, 0, 1) ** 1.5
        self.vig = np.repeat(v[:, :, None], 3, axis=2).astype(np.float32)

        # grain
        rs = np.random.default_rng(4242)
        gsig = float(os.environ.get('SG_GRAIN', '0.55'))
        self.grain = [rs.normal(0, gsig, (H, W, 1)).astype(np.float32) for _ in range(4)]

        # soft radial glow (white)
        yy, xx = np.mgrid[0:512, 0:512].astype(np.float32)
        rr = np.sqrt((xx - 255.5) ** 2 + (yy - 255.5) ** 2) / 255.5
        self.glow = Image.fromarray((np.exp(-(rr * 2.6) ** 2) * 255).astype(np.uint8))

        # dark shadow blob (soft ellipse)
        rr2 = np.sqrt(((xx - 255.5) / 255.5) ** 2 + ((yy - 255.5) / 180.0) ** 2)
        self.shadow = Image.fromarray((np.clip(1.0 - rr2, 0, 1) ** 1.4 * 255).astype(np.uint8))

        # light streak: soft diagonal shaft, zero at every border
        sw, sh = int(W * 0.34), int(H * 1.45)
        uu, vv = np.meshgrid(np.linspace(0, 1, sw), np.linspace(0, 1, sh))
        core = np.exp(-((uu - 0.5) / 0.155) ** 2)
        vext = np.sin(np.pi * vv) ** 1.6
        mask = (core * vext * 255)
        band = Image.fromarray(np.clip(mask, 0, 255).astype(np.uint8))
        band = band.filter(ImageFilter.GaussianBlur(sw * 0.03))
        band = band.rotate(-17, expand=True, resample=Image.BICUBIC)
        band = band.filter(ImageFilter.GaussianBlur(sw * 0.02))
        self.streak_mask = band
        self.streak = Image.composite(Image.new("RGB", band.size, (255, 255, 255)),
                                      Image.new("RGB", band.size, (0, 0, 0)), band)
        self.streak_gold = Image.composite(Image.new("RGB", band.size, GOLD_L),
                                           Image.new("RGB", band.size, (0, 0, 0)), band)

        # dust particles
        rs2 = np.random.default_rng(77)
        n = 150
        self.dust = np.stack([
            rs2.random(n), rs2.random(n), rs2.random(n) * 2.4 + 0.7,
            rs2.random(n) * 0.9 + 0.25, rs2.random(n) * 6.283,
        ], 1)

        # bokeh
        rs3 = np.random.default_rng(9)
        self.bokeh = np.stack([rs3.random(16), rs3.random(16),
                               rs3.random(16) * 0.55 + 0.30, rs3.random(16) * 6.283], 1)

        # scrims
        self.scrim_bottom = self._scrim(H, W, "bottom")
        self.scrim_full = self._scrim(H, W, "full")

    def _scrim(self, H, W, kind):
        g = Image.new("L", (W, H), 0)
        px = g.load()
        arr = np.zeros((H, 1), dtype=np.float32)
        for y in range(H):
            u = y / (H - 1)
            if kind == "bottom":
                arr[y, 0] = 255 * clamp01((u - 0.44) / 0.56) ** 1.7
            else:
                arr[y, 0] = 255 * (0.55 + 0.45 * abs(2 * u - 1))
        a = np.repeat(arr, W, axis=1)
        return Image.fromarray(a.astype(np.uint8))


# ------------------------------------------------------------ text engine
def draw_letters(ov, text, fnt, color, x, y, align, t, t0, stagger=0.022,
                 rise=26, tracking=0.0, alpha=1.0, max_w=None):
    """Per-letter reveal with tracking; `x` is the anchor for `align`."""
    if t < t0 or alpha <= 0:
        return 0.0
    widths = [fnt.getlength(c) for c in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    if align == "center":
        x -= total / 2
    elif align == "right":
        x -= total
    d = ImageDraw.Draw(ov)
    cx = x
    for i, c in enumerate(text):
        local = clamp01((t - t0 - i * stagger) / 0.34)
        if local > 0:
            a = int(255 * clamp01(ease_out(local) * alpha))
            oy = (1 - ease_out(local)) * rise
            if a > 2 and c != " ":
                d.text((cx, y + oy), c, font=fnt, fill=(color[0], color[1], color[2], a))
        cx += widths[i] + tracking
    return total


def block(ov, L, items, x, y, t, t0, align="center", gap=1.30, stagger=0.022,
          line_stagger=0.13, alpha=1.0, rise=28, max_w=None):
    """items: [(text, fontkind, size_mult, color, tracking_px), ...]"""
    cy = y
    for i, (txt, kind, mult, color, track) in enumerate(items):
        size = L.ts * 62 * mult
        if max_w:
            while size > 14:
                f = font(kind, size)
                wdt = sum(f.getlength(c) for c in txt) + track * L.ts * max(0, len(txt) - 1)
                if wdt <= max_w:
                    break
                size *= 0.955
        f = font(kind, size)
        lh = f.size * 1.0
        draw_letters(ov, txt, f, color, x, cy, align, t, t0 + i * line_stagger,
                     stagger=stagger, rise=rise, tracking=track * L.ts, alpha=alpha)
        cy += lh * gap
    return cy


def hairline(ov, L, cx, y, w, alpha, color=GOLD, thick=2):
    if alpha <= 0 or w <= 1:
        return
    a = int(255 * clamp01(alpha))
    d = ImageDraw.Draw(ov)
    d.rectangle([cx - w / 2, y, cx + w / 2, y + max(1, thick * L.ts)],
                fill=(color[0], color[1], color[2], a))


# ---------------------------------------------------------------- assets
class Assets:
    def __init__(self, L):
        self.L = L
        self.raw = {}
        for name in ("flyer_food", "flyer_drinks", "flyer_nuts", "flyer_sweets",
                     "flyer_hygiene", "logo"):
            self.raw[name] = Image.open(os.path.join(ASSETS, self.path(name))).convert("RGB")
        self.bg = {}
        self.card = {}
        for name, im in self.raw.items():
            self.bg[name] = self._bg(im)
            self.card[name] = self._card(im)

    @staticmethod
    def path(name):
        return {
            "flyer_food": "IMG_0604.jpeg",
            "flyer_drinks": "IMG_0605.jpeg",
            "flyer_nuts": "IMG_0603.jpeg",
            "flyer_sweets": "IMG_0602.jpeg",
            "flyer_hygiene": "IMG_0601.jpeg",
            "logo": "IMG_0608.jpeg",
        }[name]

    def _bg(self, im):
        L = self.L
        b = cover(im, int(L.W * 1.22), int(L.H * 1.22))
        b = b.filter(ImageFilter.GaussianBlur(L.W * 0.030))
        b = ImageEnhance.Brightness(b).enhance(0.40)
        b = ImageEnhance.Color(b).enhance(0.80)
        b = ImageEnhance.Contrast(b).enhance(1.05)
        return Image.blend(b, Image.new("RGB", b.size, (11, 8, 10)), 0.34)

    def _card(self, im):
        L = self.L
        target = int(max(L.W, L.H) * 1.06)
        if max(im.size) > target:
            im = im.resize((int(im.size[0] * target / max(im.size)),
                            int(im.size[1] * target / max(im.size))), Image.LANCZOS)
        im = ImageEnhance.Sharpness(im).enhance(1.12)
        im = ImageEnhance.Contrast(im).enhance(1.02)
        return im


# ---------------------------------------------------------------- scenes
class Film:
    def __init__(self, mode):
        self.L = L = Layout(mode)
        self.T = T = Textures(L)
        self.A = A = Assets(L)
        self.W, self.H = L.W, L.H
        self.blank = Image.new("RGB", (L.W, L.H), (0, 0, 0))

    # ---------- shared builders
    def bg_img(self, name, zoom=1.0, cx=0.5, cy=0.5, dark=1.0):
        L = self.L
        b = self.A.bg[name]
        w = int(b.width / max(0.2, zoom))
        h = int(b.height / max(0.2, zoom))
        x = int((b.width - w) * clamp01(cx))
        y = int((b.height - h) * clamp01(cy))
        out = b.crop((x, y, x + w, y + h)).resize((L.W, L.H), Image.BILINEAR)
        if dark != 1.0:
            out = ImageEnhance.Brightness(out).enhance(dark)
        return out

    def dark_bg(self, glow_rgb=(52, 6, 10), glow_at=(0.5, 0.42), glow_size=1.0, extra=0.0):
        L, T = self.L, self.T
        base = Image.new("RGB", (L.W, L.H), (8, 6, 7))
        gl = T.glow.resize((int(L.W * glow_size), int(L.W * glow_size)), Image.BILINEAR)
        tint = Image.new("RGB", gl.size, glow_rgb)
        col = Image.composite(tint, Image.new("RGB", gl.size, (0, 0, 0)), gl)
        x = int(L.W * glow_at[0] - gl.width / 2)
        y = int(L.H * glow_at[1] - gl.height / 2)
        add_add(base, col, (x, y), 1.0)
        return base

    def shake(self, base, t, amp=6.0, decay=0.0):
        if amp <= 0:
            return base
        dx = int(amp * math.sin(t * 57.0) * math.exp(-decay))
        dy = int(amp * 0.6 * math.cos(t * 71.0) * math.exp(-decay))
        return ImageChops.offset(base, dx, dy)

    def dust(self, ov, t, n=90, region=(0.0, 0.0, 1.0, 1.0), alpha=1.0, rise=90.0):
        L = self.L
        d = ImageDraw.Draw(ov)
        for i in range(min(n, len(self.T.dust))):
            px, py, r, sp, ph = self.T.dust[i]
            x = (px + 0.03 * math.sin(t * 0.5 + ph)) % 1.0
            y = (py - (t * sp * 0.02) - 0.0) % 1.0
            X = lerp(region[0], region[2], x) * L.W
            Y = lerp(region[1], region[3], y) * L.H
            tw = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 2.1 + ph * 3))
            a = int(190 * alpha * tw)
            rr = max(1.0, r * L.ts * 1.5)
            d.ellipse([X - rr, Y - rr, X + rr, Y + rr], fill=(255, 246, 226, a))

    def mark(self, ov, t, alpha=0.8, x=None, y=None):
        L = self.L
        x = L.W * 0.5 if x is None else x
        y = (L.H * L.mark_y) if y is None else y
        f = font("semi", L.ts * 21)
        txt = "SHARRI CENTER"
        tr = 5.2 * L.ts
        wsum = sum(f.getlength(c) for c in txt) + tr * (len(txt) - 1)
        d = ImageDraw.Draw(ov)
        a = int(255 * alpha)
        cx = x - wsum / 2
        for c in txt:
            d.text((cx, y), c, font=f, fill=(246, 240, 230, a))
            cx += f.getlength(c) + tr
        # red dot accent
        d.ellipse([x + wsum / 2 + 8 * L.ts, y + f.size * 0.42,
                   x + wsum / 2 + 14 * L.ts, y + f.size * 0.42 + 6 * L.ts],
                  fill=(RED[0], RED[1], RED[2], a))

    def card_scene(self, ov, name, t, p, spec, ry0, ry1, rx0, rx1, rz0, rz1,
                   sc0, sc1, cy_off=0.0, shadow=1.0, reflect=False):
        """3-D placed flyer card with soft grounded shadow."""
        L = self.L
        A = self.A
        src = A.card[name]
        aspect = src.size[0] / src.size[1]
        cx, cy, cw, ch = L.card_geom(spec, aspect)
        cy += cy_off * L.H
        e = ease_out(clamp01(p * 1.15))
        ry = lerp(ry0, ry1, e)
        rx = lerp(rx0, rx1, e)
        rz = lerp(rz0, rz1, e)
        sc = lerp(sc0, sc1, e)
        cw, ch = cw * sc, ch * sc

        quad = project(cw, ch, cx, cy, ry=ry, rx=rx, rz=rz)
        radius = 22 * L.ts * sc

        # shadow grounded under the card
        if shadow > 0:
            sw, sh = cw * 1.35, ch * 1.1
            img = self.T.shadow.resize((int(sw), int(sh)), Image.BILINEAR)
            dark = Image.new("RGB", img.size, (0, 0, 0))
            add_mask = Image.new("RGBA", img.size, (0, 0, 0, 0))
            add_mask.paste(dark, (0, 0), img.point(lambda v: int(v * 0.62 * shadow)))
            ov.alpha_composite(add_mask, (int(cx - sw / 2 + 10 * L.ts),
                                          int(cy - sh * 0.42 + 26 * L.ts)))

        warped, pos = warp(round_rgb(src, radius * src.size[0] / max(cw, 1)), quad)
        if warped is not None:
            ov.alpha_composite(warped, pos)
        if reflect and warped is not None:
            h = warped.height
            cut = max(8, int(h * 0.34))
            mir = warped.crop((0, 0, warped.width, cut)).transpose(Image.FLIP_TOP_BOTTOM)
            mir = mir.filter(ImageFilter.GaussianBlur(4.5))
            fade = Image.linear_gradient("L").resize(mir.size)
            m = ImageChops.multiply(mir.split()[3], fade.point(lambda v: int(v * 0.115)))
            mir.putalpha(m)
            ov.alpha_composite(mir, (pos[0], pos[1] + h - 6))
        return cx, cy, cw, ch

    # ---------------------------------------------------------- helpers
    def floor_glow(self, base, cx, cy, w, strength=0.55, tint=(120, 74, 40)):
        gl = self.T.glow.resize((int(w * 1.5), int(w * 0.55)), Image.BILINEAR)
        col = Image.composite(Image.new("RGB", gl.size, tint),
                              Image.new("RGB", gl.size, (0, 0, 0)), gl)
        return add_add(base, col, (int(cx - gl.width / 2), int(cy - gl.height / 2)), strength)

    def bokeh(self, base, t, strength=0.5):
        L, T = self.L, self.T
        for (bx, by, br, ph) in T.bokeh:
            X = (bx + 0.018 * math.sin(t * 0.35 + ph)) * L.W
            Y = (by + 0.012 * math.cos(t * 0.28 + ph)) * L.H
            r = br * L.W * 0.075
            gl = T.glow.resize((int(r * 2), int(r * 2)), Image.BILINEAR)
            col = Image.composite(Image.new("RGB", gl.size, (96, 66, 44)),
                                  Image.new("RGB", gl.size, (0, 0, 0)), gl)
            add_add(base, col, (int(X - gl.width / 2), int(Y - gl.height / 2)),
                    strength * (0.6 + 0.4 * (0.5 + 0.5 * math.sin(t * 0.9 + ph))))
        return base

    def specular(self, base, warped, pos, p, t0, t1, power=0.55):
        """Soft light pass travelling across a warped card (clipped to it)."""
        if not (t0 < p < t1) or warped is None:
            return base
        u = (p - t0) / (t1 - t0)
        lay = Image.new("RGB", warped.size, (0, 0, 0))
        sx = int(lerp(-self.T.streak.width * 0.6, warped.width * 1.2, u) - self.T.streak.width / 2)
        sy = int(-self.T.streak.height / 2 + warped.height / 2)
        add_screen(lay, self.T.streak, (sx, sy), power * math.sin(math.pi * u) ** 0.7)
        lay = Image.composite(lay, Image.new("RGB", lay.size, (0, 0, 0)), warped.split()[3])
        box = (pos[0], pos[1], pos[0] + warped.width, pos[1] + warped.height)
        base.paste(ImageChops.add(base.crop(box), lay), (pos[0], pos[1]))
        return base

    # ---------------------------------------------------------- SCENES
    def s_open(self, t, p):
        L, T = self.L, self.T
        a0 = self.scene_t0
        base = self.dark_bg((46, 8, 12), (0.5, 0.46), 0.9 + 0.25 * p)
        base = ImageEnhance.Brightness(base).enhance(0.55 + 0.45 * smoothstep(0.0, 0.9, p))
        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        self.dust(ov, t, n=110, alpha=0.85)

        # light streaks crossing
        if p > 0.28:
            a = smoothstep(0.28, 0.62, p)
            x = lerp(-L.W * 0.8, L.W * 1.1, smoothstep(0.15, 1.05, p))
            st = T.streak_gold
            add_screen(base, st, (x, -L.H * 0.25), 0.55 * a)

        # gold hairline opens from centre
        q = smoothstep(0.42, 0.95, p)
        if q > 0:
            ov2 = ImageDraw.Draw(ov)
            w = L.W * 0.62 * ease_out(q)
            y = L.H * 0.5
            a = int(190 * q)
            ov2.rectangle([L.W / 2 - w / 2, y, L.W / 2 + w / 2, y + 1.6 * L.ts],
                          fill=(GOLD[0], GOLD[1], GOLD[2], a))

        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        return base

    def s_brand_intro(self, t, p):
        L, T = self.L, self.T
        a0 = self.scene_t0
        base = self.dark_bg((70, 8, 14), (0.5, 0.44), 1.05 + 0.1 * p)
        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))

        src = self.A.card["logo"]
        # tile size
        tile = L.W * (0.60 if L.mode != "wide" else 0.30)
        cy = L.H * (0.465 if L.mode != "wide" else 0.46)
        cx = L.W * (0.5 if L.mode != "wide" else 0.5)

        ry = lerp(-72.0, 0.0, ease_out(p / 0.30))
        rz = lerp(-4.0, 0.0, ease_out(p / 0.34))
        rx = lerp(7.0, 0.0, ease_out(p / 0.34))
        sc = lerp(1.10, 1.0, ease_out(p / 0.32))

        # red bloom behind
        bloom = T.glow.resize((int(tile * 1.9), int(tile * 1.9)), Image.BILINEAR)
        tint = Image.new("RGB", bloom.size, (120, 10, 18))
        col = Image.composite(tint, Image.new("RGB", bloom.size, (0, 0, 0)), bloom)
        ba = smoothstep(0.0, 0.18, p) * (1.0 - 0.35 * smoothstep(0.6, 1.0, p))
        add_add(base, col, (int(cx - bloom.width / 2), int(cy - bloom.height / 2)), 0.85 * ba)

        quad = project(tile * sc, tile * sc, cx, cy, ry=ry, rx=rx, rz=rz)
        warped, pos = warp(round_rgb(src, 34 * L.ts * sc), quad)
        if warped is not None:
            ov.alpha_composite(warped, pos)

        # specular pass over the tile
        if 0.18 < p < 0.75:
            u = (p - 0.18) / 0.57
            x = lerp(cx - tile, cx + tile, u)
            st = T.streak
            aw = math.sin(math.pi * u) ** 0.8
            if warped is not None:
                # clip streak to tile area by drawing into a masked layer
                lay = Image.new("RGB", warped.size, (0, 0, 0))
                sx = int(x - pos[0] - st.width / 2)
                sy = int(cy - pos[1] - st.height / 2)
                add_screen(lay, st, (sx, sy), 0.85 * aw)
                lay = Image.composite(lay, Image.new("RGB", lay.size, (0, 0, 0)),
                                      warped.split()[3])
                ov_rgb = lay.convert("RGBA")
                base.paste(ImageChops.add(base.crop((pos[0], pos[1],
                                                     pos[0] + warped.width,
                                                     pos[1] + warped.height)),
                                          lay.convert("RGB")), (pos[0], pos[1]))

        # location line
        if p > 0.34:
            a = smoothstep(0.34, 0.62, p)
            y = cy + tile * 0.62 + (0.06 * L.H if L.mode != "wide" else 0.10 * L.H)
            f = font("med", L.ts * 27)
            txt = TL.PLACE
            tr = 8.5 * L.ts
            w = sum(f.getlength(c) for c in txt) + tr * (len(txt) - 1)
            d = ImageDraw.Draw(ov)
            cx0 = cx - w / 2
            for c in txt:
                al = int(255 * a)
                if c != " ":
                    d.text((cx0, y), c, font=f, fill=(232, 222, 208, al))
                cx0 += f.getlength(c) + tr
            hairline(ov, L, cx, y - 26 * L.ts, w * 0.9 * ease_out(a), a * 0.85)

        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        return base

    def s_food(self, t, p):
        """Hero panel: the flyer itself becomes the set, pushed in 3-D."""
        L, T = self.L, self.T
        a0 = self.scene_t0
        base = self.bg_img("flyer_food", zoom=1.05 + 0.06 * p, cx=0.5, cy=0.5, dark=0.55)
        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        self.card_scene(ov, "flyer_food", t, p,
                        L.card_spec("food"), ry0=-9.0, ry1=0.0, rx0=4.0, rx1=1.0,
                        rz0=-1.2, rz1=0.0, sc0=0.985, sc1=1.045, shadow=0.85)

        # text
        y = L.H * L.txt[1]
        x = L.W * L.txt[0]
        if L.mode == "wide":
            y = L.H * 0.40
        # dark scrim so the type always sits on a clean bed
        scrim = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        scrim.putalpha(T.scrim_bottom.point(lambda v: int(v * 0.80)))
        ov = Image.alpha_composite(scrim, ov)
        ov2 = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        cy_end = block(ov2, L, [("Gjith\u00e7ka q\u00eb ju nevojitet,", "light", 1.0, IVORY, 0.6),
                               ("n\u00eb nj\u00eb vend.", "bold", 1.12, (255, 255, 255), 0.4)],
                      x, y, t, a0 + 0.55, align="center",
                      max_w=L.W * (0.86 if L.mode == "tall" else (0.34 if L.mode == "square" else 0.42)),
                      line_stagger=0.15)
        ov = Image.alpha_composite(ov, ov2)
        # (type stands on its own here - no rule under the headline)
        self.mark(ov, t, alpha=0.85 * smoothstep(0.1, 0.4, p))

        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        # light pass
        if 0.30 < p < 0.80:
            u = (p - 0.30) / 0.50
            add_screen(base, T.streak, (lerp(-L.W * 0.7, L.W * 1.2, u), -L.H * 0.2),
                       0.30 * math.sin(math.pi * u))
        return base

    def s_drinks(self, t, p):
        """Floating card with a soft glass reflection over a lit bokeh set."""
        L, T = self.L, self.T
        a0 = self.scene_t0
        base = self.bg_img("flyer_drinks", zoom=1.14 + 0.05 * p,
                           cx=0.5 + 0.02 * math.sin(t * 0.5), cy=0.46, dark=0.46)
        base = self.bokeh(base, t, 0.55)

        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        spec = L.card_spec("drinks")
        cx, cy, cw, ch = self.card_scene(ov, "flyer_drinks", t, p, spec,
                                         ry0=14.0, ry1=-4.0, rx0=5.0, rx1=1.5,
                                         rz0=-2.4, rz1=-0.5, sc0=0.96, sc1=1.02,
                                         cy_off=-0.025, shadow=0.95, reflect=True)

        # type above the card
        if L.mode == "tall":
            x, y = L.W * 0.5, L.H * 0.118
        else:
            x, y = L.W * L.txt[0], L.H * 0.30
        ov2 = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        block(ov2, L, [("M\u00eb shum\u00eb zgjedhje.", "light", 0.95, IVORY, 1.2),
                       ("M\u00eb shum\u00eb vler\u00eb.", "extra", 1.15, (255, 255, 255), 0.5)],
              x, y, t, a0 + 0.45, line_stagger=0.16,
              max_w=L.W * (0.88 if L.mode != "wide" else 0.40))
        ov = Image.alpha_composite(ov, ov2)
        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        base = self.floor_glow(base, cx, cy + ch * 0.50, cw * 0.9, 0.35)
        if 0.25 < p < 0.85:
            u = (p - 0.25) / 0.60
            add_screen(base, T.streak_gold, (lerp(-L.W * 0.9, L.W * 1.3, u), -L.H * 0.15),
                       0.20 * math.sin(math.pi * u))
        return base
    def s_nuts(self, t, p):
        """Editorial spotlight: the flyer tilted in 3-D over a dark set."""
        L, T = self.L, self.T
        a0 = self.scene_t0
        base = self.dark_bg((54, 16, 8), (0.5, 0.40), 1.25)
        bed = self.bg_img("flyer_nuts", zoom=1.30, cx=0.5, cy=0.4, dark=0.32)
        base = Image.blend(base, bed, 0.45)
        base = self.bokeh(base, t, 0.35)

        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        spec = L.card_spec("nuts")
        cx, cy, cw, ch = self.card_scene(ov, "flyer_nuts", t, p, spec,
                                         ry0=-11.0, ry1=5.0, rx0=6.0, rx1=2.0,
                                         rz0=2.6, rz1=-1.0, sc0=0.97, sc1=1.015,
                                         shadow=1.0)
        x, y = L.W * L.txt[0], L.H * 0.792
        if L.mode != "tall":
            x, y = L.W * L.txt[0], L.H * 0.30
        scrim = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        scrim.putalpha(T.scrim_bottom.point(lambda v: int(v * 0.72)))
        ov = Image.alpha_composite(scrim, ov)
        ov2 = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        block(ov2, L, [("Cil\u00ebsi, zgjedhje dhe", "light", 0.86, IVORY, 1.0),
                       ("p\u00ebrkushtim ndaj klient\u00ebve tan\u00eb.", "bold", 0.96, (255, 255, 255), 0.2)],
              x, y, t, a0 + 0.6, line_stagger=0.16, gap=1.2,
              max_w=L.W * (0.84 if L.mode != "wide" else 0.42))
        ov = Image.alpha_composite(ov, ov2)
        self.mark(ov, t, alpha=0.65 * smoothstep(0.05, 0.3, p))
        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        if 0.3 < p < 0.9:
            u = (p - 0.3) / 0.6
            add_screen(base, T.streak_gold, (lerp(-L.W * 0.8, L.W * 1.25, u), -L.H * 0.1),
                       0.22 * math.sin(math.pi * u))
        return base
    def s_sweets(self, t, p):
        """Card sweeps in from the right and lands on a hard light."""
        L, T = self.L, self.T
        a0 = self.scene_t0
        base = self.dark_bg((70, 8, 14), (0.25, 0.48), 1.05)
        bgim = self.bg_img("flyer_sweets", zoom=1.32, cx=0.3, cy=0.5, dark=0.38)
        base = Image.blend(base, bgim, 0.50)
        base = self.bokeh(base, t, 0.30)

        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        spec = L.card_spec("sweets")
        slide = ease_out_back(p / 0.36, 1.0)
        cx, cy, cw, ch = self.card_scene(ov, "flyer_sweets", t, p, spec,
                                         ry0=24.0, ry1=-3.0, rx0=2.0, rx1=0.5,
                                         rz0=3.2, rz1=-0.7, sc0=0.97, sc1=1.01,
                                         shadow=0.95)
        if slide < 0.999:
            shift = int(L.W * 0.62 * (1.0 - slide))
            ov = ImageChops.offset(ov, shift, 0)

        x, y = L.W * L.txt[0], L.H * 0.792
        if L.mode != "tall":
            x, y = L.W * L.txt[0], L.H * 0.30
        ov2 = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        block(ov2, L, [("P\u00ebr \u00e7do dit\u00eb,", "light", 0.92, IVORY, 1.6),
                       ("p\u00ebr \u00e7do rast.", "semi", 1.02, (255, 255, 255), 1.0)],
              x, y, t, a0 + 0.85, line_stagger=0.14,
              max_w=L.W * (0.86 if L.mode != "wide" else 0.42))
        ov = Image.alpha_composite(ov, ov2)
        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        base = self.floor_glow(base, cx, cy + ch * 0.52, cw * 0.85, 0.30, (110, 40, 30))
        if 0.10 < p < 0.55:
            u = (p - 0.10) / 0.45
            add_screen(base, T.streak, (lerp(-L.W, L.W * 1.4, u), -L.H * 0.3),
                       0.34 * (1 - u) ** 1.5)
        return base
    def s_hygiene(self, t, p):
        """Card rises towards camera on a long dolly, gold rule under the line."""
        L, T = self.L, self.T
        a0 = self.scene_t0
        base = self.dark_bg((70, 12, 10), (0.5, 0.42), 1.10)
        bed = self.bg_img("flyer_hygiene", zoom=1.25, cx=0.5, cy=0.45, dark=0.34)
        base = Image.blend(base, bed, 0.42)
        base = self.bokeh(base, t, 0.25)

        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        spec = L.card_spec("hygiene")
        cx, cy, cw, ch = self.card_scene(ov, "flyer_hygiene", t, p, spec,
                                         ry0=6.0, ry1=-3.0, rx0=-8.0, rx1=2.0,
                                         rz0=-1.5, rz1=0.4, sc0=0.97, sc1=1.03,
                                         shadow=1.0)

        x, y = L.W * L.txt[0], L.H * 0.792
        if L.mode != "tall":
            x, y = L.W * L.txt[0], L.H * 0.29
        ov2 = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        cy_end = block(ov2, L, [("Sharri Center \u2014", "med", 0.80, GOLD_L, 3.4),
                               ("Zgjedhja e duhur p\u00ebr \u00e7do dit\u00eb.", "bold", 0.96, (255, 255, 255), 0.2)],
                      x, y, t, a0 + 0.5, line_stagger=0.20,
                      max_w=L.W * (0.86 if L.mode != "wide" else 0.42))
        ov = Image.alpha_composite(ov, ov2)
        hairline(ov, L, x, cy_end - L.H * 0.016, L.W * 0.34 * ease_out(smoothstep(0.2, 0.6, p)),
                 smoothstep(0.2, 0.6, p) * 0.9, GOLD, 2)
        self.mark(ov, t, alpha=0.65 * smoothstep(0.05, 0.3, p))
        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        base = self.floor_glow(base, cx, cy + ch * 0.50, cw * 0.9, 0.30, (100, 56, 30))
        if 0.2 < p < 0.75:
            u = (p - 0.2) / 0.55
            add_screen(base, T.streak_gold, (lerp(-L.W * 0.8, L.W * 1.3, u), -L.H * 0.2),
                       0.20 * math.sin(math.pi * u))
        return base
    def s_montage(self, t, p):
        """Five quick cuts, each with its own camera move."""
        L, T = self.L, self.T
        a0 = self.scene_t0
        order = ["flyer_food", "flyer_drinks", "flyer_nuts", "flyer_sweets", "flyer_hygiene"]
        n = len(order)
        idx = min(n - 1, int(p * n))
        q = p * n - idx
        name = order[idx]
        src = self.A.card[name]
        cam = [
            dict(z0=1.24, z1=1.30, cx0=0.36, cx1=0.62, cy=0.42),   # pan right
            dict(z0=1.10, z1=1.34, cx=0.5, cy0=0.40, cy1=0.52),     # push in
            dict(z0=1.30, z1=1.18, cx0=0.62, cx1=0.40, cy=0.44),    # pull back
            dict(z0=1.14, z1=1.26, cx=0.5, cy0=0.55, cy1=0.38),     # tilt up
            dict(z0=1.34, z1=1.15, cx=0.5, cy=0.5),                 # quick release
        ][idx]
        z = lerp(cam["z0"], cam["z1"], ease_out(q))
        cx = lerp(cam.get("cx0", cam.get("cx", 0.5)), cam.get("cx1", cam.get("cx", 0.5)), q)
        cy = lerp(cam.get("cy0", cam.get("cy", 0.5)), cam.get("cy1", cam.get("cy", 0.5)), q)
        base = cover(src, L.W, L.H, zoom=z, cx=cx, cy=cy)
        base = ImageEnhance.Brightness(base).enhance(0.94)
        # slight motion smear on the first frames of each cut
        m = clamp01(1 - q * 7.0)
        if m > 0.02:
            ghost = cover(src, L.W, L.H, zoom=z * 1.015, cx=cx - 0.03, cy=cy)
            base = Image.blend(base, ghost, 0.35 * m)
        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        edge = clamp01(1 - q * 10.0)
        if edge > 0:
            d = ImageDraw.Draw(ov)
            d.rectangle([0, 0, L.W, L.H], fill=(255, 255, 255, int(40 * edge)))
        # side + bottom scrims so the crop edges never read as mistakes
        side = L.W * 0.16
        for k in range(24):
            a = int(150 * (1 - k / 24.0) ** 2)
            d = ImageDraw.Draw(ov)
            d.rectangle([k * side / 24, 0, (k + 1) * side / 24, L.H], fill=(6, 4, 5, a))
            d.rectangle([L.W - (k + 1) * side / 24, 0, L.W - k * side / 24, L.H], fill=(6, 4, 5, a))
        sc = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        sc.putalpha(T.scrim_bottom.point(lambda v: int(v * 0.55)))
        ov = Image.alpha_composite(ov, sc)
        self.mark(ov, t, alpha=0.9)
        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        return base

    def s_statement(self, t, p):
        L, T = self.L, self.T
        a0 = self.scene_t0
        base = self.dark_bg((86, 8, 14), (0.5, 0.46), 1.15 + 0.15 * p)
        base = ImageEnhance.Brightness(base).enhance(0.8)
        base = ImageChops.offset(base, int(2 * math.sin(t * 1.3)), int(1.5 * math.cos(t * 1.1)))
        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        self.dust(ov, t, n=60, alpha=0.5)

        if L.mode == "tall":
            x, y = L.W * 0.5, L.H * 0.40
        elif L.mode == "wide":
            x, y = L.W * 0.5, L.H * 0.36
        else:
            x, y = L.W * 0.5, L.H * 0.38

        block(ov, L, [("M\u00eb shum\u00eb se", "light", 0.92, IVORY, 2.6)],
              x, y, t, a0 + 0.10, stagger=0.030, gap=1.0)
        block(ov, L, [("nj\u00eb zgjedhje.", "black", 1.25, (255, 255, 255), 0.2)],
              x, y + L.H * 0.055, t, a0 + 0.35, stagger=0.032, gap=1.0)

        q = smoothstep(0.18, 0.55, p)
        hairline(ov, L, x, y + L.H * 0.155, L.W * 0.34 * ease_out(q), q * 0.9, GOLD, 2)

        # brand signature arrives late
        a = smoothstep(0.52, 0.85, p)
        if a > 0:
            f = font("med", L.ts * 24)
            txt = "SHARRI CENTER"
            tr = 7.5 * L.ts
            w = sum(f.getlength(c) for c in txt) + tr * (len(txt) - 1)
            d = ImageDraw.Draw(ov)
            cx0 = x - w / 2
            for c in txt:
                if c != " ":
                    d.text((cx0, y + L.H * 0.195), c, font=f,
                           fill=(230, 214, 190, int(255 * a)))
                cx0 += f.getlength(c) + tr

        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        if 0.0 < p < 0.9:
            u = p / 0.9
            add_screen(base, T.streak_gold, (lerp(-L.W * 1.0, L.W * 1.3, u), -L.H * 0.3),
                       0.16 * math.sin(math.pi * u))
        return base

    def s_final(self, t, p):
        L, T = self.L, self.T
        a0 = self.scene_t0
        mode = L.mode
        base = self.dark_bg((86, 10, 15), (0.5, 0.34), 1.30)
        base = ImageEnhance.Brightness(base).enhance(0.92)
        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        self.dust(ov, t, n=80, alpha=0.40)

        if mode == "tall":
            lx, ly = L.W * 0.5, L.H * 0.255
            tile = L.W * 0.445
            cx = L.W * 0.5
            y_place = ly + tile * 0.615
            y_rule = y_place + L.H * 0.019
            y_phone = L.H * 0.472
            y_handle = L.H * 0.520
            y_q1 = L.H * 0.578
            y_q2 = L.H * 0.626
        elif mode == "square":
            lx, ly = L.W * 0.5, L.H * 0.235
            tile = L.W * 0.270
            cx = L.W * 0.5
            y_place = ly + tile * 0.615
            y_rule = y_place + L.H * 0.030
            y_phone = L.H * 0.540
            y_handle = L.H * 0.610
            y_q1 = L.H * 0.715
            y_q2 = L.H * 0.775
        else:
            lx, ly = L.W * 0.245, L.H * 0.44
            tile = L.H * 0.40
            cx = L.W * 0.650
            y_place = L.H * 0.335
            y_rule = L.H * 0.372
            y_phone = L.H * 0.470
            y_handle = L.H * 0.536
            y_q1 = L.H * 0.640
            y_q2 = L.H * 0.720

        # ---- logo
        ent = clamp01(p / 0.17)
        ry = lerp(-62.0, 0.0, ease_out(ent))
        sc = lerp(0.90, 1.0, ease_out(ent))
        src = self.A.card["logo"]
        quad = project(tile * sc, tile * sc, lx, ly, ry=ry, rz=lerp(-3.0, 0.0, ent))
        warped, pos = warp(round_rgb(src, 36 * L.ts * sc), quad)
        if warped is not None:
            ov.alpha_composite(warped, pos)

        bloom = T.glow.resize((int(tile * 2.1), int(tile * 2.1)), Image.BILINEAR)
        col = Image.composite(Image.new("RGB", bloom.size, (118, 12, 20)),
                              Image.new("RGB", bloom.size, (0, 0, 0)), bloom)
        ba = smoothstep(0.0, 0.11, p) * (0.80 - 0.28 * smoothstep(0.3, 0.7, p))
        add_add(base, col, (int(lx - bloom.width / 2), int(ly - bloom.height / 2)), ba)

        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        base = self.specular(base, warped, pos, p, 0.02, 0.42, 0.20)

        # ---- type stack (fresh overlay + fresh draw handle)
        ov = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a_place = smoothstep(0.10, 0.22, p)
        f = font("semi", L.ts * 22)
        txt = TL.PLACE
        tr = 7.0 * L.ts
        wsum = sum(f.getlength(c) for c in txt) + tr * (len(txt) - 1)
        xx = cx - wsum / 2
        for c in txt:
            if c != " " and a_place > 0:
                d.text((xx, y_place), c, font=f, fill=(214, 196, 174, int(255 * a_place)))
            xx += f.getlength(c) + tr
        q = smoothstep(0.10, 0.28, p)
        hairline(ov, L, cx, y_rule, L.W * (0.26 if mode != "wide" else 0.19) * ease_out(q),
                 q * 0.85, GOLD, 2)

        # ---- phone pill
        pa = smoothstep(0.19, 0.31, p)
        if pa > 0:
            pw = L.W * (0.66 if mode == "tall" else (0.60 if mode == "square" else 0.34))
            ph = L.ts * 104
            px0, py0 = cx - pw / 2, y_phone - ph / 2
            pil = Image.new("RGBA", (L.W, L.H), (0, 0, 0, 0))
            dp = ImageDraw.Draw(pil)
            dp.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=ph / 2,
                                 fill=(255, 255, 255, int(14 * pa)),
                                 outline=(214, 178, 116, int(140 * pa)), width=max(1, int(2 * L.ts)))
            ov = Image.alpha_composite(ov, pil)
            d = ImageDraw.Draw(ov)
            gi = int(ph * 0.40)
            gf = glyph_font(gi)
            d.text((px0 + pw * 0.075, y_phone - gi * 0.66), "\u2706", font=gf,
                   fill=(226, 198, 150, int(255 * pa)))
            nf = font("bold", L.ts * (44 if mode == "wide" else 46))
            num = TL.PHONE
            nx = px0 + pw * 0.165
            for i, c in enumerate(num):
                al = clamp01((p - 0.165 - i * 0.006) / 0.12)
                if al > 0:
                    d.text((nx, y_phone - nf.size * 0.60), c, font=nf,
                           fill=(255, 253, 250, int(255 * al * pa)))
                nx += nf.getlength(c) + 2.0 * L.ts

        ah = smoothstep(0.33, 0.43, p)
        if ah > 0:
            hf = font("med", L.ts * 23)
            txt = TL.HANDLE
            tr = 2.6 * L.ts
            wsum = sum(hf.getlength(c) for c in txt) + tr * (len(txt) - 1)
            xx = cx - wsum / 2
            for c in txt:
                d.text((xx, y_handle), c, font=hf, fill=(206, 190, 170, int(255 * ah)))
                xx += hf.getlength(c) + tr

        # ---- the exact final line
        block(ov, L, [(TL.FINAL_QUOTE_1, "semi", 0.60, (222, 206, 184), 4.0)],
              cx, y_q1, t, a0 + 2.10, stagger=0.018, gap=1.0)
        block(ov, L, [(TL.FINAL_QUOTE_2, "light", 0.80, (255, 255, 255), 0.2)],
              cx, y_q2, t, a0 + 2.40, stagger=0.013, gap=1.0,
              max_w=L.W * (0.90 if mode == "tall" else (0.92 if mode == "square" else 0.44)))

        # category line fills the lower band inside the safe area
        if mode == "tall":
            ac = smoothstep(0.55, 0.72, p)
            if ac > 0:
                cf = font("med", L.ts * 17)
                cats = "USHQIM \u00b7 PIJE \u00b7 \u00cbmbl\u00ebsira \u00b7 HIGJIEN\u00cb"
                tr = 6.0 * L.ts
                ws = sum(cf.getlength(c) for c in cats) + tr * (len(cats) - 1)
                xx = cx - ws / 2
                for c in cats:
                    if c != " ":
                        d.text((xx, L.H * 0.700), c, font=cf,
                               fill=(176, 156, 132, int(190 * ac)))
                    xx += cf.getlength(c) + tr
                hairline(ov, L, cx, L.H * 0.735, L.W * 0.11 * ease_out(ac), ac * 0.5, GOLD, 1)

        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
        if 0.02 < p < 0.5:
            u = (p - 0.02) / 0.48
            add_screen(base, T.streak_gold, (lerp(-L.W * 1.0, L.W * 1.2, u), -L.H * 0.25),
                       0.10 * math.sin(math.pi * u))
        return base
    def scene(self, key, t, p):
        return {
            "open": self.s_open,
            "brand_intro": self.s_brand_intro,
            "food": self.s_food,
            "drinks": self.s_drinks,
            "nuts": self.s_nuts,
            "sweets": self.s_sweets,
            "hygiene": self.s_hygiene,
            "montage": self.s_montage,
            "statement": self.s_statement,
            "final": self.s_final,
        }[key](t, p)

    # -------------------------------------------------- transitions
    def mask_for(self, kind, e):
        W, H, L = self.W, self.H, self.L
        if kind in ("lightwipe",):
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            g = (xx / W) * 0.75 + (yy / H) * 0.25
            m = np.clip((e * 1.7 - 0.35 - g) / 0.35, 0, 1)
            m = m * m * (3 - 2 * m)
        elif kind == "radial":
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            cx, cy = W * 0.5, H * 0.45
            r = np.sqrt(((xx - cx) / (W * 0.75)) ** 2 + ((yy - cy) / (H * 0.75)) ** 2)
            m = np.clip((e * 1.5 - r) / 0.22, 0, 1)
            m = m * m * (3 - 2 * m)
        elif kind == "slices":
            yy, _ = np.mgrid[0:H, 0:W].astype(np.float32)[:2]
            band = (yy / (H / 9.0)).astype(np.int32)
            off = (band % 2) * 0.28 + (band % 3) * 0.06
            m = np.clip((e * 1.8 - off - (1 - yy / H) * 0.25) / 0.30, 0, 1)
            m = m * m * (3 - 2 * m)
        elif kind == "roll":
            yy, _ = np.mgrid[0:H, 0:W].astype(np.float32)[:2]
            m = np.clip((e * 1.9 - (yy / H) * 0.9) / 0.25, 0, 1)
            m = m * m * (3 - 2 * m)
        else:
            m = np.full((H, W), e, dtype=np.float32)
        return m[:, :, None]

    def transition(self, a, b, kind, e, t):
        A = np.asarray(a, dtype=np.float32)
        B = np.asarray(b, dtype=np.float32)
        if kind == "flash":
            m = np.full((self.H, self.W, 1), smoothstep(0.2, 0.8, e), dtype=np.float32)
            out = A * (1 - m) + B * m
            flash = math.sin(math.pi * clamp01(e)) ** 1.4
            out = np.clip(out + 255 * 0.85 * flash, 0, 255)
            return Image.fromarray(out.astype(np.uint8))
        if kind == "cutflash":
            flash = math.sin(math.pi * clamp01(e * 1.4)) ** 2
            out = np.clip(B + 255 * 0.7 * flash, 0, 255)
            return Image.fromarray(out.astype(np.uint8))
        if kind == "bloom":
            m = self.mask_for("radial", clamp01((e - 0.22) / 0.78))
            out = A * (1 - m) + B * m
            glow = math.sin(math.pi * clamp01(e)) ** 1.2
            out = np.clip(out + 210 * 0.55 * glow, 0, 255)
            return Image.fromarray(out.astype(np.uint8))
        m = self.mask_for(kind, e)
        out = A * (1 - m) + B * m
        if kind in ("lightwipe", "slices", "roll", "radial"):
            seam = np.exp(-((m - 0.5) / 0.075) ** 2) * 150 * math.sin(math.pi * clamp01(e))
            out = out + seam
        if kind in ("whip", "zoomthrough"):
            flash = math.sin(math.pi * clamp01(e)) ** 2
            out = out + 255 * 0.32 * flash
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

    # ------------------------------------------------------ frame
    def frame(self, t, sub=1):
        idx, sc, nxt = TL.scene_at(t)
        key, start, end = sc[0], sc[1], sc[2]
        p = clamp01((t - start) / max(1e-6, end - start))

        self.scene_t0, self.scene_t1 = start, end
        img = self.scene(key, t, p)

        if nxt is not None:
            nk, nstart = nxt[0], nxt[1]
            tkind, tdur = nxt[3], nxt[4]
            if tdur > 0 and t >= nstart - tdur:
                e = clamp01((t - (nstart - tdur)) / tdur)
                self.scene_t0, self.scene_t1 = nstart, nxt[2]
                incoming = self.scene(nk, t, clamp01((t - nstart) / max(1e-6, nxt[2] - nstart)))
                if tkind == "zoomthrough":
                    # outgoing pushes through the lens, incoming settles
                    z = 1 + 0.10 * e
                    a = img.resize((int(self.W * z), int(self.H * z)), Image.BILINEAR)
                    a = a.crop(((a.width - self.W) // 2, (a.height - self.H) // 2,
                                (a.width - self.W) // 2 + self.W,
                                (a.height - self.H) // 2 + self.H))
                    a = a.filter(ImageFilter.GaussianBlur(3.5 * e))
                    b = incoming.resize((int(self.W * (1.06 - 0.06 * e)), int(self.H * (1.06 - 0.06 * e))), Image.BILINEAR)
                    b = b.crop(((b.width - self.W) // 2, (b.height - self.H) // 2,
                                (b.width - self.W) // 2 + self.W,
                                (b.height - self.H) // 2 + self.H))
                    img = self.transition(a, b, "lightwipe", e, t)
                elif tkind == "whip":
                    g = img.filter(ImageFilter.GaussianBlur(9 * math.sin(math.pi * e)))
                    img = self.transition(g, incoming, "slices", e, t)
                else:
                    img = self.transition(img, incoming, tkind, e, t)

        a = np.asarray(img, dtype=np.float32)
        a *= self.T.vig
        a += self.T.grain[int(t * TL.FPS) % len(self.T.grain)]
        # global fades
        fade = 1.0
        if t < 0.5:
            fade = smoothstep(0.0, 0.5, t)
        fo0, fo1 = TL.OUTRO_FADE
        if t > fo0:
            fade *= 1.0 - smoothstep(fo0, fo1, t)
        if fade < 1.0:
            a *= fade
        np.clip(a, 0, 255, out=a)
        return a.astype(np.uint8)


# ------------------------------------------------------------------ encode
def encode(mode, out_path, audio, frames_only=None, start=0.0, end=None):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    film = Film(mode)
    L = film.L
    end = TL.DUR if end is None else end
    frames = int(round((end - start) * TL.FPS))
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    if frames_only:
        for i, t in enumerate(frames_only):
            arr = film.frame(t)
            Image.fromarray(arr).save(os.path.join(out_path, f"f_{t:06.2f}.png"))
        return

    cmd = [ff, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L.W}x{L.H}",
           "-r", str(TL.FPS), "-i", "-",
           "-i", audio,
           "-c:v", "libx264", "-preset", "slow", "-crf", os.environ.get("SG_CRF", "19"),
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
           "-g", "30", "-keyint_min", "30", "-sc_threshold", "0",
           "-maxrate", os.environ.get("SG_MAXRATE", "10M"), "-bufsize", os.environ.get("SG_BUF", "20M"),
           "-x264-params", "keyint=30:min-keyint=30:scenecut=0",
           "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
           "-shortest", "-movflags", "+faststart", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(frames):
        t = start + i / TL.FPS
        arr = film.frame(t)
        proc.stdin.write(arr.tobytes())
        if i % 90 == 0:
            print(f"  {mode}: {i}/{frames} ({100*i/frames:.0f}%) t={t:5.2f}s", flush=True)
    proc.stdin.close()
    proc.wait()
    print(f"  done -> {out_path}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--aspect", default="tall", choices=["tall", "square", "wide"])
    ap.add_argument("--out", default=None)
    ap.add_argument("--audio", default=os.path.join(ROOT, "build", "score.wav"))
    ap.add_argument("--frames", default=None, help="comma separated timestamps to dump as PNG")
    ap.add_argument("--dumpdir", default=os.path.join(ROOT, "build", "frames"))
    ap.add_argument("--clip", default=None, help="start:end seconds, for encode tests")
    args = ap.parse_args()

    if args.frames:
        os.makedirs(args.dumpdir, exist_ok=True)
        ts = [float(x) for x in args.frames.split(",")]
        encode(args.aspect, args.dumpdir, args.audio, frames_only=ts)
        print("dumped", ts)
    else:
        out = args.out or os.path.join(ROOT, "build", f"sharri_{args.aspect}.mp4")
        if args.clip:
            a, b = [float(x) for x in args.clip.split(":")]
            encode(args.aspect, out, args.audio, start=a, end=b)
        else:
            encode(args.aspect, out, args.audio)
