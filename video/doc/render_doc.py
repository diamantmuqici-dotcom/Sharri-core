"""SHARRI CENTER -- a visual history. 1920x1080, no narration, quiet score.

Photo-exhibition pacing: mounted archive plates with slow camera moves,
typographic dossiers for the registration facts, animated chapter cards,
a locator card, a prize grid, and a closing quote.
"""
import argparse
import math
import os
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import doc_timeline as T

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
FONT_DIR = os.path.join(ROOT, "..", "fonts")

W, H = T.W, T.H
FPS = T.FPS

INK, INK2 = T.INK, T.INK2
PAPER, PAPER_DIM = T.PAPER, T.PAPER_DIM
GOLD, GOLD_L, RED, MUTED = T.GOLD, T.GOLD_L, T.RED, T.MUTED

FF = {
    "serif": "Playfair-400.ttf",
    "serif_b": "Playfair-700.ttf",
    "serif_k": "Playfair-900.ttf",
    "serif_i": "Playfair-400i.ttf",
    "light": "Montserrat-Light.ttf",
    "reg": "Montserrat-Regular.ttf",
    "med": "Montserrat-Medium.ttf",
    "semi": "Montserrat-SemiBold.ttf",
}


def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def smoothstep(a, b, x):
    if b <= a:
        return 1.0 if x >= b else 0.0
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def lerp(a, b, t):
    return a + (b - a) * t


@lru_cache(maxsize=128)
def font(kind, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, FF[kind]), int(max(8, size)))


def tracked_width(f, text, tr):
    return sum(f.getlength(c) for c in text) + tr * max(0, len(text) - 1)


def draw_tracked(d, text, f, x, y, color, tr, alpha=255):
    cx = x
    for c in text:
        if c != " ":
            d.text((cx, y), c, font=f, fill=(color[0], color[1], color[2], int(alpha)))
        cx += f.getlength(c) + tr
    return cx - tr if text else x


@lru_cache(maxsize=512)
def text_layer(text, kind, size, color, tr=0.0, alpha=255, glow=False):
    """tight RGBA crop of one line, letter-spaced"""
    f = font(kind, size)
    asc, desc = f.getmetrics()
    w = int(tracked_width(f, text, tr)) + 4
    h = asc + desc + 4
    im = Image.new("RGBA", (max(2, w), max(2, h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    draw_tracked(d, text, f, 2, 2, color, tr, alpha)
    if glow:
        g = im.filter(ImageFilter.GaussianBlur(12))
        base = Image.new("RGBA", im.size, (0, 0, 0, 0))
        base = Image.alpha_composite(base, g)
        base = Image.alpha_composite(base, im)
        return base
    return im


@lru_cache(maxsize=256)
def wrap(text, kind, size, max_w, tr=0.0):
    f = font(kind, size)
    words, lines, cur = text.split(), [], ""
    for wd in words:
        test = (cur + " " + wd).strip()
        if tracked_width(f, test, tr) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def asset(name):
    p = os.path.join(ASSETS, name)
    if os.path.exists(p):
        return p
    for ext in (".png", ".jpg", ".webp"):
        if os.path.exists(p + ext):
            return p + ext
    raise FileNotFoundError(p)


@lru_cache(maxsize=32)
def asset_ar(name):
    w, h = Image.open(asset(name)).size
    return w / h


def fit_box(name, max_w, max_h):
    """the plate window takes the print's own proportions"""
    ar = asset_ar(name)
    bw, bh = max_w, max_w / ar
    if bh > max_h:
        bh, bw = max_h, max_h * ar
    return int(bw), int(bh)


class Photo:
    """a mounted print; the photograph breathes inside a fixed mount"""

    def __init__(self, path, bw, bh, border=16, zoom=1.16, shadow=34):
        im = Image.open(path).convert("RGB")
        sw, sh = bw * zoom, bh * zoom
        k = max(sw / im.width, sh / im.height)
        im = im.resize((max(bw, int(im.width * k + 0.5)), max(bh, int(im.height * k + 0.5))),
                       Image.LANCZOS)
        self.im = im
        self.bw, self.bh = int(bw), int(bh)
        self.border = border
        self.shadow = shadow

    def photo_at(self, u, v):
        """crop the visible window; u,v 0..1 pan"""
        sw, sh = self.im.size
        x = int(clamp01(u) * (sw - self.bw))
        y = int(clamp01(v) * (sh - self.bh))
        return self.im.crop((x, y, x + self.bw, y + self.bh))

    def mount(self):
        """paper frame + soft shadow, drawn once"""
        b, s = self.border, self.shadow
        w, h = self.bw + 2 * b, self.bh + 2 * b
        pad = s * 2
        img = Image.new("RGBA", (w + pad, h + pad), (0, 0, 0, 0))
        # shadow
        sh = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sh).rectangle([0, 0, w - 1, h - 1], fill=150)
        sh = sh.filter(ImageFilter.GaussianBlur(s))
        shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        shadow.paste(Image.new("RGBA", (w, h), (0, 0, 0, 255)), (pad, pad + s // 2), sh)
        img = Image.alpha_composite(img, shadow)
        # paper frame with the photo window cut out
        paper = Image.new("RGBA", (w, h), (232, 224, 210, 255))
        hole = Image.new("L", (w, h), 255)
        ImageDraw.Draw(hole).rectangle([b, b, w - b - 1, h - b - 1], fill=0)
        paper.putalpha(hole)
        img = Image.alpha_composite(img, Image.new("RGBA", img.size, (0, 0, 0, 0)))
        img.paste(paper, (pad, pad), paper)
        # inner hairline
        d = ImageDraw.Draw(img)
        d.rectangle([pad + b - 1, pad + b - 1, pad + w - b, pad + h - b],
                    outline=(120, 110, 96, 140), width=1)
        self.mount_img = img
        self.mount_pos = (pad, pad)
        return img


class Doc:
    def __init__(self):
        self.bg = self._bg()
        self.vig = self._vig()
        rs = np.random.default_rng(7)
        self.grain = [rs.normal(0, 1.15, (H, W, 1)).astype(np.float32) for _ in range(4)]
        self.cache = {}

    # ---------------------------------------------------------- backplate
    def _bg(self):
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        top = np.array([19, 17, 15], dtype=np.float32)
        bot = np.array([7, 6, 6], dtype=np.float32)
        col = top[None, None, :] * (1 - yy[:, :, None]) + bot[None, None, :] * yy[:, :, None]
        arr = np.repeat(col, W, axis=1)
        # warm pool of light, upper left
        xs = np.linspace(0, 1, W, dtype=np.float32)[None, :]
        ys = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        pool = np.exp(-(((xs - 0.30) ** 2) / 0.10 + ((ys - 0.22) ** 2) / 0.13))
        arr += pool[:, :, None] * np.array([26, 20, 13], dtype=np.float32)
        rs = np.random.default_rng(3)
        arr += rs.normal(0, 2.2, (H, W, 1)).astype(np.float32)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    def _vig(self):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        nx = (xx - W / 2) / (W / 2)
        ny = (yy - H / 2) / (H / 2)
        r = np.sqrt(nx ** 2 * 0.9 + ny ** 2)
        v = 1.0 - 0.42 * np.clip((r - 0.35) / 1.0, 0, 1) ** 1.4
        return np.repeat(v[:, :, None], 3, axis=2).astype(np.float32)

    # ------------------------------------------------------------ assets
    def photo(self, name, bw, bh, **kw):
        key = ("photo", name, bw, bh, tuple(sorted(kw.items())))
        if key not in self.cache:
            self.cache[key] = Photo(asset(name), bw, bh, **kw)
        return self.cache[key]

    def plate_base(self, name, bw, bh, **kw):
        key = ("plate", name, bw, bh)
        if key not in self.cache:
            p = self.photo(name, bw, bh, **kw)
            p.mount()
            self.cache[key] = p
        return self.cache[key]

    # ------------------------------------------------------------- draw
    def paste(self, canvas, layer, pos, alpha=1.0, dy=0):
        if alpha <= 0.004:
            return
        if alpha < 0.999:
            a = layer.split()[3].point(lambda v: int(v * alpha))
            layer = layer.copy()
            layer.putalpha(a)
        canvas.paste(layer, (int(pos[0]), int(pos[1] + dy)), layer)

    def show_plate(self, canvas, name, box, cx, cy, u, v, alpha=1.0, **kw):
        """photo inside its mount, centred at cx, cy"""
        p = self.plate_base(name, box[0], box[1], **kw)
        b = p.border
        mp = p.mount_pos
        img = p.photo_at(u, v)
        x0 = int(cx - p.bw / 2)
        y0 = int(cy - p.bh / 2)
        canvas.paste(img, (x0, y0))
        self.paste(canvas, p.mount_img, (x0 - b - mp[0], y0 - b - mp[1]), alpha)
        return x0, y0, p.bw, p.bh

    def rule(self, canvas, x0, x1, y, alpha=1.0, color=GOLD, thick=2):
        if alpha <= 0.01:
            return
        lay = Image.new("RGBA", (int(abs(x1 - x0)) + 2, thick + 2), (0, 0, 0, 0))
        ImageDraw.Draw(lay).rectangle([0, 0, lay.width, thick],
                                      fill=(color[0], color[1], color[2], int(255 * alpha)))
        canvas.paste(lay, (int(min(x0, x1)), int(y)), lay)

    def chip(self, canvas, text, x, y, alpha=1.0, size=22):
        im = text_layer(text, "med", size, PAPER, tr=0.6)
        padx, pady = 18, 11
        w, h = im.width + 2 * padx, im.height + 2 * pady
        box = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(box)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2,
                            fill=(255, 255, 255, 12), outline=(GOLD[0], GOLD[1], GOLD[2], 110), width=1)
        box.paste(im, (padx, pady), im)
        self.paste(canvas, box, (x, y), alpha)
        return w

    # ------------------------------------------------------- scene kinds
    def s_cold(self, sc, t, p):
        c = self.bg.copy()
        a1 = smoothstep(0.4, 1.6, t)
        a2 = smoothstep(3.2, 4.6, t - sc["start"]) if t > sc["start"] + 1 else 0
        # hairline grows
        g = smoothstep(0.8, 2.6, t)
        self.rule(c, W / 2 - 210 * ease_out(g), W / 2 + 210 * ease_out(g), H * 0.335, 0.9 * g)
        # eyebrow
        eb = text_layer(sc["eyebrow"], "semi", 22, GOLD_L, tr=9.0)
        self.paste(c, eb, (W / 2 - eb.width / 2, H * 0.255), smoothstep(0.6, 1.8, t))
        # title
        tt = text_layer(sc["title"], "serif_k", 132, PAPER, tr=16.0)
        self.paste(c, tt, (W / 2 - tt.width / 2, H * 0.365 + (1 - ease_out(smoothstep(1.0, 2.8, t))) * 16),
                   smoothstep(1.0, 2.8, t))
        pl = text_layer(sc["place"], "light", 32, PAPER_DIM, tr=6.0)
        self.paste(c, pl, (W / 2 - pl.width / 2, H * 0.545), smoothstep(2.6, 3.8, t))
        pd = text_layer(sc["period"], "serif", 40, GOLD, tr=5.0)
        self.paste(c, pd, (W / 2 - pd.width / 2, H * 0.625), smoothstep(3.4, 4.8, t))
        nt = text_layer(sc["note"], "light", 24, MUTED, tr=1.2)
        self.paste(c, nt, (W / 2 - nt.width / 2, H * 0.715), smoothstep(4.6, 6.0, t))
        return c

    def s_chapter(self, sc, t, p):
        c = self.bg.copy()
        n = T.ROMAN[sc["num"]]
        lt = t - sc["start"]
        a = smoothstep(0.2, 1.5, lt)
        num = text_layer(n, "serif_k", 220, GOLD, tr=2.0, alpha=255)
        num = num.copy()
        num.putalpha(num.split()[3].point(lambda v: int(v * 0.30)))
        c.paste(num, (int(W / 2 - num.width / 2), int(H * 0.235)), num)
        ti = text_layer(sc["title"], "serif_b", 74, PAPER, tr=7.0)
        self.paste(c, ti, (W / 2 - ti.width / 2, H * 0.505 + (1 - ease_out(a)) * 14), a)
        self.rule(c, W / 2 - 90 * ease_out(smoothstep(0.6, 1.8, lt)),
                  W / 2 + 90 * ease_out(smoothstep(0.6, 1.8, lt)), H * 0.652, 0.75 * smoothstep(0.6, 1.8, lt))
        pe = text_layer(sc["period"], "light", 30, GOLD_L, tr=5.0)
        self.paste(c, pe, (W / 2 - pe.width / 2, H * 0.695), smoothstep(1.0, 2.2, lt))
        return c

    def s_dossier(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        # left column
        x = W * 0.085
        kb = text_layer(sc["kicker"], "semi", 20, GOLD, tr=6.0)
        self.paste(c, kb, (x, H * 0.205), smoothstep(0.3, 1.2, lt))
        dt = text_layer(sc["date"], "serif_k", 68, PAPER, tr=1.5)
        self.paste(c, dt, (x, H * 0.265), smoothstep(0.5, 1.6, lt))
        hl = text_layer(sc["headline"], "serif_i", 42, GOLD_L, tr=0.5)
        self.paste(c, hl, (x, H * 0.400), smoothstep(1.0, 2.0, lt))
        self.rule(c, x, x + 330 * ease_out(smoothstep(1.0, 2.4, lt)), H * 0.487, 0.7)
        if sc.get("aside"):
            y0 = H * 0.535
            for i, line in enumerate(wrap(sc["aside"], "light", 26, W * 0.36, 0.3)):
                ln = text_layer(line, "light", 26, PAPER_DIM, tr=0.3)
                self.paste(c, ln, (x, y0 + i * 38), smoothstep(1.6 + i * 0.14, 2.6 + i * 0.14, lt))

        # right column facts
        fx = W * 0.545
        self.rule(c, fx, fx + 2, H * 0.225, 0.35, thick=int(H * 0.42))
        y = H * 0.245
        for i, (lab, val) in enumerate(sc["facts"]):
            a = smoothstep(1.1 + i * 0.42, 2.0 + i * 0.42, lt)
            lb = text_layer(lab.upper(), "med", 19, GOLD, tr=3.4)
            self.paste(c, lb, (fx, y), a)
            vl = text_layer(val, "light", 33, PAPER, tr=0.4)
            self.paste(c, vl, (fx, y + 30), a, dy=(1 - ease_out(a)) * 8)
            y += 96
            self.rule(c, fx, fx + 560, y - 16, 0.16 * a, thick=1)
        src = text_layer(sc["source"], "light", 20, MUTED, tr=0.6)
        self.paste(c, src, (x, H * 0.845), smoothstep(2.2, 3.2, lt))
        return c

    def s_textcard(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        dt = text_layer(sc["date"], "serif_k", 150, GOLD, tr=4.0)
        dt = dt.copy()
        dt.putalpha(dt.split()[3].point(lambda v: int(v * 0.22)))
        c.paste(dt, (int(W / 2 - dt.width / 2), int(H * 0.175)), dt)
        ti = text_layer(sc["title"], "serif_b", 58, PAPER, tr=1.2)
        self.paste(c, ti, (W / 2 - ti.width / 2, H * 0.415), smoothstep(0.4, 1.5, lt))
        for i, line in enumerate(wrap(sc["body"], "light", 31, 1180, 0.5)):
            ln = text_layer(line, "light", 31, PAPER_DIM, tr=0.5)
            self.paste(c, ln, (W / 2 - ln.width / 2, H * 0.515 + i * 46),
                       smoothstep(1.0 + i * 0.18, 2.0 + i * 0.18, lt))
        self.rule(c, W / 2 - 70, W / 2 + 70, H * 0.675, 0.5 * smoothstep(1.2, 2.2, lt))
        src = text_layer(sc["source"], "light", 20, MUTED, tr=0.6)
        self.paste(c, src, (W / 2 - src.width / 2, H * 0.725), smoothstep(1.6, 2.6, lt))
        return c

    def map_panel(self, sc):
        """schematic locator card: decorative contours, a route, two addresses"""
        key = ("map", id(sc))
        if key in self.cache:
            return self.cache[key]
        px, py = W * 0.445, H * 0.135
        pw, ph = W * 0.478, H * 0.705
        pw, ph = int(pw), int(ph)
        panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(panel)
        base = Image.new("RGBA", (pw, ph), (255, 252, 245, 10))
        bd = ImageDraw.Draw(base)
        for i in range(1, 12):                     # fine grid
            bd.line([0, ph * i / 12, pw, ph * i / 12], fill=(255, 255, 255, 8), width=1)
            bd.line([pw * i / 12, 0, pw * i / 12, ph], fill=(255, 255, 255, 8), width=1)
        # decorative contour lines (not real geography)
        rng = np.random.default_rng(11)
        for i in range(7):
            ph0 = rng.uniform(0, 6.28)
            amp = rng.uniform(14, 34)
            y0 = ph * (0.06 + 0.145 * i)
            pts = []
            for x in range(0, pw + 8, 8):
                y = (y0 + amp * math.sin(x / pw * 3.1 + ph0)
                     + amp * 0.45 * math.sin(x / pw * 7.3 + ph0 * 1.9))
                pts.append((x, y))
            bd.line(pts, fill=(198, 162, 100, 17), width=1)
        panel.paste(base, (int(px), int(py)))
        d.rectangle([px, py, px + pw, py + ph], outline=(GOLD[0], GOLD[1], GOLD[2], 70), width=1)
        # compass
        cx, cy = px + pw - 52, py + 52
        d.line([cx, cy + 16, cx, cy - 16], fill=(231, 205, 158, 150), width=1)
        d.polygon([(cx, cy - 24), (cx - 5, cy - 12), (cx + 5, cy - 12)], fill=(231, 205, 158, 170))
        nt = text_layer("N", "med", 18, GOLD_L, tr=1.0)
        panel.paste(nt, (int(cx - nt.width / 2), int(cy + 24)), nt)
        for j, (nm, sub) in enumerate((("Komoran", "adresa e par\u00eb"), ("Llapushnik", "dega e dyt\u00eb"))):
            ly = py + ph * 0.795 + j * 44
            d.ellipse([px + 32, ly + 8, px + 32 + 9, ly + 17], fill=(237, 70, 60, 235))
            t1 = text_layer(nm, "med", 20, PAPER, tr=1.0)
            panel.paste(t1, (int(px + 54), int(ly)), t1)
            t2 = text_layer("\u2014 " + sub, "light", 19, PAPER_DIM, tr=0.6)
            panel.paste(t2, (int(px + 54 + t1.width + 6), int(ly + 1)), t2)
        ft = text_layer("Skic\u00eb orientuese \u2014 jo n\u00eb shkall\u00eb", "light", 17, MUTED, tr=0.4)
        panel.paste(ft, (int(px + 26), int(py + ph - 38)), ft)
        k1 = (px + pw * 0.30, py + ph * 0.63)
        k2 = (px + pw * 0.71, py + ph * 0.32)
        self.cache[key] = (panel, (px, py, pw, ph), k1, k2)
        return self.cache[key]

    def s_map(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        panel, (px, py, pw, ph), k1, k2 = self.map_panel(sc)
        a = smoothstep(0.3, 1.4, lt)
        self.paste(c, panel, (0, 0), a)

        # the road between the two addresses, drawn outward
        over = Image.new("RGBA", (int(pw) + 4, int(ph) + 4), (0, 0, 0, 0))
        dd = ImageDraw.Draw(over)
        o = (px - 2, py - 2)
        p1 = (k1[0] - o[0], k1[1] - o[1])
        p2 = (k2[0] - o[0], k2[1] - o[1])
        seg = ease_out(smoothstep(1.0, 3.0, lt))
        L = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        n = int(L / 9)
        for i in range(n):
            if i / max(1, n - 1) > seg:
                break
            u0, u1 = i / n, min((i + 0.55) / n, seg)
            dd.line([(p1[0] + (p2[0] - p1[0]) * u0, p1[1] + (p2[1] - p1[1]) * u0),
                     (p1[0] + (p2[0] - p1[0]) * u1, p1[1] + (p2[1] - p1[1]) * u1)],
                    fill=(198, 162, 100, 190 if i / n < seg else 60), width=2)
        self.paste(c, over, o, 1.0)

        for (nm, pt, r, dly, dxn, dyn) in (("Komoran", k1, 8, 0.9, 20, -14),
                                           ("Llapushnik", k2, 6, 2.1, None, -48)):
            aa = smoothstep(dly, dly + 0.9, lt)
            ring = clamp01((lt - dly) / 2.2)
            lay = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
            gl = ImageDraw.Draw(lay)
            for k in range(3):
                rr = r + (k + 1) * 6 + ring * (18 + k * 10)
                al = int(max(0, 70 - ring * 70) / (k + 1))
                if al > 4:
                    gl.ellipse([80 - rr, 80 - rr, 80 + rr, 80 + rr],
                               outline=(237, 70, 60, al), width=1)
            gl.ellipse([80 - r, 80 - r, 80 + r, 80 + r], fill=(237, 70, 60, 255))
            gl.ellipse([80 - r + 3, 80 - r + 3, 80 + r - 3, 80 + r - 3], fill=(255, 120, 108, 255))
            self.paste(c, lay, (pt[0] - 80, pt[1] - 80), aa)
            lb = text_layer(nm, "med", 22, PAPER, tr=1.6)
            lx = (pt[0] + dxn) if dxn is not None else (pt[0] - lb.width / 2)
            self.paste(c, lb, (lx, pt[1] + dyn), aa)
        # left text
        x = W * 0.085
        ti = text_layer(sc["title"], "serif_k", 82, PAPER, tr=3.0)
        self.paste(c, ti, (x, H * 0.34), smoothstep(0.2, 1.4, lt))
        sb = text_layer(sc["sub"], "light", 27, PAPER_DIM, tr=1.4)
        self.paste(c, sb, (x, H * 0.475), smoothstep(0.8, 1.9, lt))
        self.rule(c, x, x + 210 * ease_out(smoothstep(1.0, 2.2, lt)), H * 0.55, 0.6)
        nt = text_layer(sc["note"], "serif_i", 30, GOLD_L, tr=0.4)
        self.paste(c, nt, (x, H * 0.60), smoothstep(1.6, 2.8, lt))
        return c

    def s_photo(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        dur = sc["dur"]
        u = 0.5 + 0.30 * (p - 0.5)
        v = 0.5 + 0.18 * (p - 0.5)
        cx = W * 0.40
        cy = H * 0.50
        bw, bh = (int(W * 0.60), int(H * 0.72))
        self.show_plate(c, sc["img"], (bw, bh), cx, cy, u, v,
                        smoothstep(0.0, 1.2, lt))
        x = W * 0.735
        ti = text_layer(sc["title"], "serif_b", 52, PAPER, tr=1.0)
        self.paste(c, ti, (x, H * 0.335), smoothstep(0.8, 1.8, lt))
        for i, line in enumerate(wrap(sc["body"], "light", 27, W * 0.235, 0.4)):
            ln = text_layer(line, "light", 27, PAPER_DIM, tr=0.4)
            self.paste(c, ln, (x, H * 0.425 + i * 40), smoothstep(1.2 + i * 0.15, 2.1 + i * 0.15, lt))
        self.rule(c, x, x + 120 * ease_out(smoothstep(1.4, 2.4, lt)), H * 0.585, 0.55)
        src = text_layer(sc["source"], "light", 18, MUTED, tr=0.5)
        self.paste(c, src, (x, H * 0.625), smoothstep(1.8, 2.8, lt))
        return c

    def s_poster(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        bw, bh = fit_box(sc["img"], W * 0.335, H * 0.815)
        self.show_plate(c, sc["img"], (bw, bh), W * 0.715, H * 0.50, 0.5, 0.5,
                        smoothstep(0.0, 1.2, lt), zoom=1.0)
        x = W * 0.065
        dt = text_layer(sc["date"], "semi", 21, GOLD, tr=6.0)
        self.paste(c, dt, (x, H * 0.20), smoothstep(0.3, 1.2, lt))
        ti = text_layer(sc["title"], "serif_b", 56, PAPER, tr=0.8)
        self.paste(c, ti, (x, H * 0.255), smoothstep(0.6, 1.7, lt))
        y = H * 0.365
        for i, line in enumerate(wrap(sc["body"], "light", 27, W * 0.33, 0.3)):
            ln = text_layer(line, "light", 27, PAPER_DIM, tr=0.3)
            self.paste(c, ln, (x, y + i * 41), smoothstep(1.0 + i * 0.14, 2.0 + i * 0.14, lt))
            y_last = y + i * 41
        y = H * 0.365 + len(wrap(sc["body"], "light", 27, W * 0.33, 0.3)) * 41 + 34
        for i, ch in enumerate(sc.get("chips", [])):
            self.chip(c, ch, x, y + i * 52, smoothstep(1.6 + i * 0.12, 2.5 + i * 0.12, lt), size=21)
        src = text_layer(sc["source"], "light", 18, MUTED, tr=0.5)
        self.paste(c, src, (x, H * 0.845), smoothstep(2.0, 3.0, lt))
        return c

    def s_identity(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        bw, bh = fit_box(sc["img"], W * 0.74, H * 0.32)
        self.show_plate(c, sc["img"], (bw, bh), W * 0.50, H * 0.375, 0.5, 0.5,
                        smoothstep(0.0, 1.2, lt), zoom=1.0)
        ti = text_layer(sc["title"], "serif_b", 52, PAPER, tr=1.2)
        self.paste(c, ti, (W / 2 - ti.width / 2, H * 0.560), smoothstep(0.6, 1.7, lt))
        y = H * 0.640
        for i, line in enumerate(wrap(sc["body"], "light", 28, W * 0.60, 0.3)):
            ln = text_layer(line, "light", 28, PAPER_DIM, tr=0.3)
            self.paste(c, ln, (W / 2 - ln.width / 2, y + i * 40), smoothstep(1.0 + i * 0.15, 2.0 + i * 0.15, lt))
        src = text_layer(sc["source"], "light", 18, MUTED, tr=0.5)
        self.paste(c, src, (W / 2 - src.width / 2, H * 0.745), smoothstep(1.8, 2.8, lt))
        return c

    def s_branches(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        ti = text_layer(sc["title"], "serif_b", 58, PAPER, tr=2.0)
        self.paste(c, ti, (W / 2 - ti.width / 2, H * 0.26), smoothstep(0.3, 1.4, lt))
        self.rule(c, W / 2 - 120 * ease_out(smoothstep(0.6, 1.8, lt)),
                  W / 2 + 120 * ease_out(smoothstep(0.6, 1.8, lt)), H * 0.355, 0.7)
        y = H * 0.44
        for i, it in enumerate(sc["items"]):
            a = smoothstep(0.9 + i * 0.45, 1.9 + i * 0.45, lt)
            num = text_layer(str(i + 1).zfill(2), "serif", 34, GOLD, tr=1.0)
            self.paste(c, num, (W * 0.20, y - 6), a)
            ln = text_layer(it, "light", 32, PAPER, tr=0.4)
            self.paste(c, ln, (W * 0.275, y - 10), a, dy=(1 - ease_out(a)) * 8)
            self.rule(c, W * 0.20, W * 0.80, y + 56, 0.14 * a, thick=1)
            y += 104
        src = text_layer(sc["source"], "light", 19, MUTED, tr=0.5)
        self.paste(c, src, (W * 0.20, H * 0.83), smoothstep(2.2, 3.2, lt))
        return c

    def s_prizes(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        ti = text_layer(sc["title"], "serif_b", 54, PAPER, tr=2.0)
        self.paste(c, ti, (W * 0.12, H * 0.18), smoothstep(0.3, 1.3, lt))
        self.rule(c, W * 0.12, W * 0.12 + 150 * ease_out(smoothstep(0.6, 1.7, lt)), H * 0.275, 0.65)
        cols, rows = 2, 4
        x0, y0 = W * 0.12, H * 0.37
        dx, dy = W * 0.40, H * 0.132
        for i, it in enumerate(sc["items"]):
            col, row = i % cols, i // cols
            a = smoothstep(0.8 + (row * cols + col) * 0.22, 1.7 + (row * cols + col) * 0.22, lt)
            x, y = x0 + col * dx, y0 + row * dy
            dot = Image.new("RGBA", (14, 14), (0, 0, 0, 0))
            ImageDraw.Draw(dot).ellipse([0, 0, 13, 13], fill=(GOLD[0], GOLD[1], GOLD[2], 255))
            self.paste(c, dot, (x, y + 14), a)
            ln = text_layer(it, "light", 33, PAPER, tr=0.4)
            self.paste(c, ln, (x + 30, y), a, dy=(1 - ease_out(a)) * 6)
        src = text_layer(sc["source"], "light", 19, MUTED, tr=0.5)
        self.paste(c, src, (W * 0.12, H * 0.90), smoothstep(2.2, 3.2, lt))
        return c

    def s_gallery(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        u = 0.5 + 0.14 * (p - 0.5)
        bw, bh = fit_box(sc["img"], W * 0.395, H * 0.775)
        self.show_plate(c, sc["img"], (bw, bh), W * 0.66, H * 0.50, u, 0.5,
                        smoothstep(0.0, 1.0, lt), zoom=1.07)
        x = W * 0.085
        idx = [s for s in T.S if s["kind"] == "gallery"].index(sc)
        total = sum(1 for s in T.S if s["kind"] == "gallery")
        il = text_layer(f"OFERTA {idx + 1:02d} / {total:02d}", "semi", 19, GOLD, tr=4.0)
        self.paste(c, il, (x, H * 0.335), smoothstep(0.2, 1.0, lt))
        ti = text_layer(sc["title"], "serif_b", 66, PAPER, tr=1.0)
        self.paste(c, ti, (x, H * 0.385), smoothstep(0.3, 1.3, lt))
        for i, line in enumerate(wrap(sc["body"], "light", 26, W * 0.25, 0.3)):
            ln = text_layer(line, "light", 26, PAPER_DIM, tr=0.3)
            self.paste(c, ln, (x, H * 0.49 + i * 38), smoothstep(0.8, 1.8, lt))
        self.rule(c, x, x + 110 * ease_out(smoothstep(1.0, 2.0, lt)), H * 0.60, 0.5)
        src = text_layer(sc["source"], "light", 18, MUTED, tr=0.5)
        self.paste(c, src, (x, H * 0.645), smoothstep(1.4, 2.4, lt))
        # progress dashes
        for i in range(total):
            on = i == idx
            col = GOLD if on else (255, 255, 255)
            lay = Image.new("RGBA", (46, 6), (0, 0, 0, 0))
            ImageDraw.Draw(lay).rectangle([0, 0, 45 if on else 26, 2],
                                          fill=(col[0], col[1], col[2], 210 if on else 60))
            self.paste(c, lay, (x + i * 56, H * 0.775), 1.0)
        return c

    def s_today(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        ti = text_layer(sc["title"], "serif_b", 62, PAPER, tr=1.4)
        self.paste(c, ti, (W * 0.10, H * 0.22), smoothstep(0.3, 1.4, lt))
        self.rule(c, W * 0.10, W * 0.10 + 170 * ease_out(smoothstep(0.6, 1.8, lt)), H * 0.325, 0.65)
        y = H * 0.42
        for i, (lab, val) in enumerate(sc["facts"]):
            a = smoothstep(0.9 + i * 0.35, 1.8 + i * 0.35, lt)
            lb = text_layer(lab.upper(), "med", 18, GOLD, tr=3.2)
            self.paste(c, lb, (W * 0.10, y), a)
            vl = text_layer(val, "light", 34, PAPER, tr=0.6)
            self.paste(c, vl, (W * 0.10, y + 28), a, dy=(1 - ease_out(a)) * 7)
            y += 96
        nt = text_layer(sc["note"], "serif_i", 30, GOLD_L, tr=0.3)
        self.paste(c, nt, (W * 0.10, H * 0.845), smoothstep(2.2, 3.2, lt))
        # current identity, right side
        bw, bh = fit_box("logo.png", H * 0.50, H * 0.50)
        cx, cy = W * 0.755, H * 0.45
        self.show_plate(c, "logo.png", (bw, bh), cx, cy, 0.5, 0.5,
                        smoothstep(0.6, 1.8, lt), zoom=1.0)
        self.rule(c, cx - bw / 2, cx + bw / 2, cy + bh / 2 + 52, 0.25 * smoothstep(1.4, 2.4, lt))
        src = text_layer(sc["source"], "light", 18, MUTED, tr=0.5)
        self.paste(c, src, (cx - src.width / 2, cy + bh / 2 + 70), smoothstep(1.8, 2.8, lt))
        return c

    def s_sources(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        ti = text_layer(sc["title"], "serif_b", 44, GOLD_L, tr=6.0)
        self.paste(c, ti, (W * 0.14, H * 0.20), smoothstep(0.3, 1.3, lt))
        y = H * 0.32
        for i, it in enumerate(sc["items"]):
            a = smoothstep(0.7 + i * 0.28, 1.6 + i * 0.28, lt)
            ln = text_layer(it, "light", 26, PAPER_DIM, tr=0.3)
            self.paste(c, ln, (W * 0.14, y), a)
            self.rule(c, W * 0.14, W * 0.80, y + 42, 0.10 * a, thick=1)
            y += 62
        nt = text_layer(sc["note"], "serif_i", 28, GOLD_L, tr=0.3)
        self.paste(c, nt, (W * 0.14, H * 0.845), smoothstep(2.4, 3.4, lt))
        return c

    def s_quote(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        lines = wrap(sc["text"], "serif_i", 46, W * 0.70, 0.2)
        total = len(lines)
        y0 = H * 0.5 - (total * 74) / 2 - 10
        for i, line in enumerate(lines):
            a = smoothstep(0.6 + i * 0.85, 1.9 + i * 0.85, lt)
            ln = text_layer(line, "serif_i", 46, PAPER, tr=0.2)
            self.paste(c, ln, (W / 2 - ln.width / 2, y0 + i * 74), a, dy=(1 - ease_out(a)) * 10)
        self.rule(c, W / 2 - 70, W / 2 + 70, y0 + total * 74 + 34, 0.45 * smoothstep(1.2, 3.0, lt))
        return c

    def s_logo(self, sc, t, p):
        c = self.bg.copy()
        lt = t - sc["start"]
        bw, bh = fit_box("logo.png", H * 0.56, H * 0.56)
        cx, cy = W * 0.285, H * 0.50
        self.show_plate(c, "logo.png", (bw, bh), cx, cy, 0.5, 0.5,
                        smoothstep(0.2, 1.6, lt), zoom=1.0)
        x = W * 0.545
        ti = text_layer(sc["title"], "serif_k", 62, PAPER, tr=7.0)
        self.paste(c, ti, (x, H * 0.300), smoothstep(0.8, 2.0, lt))
        self.rule(c, x, x + 160 * ease_out(smoothstep(1.2, 2.6, lt)), H * 0.398, 0.6)
        ty = H * 0.445
        tl = sc["tagline"].split("\n") if "\n" in sc["tagline"] else wrap(sc["tagline"], "serif_i", 38, W * 0.365, 0.3)
        for i, line in enumerate(tl):
            tg = text_layer(line, "serif_i", 38, GOLD_L, tr=0.3)
            self.paste(c, tg, (x, ty + i * 56), smoothstep(1.6 + i * 0.35, 2.9 + i * 0.35, lt),
                       dy=(1 - ease_out(smoothstep(1.6 + i * 0.35, 2.9 + i * 0.35, lt))) * 8)
        pe = text_layer(sc["period"], "light", 26, PAPER_DIM, tr=5.0)
        self.paste(c, pe, (x, H * 0.655), smoothstep(2.6, 3.8, lt))
        return c

    # ------------------------------------------------------------ frame
    KIND = {}

    def render_scene(self, sc, t):
        return getattr(self, "s_" + sc["kind"])(sc, t, clamp01((t - sc["start"]) / sc["dur"]))

    def frame(self, t):
        idx = 0
        for i, s in enumerate(T.S):
            if s["start"] <= t < s["start"] + s["dur"]:
                idx = i
                break
        else:
            idx = len(T.S) - 1
        sc = T.S[idx]
        img = self.render_scene(sc, t)

        # cross-dissolve into the next scene
        nxt = T.S[idx + 1] if idx + 1 < len(T.S) else None
        if nxt is not None:
            fade = 1.5
            if t > nxt["start"] - fade:
                e = smoothstep(0.0, 1.0, (t - (nxt["start"] - fade)) / fade)
                b = self.render_scene(nxt, t)
                img = Image.blend(img.convert("RGB"), b.convert("RGB"), e)
        # and out of the previous
        if idx > 0:
            prv = T.S[idx - 1]
            fade = 1.5
            if t < sc["start"] + fade * 0.0:
                pass

        a = np.asarray(img.convert("RGB"), dtype=np.float32)
        a *= self.vig
        a += self.grain[int(t * FPS) % len(self.grain)]
        fade = 1.0
        if t < 2.5:
            fade *= smoothstep(0.2, 2.5, t)
        if t > T.DUR - 4.0:
            fade *= 1.0 - smoothstep(T.DUR - 4.0, T.DUR - 0.4, t)
        if fade < 1.0:
            a *= fade
        np.clip(a, 0, 255, out=a)
        return a.astype(np.uint8)


def encode(out_path, audio, frames_only=None, start=0.0, end=None):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    doc = Doc()
    end = T.DUR if end is None else end
    frames = int(round((end - start) * FPS))
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    if frames_only:
        for tt in frames_only:
            Image.fromarray(doc.frame(tt)).save(os.path.join(out_path, f"f_{tt:07.2f}.png"))
        return

    cmd = [ff, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", audio,
           "-c:v", "libx264", "-preset", "medium", "-crf", "23",
           "-maxrate", "1.9M", "-bufsize", "3.8M",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
           "-g", "60", "-keyint_min", "30", "-sc_threshold", "0",
           "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
           "-shortest", "-movflags", "+faststart", out_path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(frames):
        t = start + i / FPS
        p.stdin.write(doc.frame(t).tobytes())
        if i % 300 == 0:
            print(f"  {i}/{frames} ({100*i/frames:.0f}%) t={t:6.1f}s", flush=True)
    p.stdin.close()
    p.wait()
    print("  done ->", out_path, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "sharri_history.mp4"))
    ap.add_argument("--audio", default=os.path.join(ROOT, "build", "score_doc.wav"))
    ap.add_argument("--frames", default=None)
    ap.add_argument("--dumpdir", default=os.path.join(ROOT, "build", "frames"))
    a = ap.parse_args()
    if a.frames:
        os.makedirs(a.dumpdir, exist_ok=True)
        encode(a.dumpdir, a.audio, frames_only=[float(x) for x in a.frames.split(",")])
        print("dumped")
    else:
        encode(a.out, a.audio)
