"""SHARRI CENTER -- «LOJË SHPËRBLYESE 2026/2027» spot.

One code base, three compositions (9:16, 1:1, 16:9). Every image is a fragment
of the official campaign poster -- no stock, no invented product, no invented date.
"""
import argparse
import math
import os
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
FONT_DIR = os.path.join(ROOT, "..", "fonts")

FPS = 30
DUR = 24.6

INK = (10, 9, 8)
DEEP = (74, 8, 12)
PAPER = (243, 236, 225)
PAPER_DIM = (183, 172, 158)
GOLD = (198, 162, 100)
GOLD_L = (232, 206, 160)
RED = (237, 27, 36)
MUTED = (140, 130, 118)

FF = {
    "serif": "Playfair-400.ttf",
    "serif_b": "Playfair-700.ttf",
    "serif_k": "Playfair-900.ttf",
    "serif_i": "Playfair-400i.ttf",
    "light": "Montserrat-Light.ttf",
    "reg": "Montserrat-Regular.ttf",
    "med": "Montserrat-Medium.ttf",
    "semi": "Montserrat-SemiBold.ttf",
    "bold": "Montserrat-Bold.ttf",
}


def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def smooth(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    x = clamp01((t - a) / (b - a))
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def ease_back(x):
    x = clamp01(x)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


@lru_cache(maxsize=64)
def font(kind, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, FF[kind]), int(max(8, size)))


def tw(f, text, tr):
    return sum(f.getlength(c) for c in text) + tr * max(0, len(text) - 1)


@lru_cache(maxsize=512)
def text_layer(text, kind, size, color, tr=0.0, alpha=255):
    f = font(kind, size)
    asc, desc = f.getmetrics()
    w = int(tw(f, text, tr)) + 4
    h = asc + desc + 4
    im = Image.new("RGBA", (max(2, w), max(2, h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 2
    for c in text:
        if c != " ":
            d.text((x, 2), c, font=f, fill=(color[0], color[1], color[2], int(alpha)))
        x += f.getlength(c) + tr
    return im


def lines_of(text):
    return text.split("\n")


@lru_cache(maxsize=128)
def wrap(text, kind, size, max_w, tr=0.0):
    f = font(kind, size)
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if tw(f, t, tr) <= max_w or not cur:
            cur = t
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out


@lru_cache(maxsize=32)
def asset_ar(name):
    w, h = Image.open(os.path.join(ASSETS, name + ".png")).size
    return w / h


class Scene:
    def __init__(self, start, dur, kind, **kw):
        self.start, self.dur, self.kind = start, dur, kind
        self.__dict__.update(kw)


def build_scenes():
    out = []
    t = [0.0]

    def add(dur, kind, **kw):
        out.append(Scene(round(t[0], 3), dur, kind, **kw))
        t[0] += dur

    add(3.2, "cold")
    add(4.4, "hero")
    add(2.6, "car", count="2×", name="Skoda Kamiq 2026", sub="Vetura kryesore e fushatës")
    add(2.0, "prize", img="prod_phone", count="7×", name="Samsung Galaxy A57",
        sub="Ekran 120 Hz", prod=True)
    add(2.0, "prize", img="prod_tv", count="6×", name="TV Samsung", sub="4K QLED · Smart TV", prod=True)
    add(2.1, "vouch", count="30×", name="Voucher", sub="20 × 50 €   ·   10 × 100 €")
    add(2.4, "appl", count="Delon", name="Pajisje shtëpiake")
    add(2.8, "brands")
    add(round(DUR - t[0], 3), "end")
    return out


S = build_scenes()


class Promo:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.u = min(W, H) / 1080.0
        self.mode = "stack" if H / W > 1.2 else "side"
        self.square = abs(H - W) < 24
        self.bg = self._bg()
        rs = np.random.default_rng(11)
        self.grain = [rs.normal(0, 1.3, (H, W, 1)).astype(np.float32) for _ in range(3)]
        self.vig = self._vig()
        self.cards = {}

    # ---------------------------------------------------------------- base
    def _bg(self):
        W, H = self.W, self.H
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
        top = np.array([20, 12, 12], dtype=np.float32)
        bot = np.array([6, 5, 5], dtype=np.float32)
        arr = np.repeat(top[None, None, :] * (1 - yy[:, :, None]) + bot[None, None, :] * yy[:, :, None], W, axis=1)
        glow = np.exp(-(((xx - 0.22) ** 2) / 0.10 + ((yy - 0.86) ** 2) / 0.13))
        arr += glow[:, :, None] * np.array([78, 10, 14], dtype=np.float32)
        glow2 = np.exp(-(((xx - 0.86) ** 2) / 0.14 + ((yy - 0.06) ** 2) / 0.10))
        arr += glow2[:, :, None] * np.array([26, 14, 8], dtype=np.float32)
        rs = np.random.default_rng(5)
        arr += rs.normal(0, 2.0, (H, W, 1)).astype(np.float32)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    def _vig(self):
        W, H = self.W, self.H
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 * 0.85 + ((yy - H / 2) / (H / 2)) ** 2)
        v = 1.0 - 0.34 * np.clip((r - 0.42) / 1.0, 0, 1) ** 1.3
        return np.repeat(v[:, :, None], 3, axis=2).astype(np.float32)

    # --------------------------------------------------------------- assets
    def card(self, name, box_w, box_h, border=3, shadow=26):
        """image + soft shadow + hairline, cached per size"""
        key = (name, int(box_w), int(box_h))
        if key in self.cards:
            return self.cards[key]
        if len(self.cards) > 80:
            self.cards.clear()
        im = Image.open(os.path.join(ASSETS, name + ".png")).convert("RGB")
        k = max(box_w / im.width, box_h / im.height)
        im = im.resize((max(1, int(im.width * k + 0.5)), max(1, int(im.height * k + 0.5))), Image.LANCZOS)
        x = (im.width - int(box_w)) // 2
        y = (im.height - int(box_h)) // 2
        im = im.crop((x, y, x + int(box_w), y + int(box_h)))
        pad = shadow * 2
        w, h = im.width + 2 * border, im.height + 2 * border
        out = Image.new("RGBA", (w + pad, h + pad), (0, 0, 0, 0))
        sh = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sh).rectangle([0, 0, w - 1, h - 1], fill=170)
        sh = sh.filter(ImageFilter.GaussianBlur(shadow))
        black = Image.new("RGBA", out.size, (0, 0, 0, 0))
        black.paste(Image.new("RGBA", (w, h), (0, 0, 0, 255)), (pad, pad + 6), sh)
        out = Image.alpha_composite(out, black)
        frame = Image.new("RGBA", (w, h), (255, 255, 255, 26))
        out.paste(frame, (pad, pad))
        out.paste(im, (pad + border, pad + border))
        d = ImageDraw.Draw(out)
        d.rectangle([pad, pad, pad + w - 1, pad + h - 1], outline=(255, 255, 255, 60), width=1)
        self.cards[key] = (out, pad)
        return out, pad

    def blur_bg(self, name):
        key = ("bg", name)
        if key in self.cards:
            return self.cards[key]
        im = Image.open(os.path.join(ASSETS, name + ".png")).convert("RGB")
        k = max(self.W / im.width, self.H / im.height)
        im = im.resize((int(im.width * k + 1), int(im.height * k + 1)), Image.LANCZOS)
        x = (im.width - self.W) // 2
        y = (im.height - self.H) // 2
        im = im.crop((x, y, x + self.W, y + self.H))
        im = im.filter(ImageFilter.GaussianBlur(int(46 * self.u)))
        arr = np.asarray(im, dtype=np.float32) * 0.40
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
        # keep it dark at the edges so type stays readable
        im.putalpha(Image.eval(im.split()[3], lambda v: v)) if False else None
        self.cards[key] = im
        return im

    def paste(self, c, layer, pos, alpha=1.0, scale=1.0):
        if alpha <= 0.004:
            return
        if scale != 1.0:
            layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))),
                                 Image.BILINEAR)
        if alpha < 0.999:
            a = layer.split()[3].point(lambda v: int(v * alpha))
            layer = layer.copy()
            layer.putalpha(a)
        c.paste(layer, (int(pos[0]), int(pos[1])), layer)

    def show_card(self, c, name, box, cx, cy, alpha=1.0, scale=1.0, push=1.0):
        # the layer is cached at its nominal size and the slow push-in is applied
        # as a resample, so the cache can never grow one entry per frame
        layer, pad = self.card(name, box[0], box[1])
        if push != 1.0 or scale != 1.0:
            layer = layer.resize((int(layer.width * scale * push), int(layer.height * scale * push)),
                                 Image.BILINEAR)
        x = cx - layer.width / 2
        y = cy - layer.height / 2
        self.paste(c, layer, (x, y), alpha)
        return layer

    def show_prod(self, c, name, box, cx, cy, alpha=1.0, scale=1.0, push=1.0):
        """product photograph (its own white studio set) floating on the dark frame"""
        key = ("prod", name, int(box[0]), int(box[1]))
        if key not in self.cards:
            im = Image.open(os.path.join(ASSETS, name + ".png")).convert("RGB")
            bw, bh = key[2], key[3]
            k = min(bw / im.width, bh / im.height)
            im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
            pad = int(46 * self.u)
            out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
            sh = Image.new("L", im.size, 255)
            sh = sh.filter(ImageFilter.GaussianBlur(int(22 * self.u)))
            shadow = Image.new("RGBA", out.size, (0, 0, 0, 0))
            shadow.paste(Image.new("RGBA", im.size, (0, 0, 0, 235)), (pad, pad + int(14 * self.u)), sh)
            out = Image.alpha_composite(out, shadow)
            out.paste(im, (pad, pad))
            if len(self.cards) > 80:
                self.cards.clear()
            d = ImageDraw.Draw(out)
            d.rectangle([pad, pad, pad + im.width - 1, pad + im.height - 1], outline=(255, 255, 255, 36), width=1)
            self.cards[key] = (out, pad)
        layer, pad = self.cards[key]
        if scale != 1.0 or push != 1.0:
            k = scale * push
            layer = layer.resize((int(layer.width * k), int(layer.height * k)), Image.BILINEAR)
            pad = pad * k
        self.paste(c, layer, (cx - layer.width / 2, cy - layer.height / 2), alpha)
        return layer

    def rule(self, c, x0, x1, y, alpha=1.0, color=GOLD, thick=2):
        if alpha <= 0.01:
            return
        lay = Image.new("RGBA", (max(2, int(abs(x1 - x0))), thick + 2), (0, 0, 0, 0))
        ImageDraw.Draw(lay).rectangle([0, 0, lay.width, thick], fill=(color[0], color[1], color[2], int(255 * alpha)))
        c.paste(lay, (int(min(x0, x1)), int(y)), lay)

    # --------------------------------------------------------------- scenes
    def s_cold(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        cx = W / 2
        maxw = W * 0.88
        yr = text_layer("2026 / 2027", "semi", int(22 * u), GOLD_L, tr=7 * u)
        s1 = text_layer("LOJË", "serif_k", int(122 * u), PAPER, tr=10 * u)
        s2 = text_layer("SHPËRBLYESE", "serif_k", int(98 * u), RED, tr=6 * u)
        for nm, lay in (("s1", s1), ("s2", s2)):
            if lay.width > maxw:
                k = maxw / lay.width
                lay = lay.resize((int(lay.width * k), int(lay.height * k)), Image.LANCZOS)
            if nm == "s1":
                s1 = lay
            else:
                s2 = lay
        bl = text_layer("Fushata e re e shpërblimeve", "light", int(26 * u), PAPER_DIM, tr=1.5)
        gap = 40 * u
        total = yr.height + 34 * u + s1.height * 0.94 + s2.height + gap + bl.height
        y = H * 0.5 - total / 2
        # hairline draws first
        g = smooth(t, 0.1, 1.3)
        self.rule(c, cx - 130 * u * ease_out(g), cx + 130 * u * ease_out(g), y - 44 * u, 0.85 * g)
        self.paste(c, yr, (cx - yr.width / 2, y), smooth(t, 0.3, 1.1))
        y += yr.height + 34 * u
        a1 = smooth(t, 0.5, 1.8)
        self.paste(c, s1, (cx - s1.width / 2, y), a1, 1.0 + 0.04 * (1 - ease_out(a1)))
        y += s1.height * 0.94
        a2 = smooth(t, 0.75, 2.1)
        self.paste(c, s2, (cx - s2.width / 2, y), a2, 1.0 + 0.04 * (1 - ease_out(a2)))
        y += s2.height + gap
        self.paste(c, bl, (cx - bl.width / 2, y), smooth(t, 1.5, 2.5))
        return c

    def s_hero(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        copy = ("Bli nga markat pjesëmarrëse\nnë vlerë 29,99 € ose më shumë\ndhe fito shansin të shpërblehesh.")
        if self.mode == "stack":
            bw = W * (0.68 if self.square else 1.06)
            bh = min(bw / 0.8045, H * 0.80)
            bw = bh * 0.8045
            cx = W / 2
            cy = H - bh / 2 + H * (0.02 if self.square else 0.03)
            tx, ty = W / 2, H * (0.065 if self.square else 0.115)
            maxw = W * 0.88
            center = True
        else:
            bh = H * 0.86
            bw = bh * 0.8045
            cx, cy = W * 0.745, H * 0.50
            tx, ty = W * 0.075, H * 0.245
            maxw = W * 0.42
            center = False
        self.show_card(c, "poster_2026", (bw, bh), cx, cy, smooth(t, 0.02, 0.55), 1.0, 1.0 + 0.04 * p)

        size = int(44 * u)
        layers = [text_layer(l, "serif_b", size, PAPER, tr=0.5) for l in lines_of(copy)]
        y = ty
        l1 = text_layer("BLI · FITO", "semi", int(19 * u), GOLD, tr=5 * u)
        if center:
            self.paste(c, l1, (W / 2 - l1.width / 2, y), smooth(t, 0.25, 0.9))
            y += l1.height + 14 * u
            for i, lay in enumerate(layers):
                if lay.width > maxw:
                    k = maxw / lay.width
                    lay = lay.resize((int(lay.width * k), int(lay.height * k)), Image.LANCZOS)
                aa = smooth(t, 0.4 + i * 0.18, 1.4 + i * 0.18)
                self.paste(c, lay, (W / 2 - lay.width / 2, y + i * size * 1.18), aa)
        else:
            self.paste(c, l1, (tx, y), smooth(t, 0.25, 0.9))
            y += l1.height + 16 * u
            for i, lay in enumerate(layers):
                aa = smooth(t, 0.4 + i * 0.18, 1.4 + i * 0.18)
                self.paste(c, lay, (tx, y + i * size * 1.16), aa)
            y2 = y + len(layers) * size * 1.16 + 26 * u
            self.rule(c, tx, tx + 120 * u * ease_out(smooth(t, 1.1, 2.1)), y2, 0.55)
            note = text_layer("Markat pjesëmarrëse i gjeni në qendër.", "light", int(20 * u), MUTED, tr=0.5)
            self.paste(c, note, (tx, y2 + 26 * u), smooth(t, 1.5, 2.4))
        return c

    def s_prize(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        ar = asset_ar(sc.img)
        if self.mode == "stack":
            self.paste(c, self.blur_bg("poster_2026"), (0, 0), smooth(t, 0.0, 0.5) * 0.62)
            bw = W * 0.92
            bh = bw / ar
            if bh > H * 0.40:
                bh = H * 0.40
                bw = bh * ar
            cnt = text_layer(sc.count, "serif_k", int(124 * u), RED, tr=3 * u)
            nm = text_layer(sc.name, "serif_b", int(58 * u), PAPER, tr=1.0)
            if nm.width > W * 0.90:
                k = W * 0.90 / nm.width
                nm = nm.resize((int(nm.width * k), int(nm.height * k)), Image.LANCZOS)
            sb = text_layer(sc.sub, "light", int(25 * u), PAPER_DIM, tr=0.8)
            self.footer(c, t)
            block = cnt.height * 0.80 + 40 * u + bh + 40 * u + nm.height + 16 * u + sb.height
            top = (H - block) / 2
            self.paste(c, cnt, (W / 2 - cnt.width / 2, top), smooth(t, 0.10, 0.7),
                       1.0 + 0.04 * (1 - ease_out(smooth(t, 0.1, 0.9))))
            y = top + cnt.height * 0.80 + 40 * u
            e = ease_out(smooth(t, 0.02, 0.5))
            draw = self.show_prod if getattr(sc, "prod", False) else self.show_card
            draw(c, sc.img, (bw, bh), W / 2, y + bh / 2 + (1 - e) * 26 * u,
                 smooth(t, 0.0, 0.35), 1.0, 1.0 + 0.05 * p)
            y += bh + 40 * u
            self.paste(c, nm, (W / 2 - nm.width / 2, y), smooth(t, 0.34, 1.05))
            y += nm.height + 16 * u
            self.paste(c, sb, (W / 2 - sb.width / 2, y), smooth(t, 0.5, 1.25))
        else:
            bh = H * 0.60
            bw = bh * ar
            if bw > W * 0.50:
                bw = W * 0.50
                bh = bw / ar
            cx, cy = W * 0.70, H * 0.47
            e = ease_out(smooth(t, 0.02, 0.5))
            draw = self.show_prod if getattr(sc, "prod", False) else self.show_card
            draw(c, sc.img, (bw, bh), cx, cy + (1 - e) * 26 * u, smooth(t, 0.0, 0.35),
                 1.0, 1.0 + 0.05 * p)
            x = W * 0.075
            cnt = text_layer(sc.count, "serif_k", int(104 * u), RED, tr=2 * u)
            nm = text_layer(sc.name, "serif_b", int(52 * u), PAPER, tr=1.0)
            if nm.width > W * 0.36:
                k = W * 0.36 / nm.width
                nm = nm.resize((int(nm.width * k), int(nm.height * k)), Image.LANCZOS)
            sb = text_layer(sc.sub, "light", int(23 * u), PAPER_DIM, tr=0.6)
            if sb.width > W * 0.36:
                k = W * 0.36 / sb.width
                sb = sb.resize((int(sb.width * k), int(sb.height * k)), Image.LANCZOS)
            self.footer(c, t)
            total = cnt.height * 0.90 + 4 * u + nm.height + 40 * u + sb.height
            y = H * 0.5 - total / 2
            self.paste(c, cnt, (x, y), smooth(t, 0.18, 0.8))
            y += cnt.height * 0.90 + 4 * u
            self.paste(c, nm, (x, y), smooth(t, 0.3, 1.0))
            y += nm.height + 18 * u
            self.rule(c, x, x + 90 * u * ease_out(smooth(t, 0.5, 1.4)), y, 0.55)
            self.paste(c, sb, (x, y + 22 * u), smooth(t, 0.6, 1.4))
        return c

    def s_vouch(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        self.paste(c, self.blur_bg("poster_2026"), (0, 0), smooth(t, 0.0, 0.5) * 0.5)
        cnt = text_layer(sc.count, "serif_k", int(118 * u), RED, tr=3 * u)
        nm = text_layer(sc.name, "serif_b", int(58 * u), PAPER, tr=1.0)
        sb = text_layer(sc.sub, "light", int(27 * u), GOLD_L, tr=1.2)
        self.footer(c, t)
        block = cnt.height * 0.82 + 44 * u + int(W * 248 / 1200) + 46 * u + nm.height + 18 * u + sb.height
        top = (H - block) / 2
        self.paste(c, cnt, (W / 2 - cnt.width / 2, top), smooth(t, 0.08, 0.7))
        im = Image.open(os.path.join(ASSETS, "vouch.png")).convert("RGB")
        sw, sh = W, int(W * im.height / im.width)
        im = im.resize((sw, sh), Image.LANCZOS)
        lay = im.convert("RGBA")
        mask = Image.new("L", (sw, sh), 255)
        md = ImageDraw.Draw(mask)
        fe = int(sw * 0.09)
        for i in range(fe):
            v = int(255 * i / fe)
            md.line([(i, 0), (i, sh)], fill=v)
            md.line([(sw - 1 - i, 0), (sw - 1 - i, sh)], fill=v)
        lay.putalpha(mask)
        sy = top + cnt.height * 0.82 + 44 * u
        self.paste(c, lay, (0, sy), smooth(t, 0.15, 0.9))
        y = sy + sh + 46 * u
        self.paste(c, nm, (W / 2 - nm.width / 2, y), smooth(t, 0.35, 1.05))
        self.paste(c, sb, (W / 2 - sb.width / 2, y + nm.height + 18 * u), smooth(t, 0.5, 1.2))
        return c

    def s_appl(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        self.paste(c, self.blur_bg("poster_2026"), (0, 0), smooth(t, 0.0, 0.5) * 0.5)
        # brand word
        nm = text_layer(sc.count, "serif_b", int(104 * u), RED, tr=2 * u)
        top = H * (0.225 if self.mode == "stack" else 0.17)
        self.paste(c, nm, (W / 2 - nm.width / 2, top), smooth(t, 0.05, 0.75))
        cap = text_layer("PAJISJE SHTËPIAKE", "semi", int(21 * u), GOLD_L, tr=6 * u)
        self.paste(c, cap, (W / 2 - cap.width / 2, top + nm.height + 10 * u), smooth(t, 0.25, 0.95))
        # appliance strip, edge-to-edge with soft ends
        im = Image.open(os.path.join(ASSETS, "appliances.png")).convert("RGB")
        sw = W
        sh = int(sw * im.height / im.width)
        im = im.resize((sw, sh), Image.LANCZOS)
        lay = im.convert("RGBA")
        mask = Image.new("L", (sw, sh), 255)
        md = ImageDraw.Draw(mask)
        fe = int(sw * 0.07)
        for i in range(fe):
            v = int(255 * i / fe)
            md.line([(i, 0), (i, sh)], fill=v)
            md.line([(sw - 1 - i, 0), (sw - 1 - i, sh)], fill=v)
        lay.putalpha(mask)
        sy = top + nm.height + 10 * u + cap.height + 46 * u
        self.paste(c, lay, (0, sy), smooth(t, 0.2, 0.9))
        # exact counts from the poster, as a small grid of figures
        y = sy + sh + 64 * u
        grid = (("7×", "frigorifer", "3×", "enëlarëse", "2×", "lavatriçe"),
                ("3×", "furrë", "1×", "pllakë", "1×", "friz"))
        cellw = W * 0.30
        x0 = W / 2 - cellw * 1.5
        for r, row in enumerate(grid):
            for i in range(3):
                num, lab = row[i * 2], row[i * 2 + 1]
                a_ = text_layer(num, "serif_b", int(50 * u), RED, tr=1 * u)
                b_ = text_layer(lab, "light", int(21 * u), PAPER_DIM, tr=1.0)
                cx = x0 + cellw * (i + 0.5)
                al = smooth(t, 0.22 + r * 0.10 + i * 0.04, 0.80 + r * 0.10 + i * 0.04)
                yy = y + r * 132 * u
                self.paste(c, a_, (cx - a_.width / 2, yy), al)
                self.paste(c, b_, (cx - b_.width / 2, yy + a_.height - 6 * u), al)
        self.footer(c, t)
        return c

    def s_car(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        self.paste(c, self.blur_bg("poster_2026"), (0, 0), smooth(t, 0.0, 0.5) * 0.55)
        cnt = text_layer(sc.count, "serif_k", int(120 * u), RED, tr=2 * u)
        if self.mode == "stack":
            bw = W * 0.94
            bh = bw / asset_ar("prod_car")
            # warm halo behind the print
            halo = Image.new("RGBA", (int(bw * 1.2), int(bh * 2.2)), (0, 0, 0, 0))
            ImageDraw.Draw(halo).ellipse([bw * 0.1, bh * 0.55, bw * 1.1, bh * 1.75], fill=(237, 27, 36, 40))
            halo = halo.filter(ImageFilter.GaussianBlur(int(40 * u)))
            self.paste(c, halo, (W / 2 - halo.width / 2, H * 0.375), smooth(t, 0.0, 0.7))
            self.paste(c, cnt, (W / 2 - cnt.width / 2, H * 0.19), smooth(t, 0.10, 0.7))
            cy = H * 0.47
            e = ease_out(smooth(t, 0.02, 0.5))
            self.show_prod(c, "prod_car", (bw, bh), W / 2, cy + (1 - e) * 26 * u,
                           smooth(t, 0.0, 0.35), 1.0, 1.0 + 0.04 * p)
            nm = text_layer(sc.name, "serif_b", int(62 * u), PAPER, tr=1.0)
            if nm.width > W * 0.88:
                k = W * 0.88 / nm.width
                nm = nm.resize((int(nm.width * k), int(nm.height * k)), Image.LANCZOS)
            self.paste(c, nm, (W / 2 - nm.width / 2, H * 0.62), smooth(t, 0.4, 1.15))
            self.rule(c, W / 2 - 70 * u, W / 2 + 70 * u, H * 0.69, 0.5 * smooth(t, 0.5, 1.3))
            sb = text_layer(sc.sub, "light", int(24 * u), PAPER_DIM, tr=0.7)
            self.paste(c, sb, (W / 2 - sb.width / 2, H * 0.72), smooth(t, 0.55, 1.3))
            self.footer(c, t)
        else:
            bh = H * 0.50
            bw = bh * asset_ar("prod_car")
            if bw > W * 0.53:
                bw = W * 0.53
                bh = bw / asset_ar("prod_car")
            cx, cy = W * 0.675, H * 0.44
            self.show_prod(c, "prod_car", (bw, bh), cx, cy + (1 - ease_out(smooth(t, 0.02, 0.5))) * 26 * u,
                           smooth(t, 0.0, 0.4), 1.0, 1.0 + 0.04 * p)
            iw = W * 0.185
            ih = iw / asset_ar("prod_car_side")
            self.show_prod(c, "prod_car_side", (iw, ih), W * 0.765, H * 0.775, smooth(t, 0.4, 1.1))
            x = W * 0.075
            self.paste(c, cnt, (x, H * 0.30), smooth(t, 0.1, 0.7))
            nm = text_layer(sc.name, "serif_b", int(56 * u), PAPER, tr=1.0)
            if nm.width > W * 0.31:
                k = W * 0.31 / nm.width
                nm = nm.resize((int(nm.width * k), int(nm.height * k)), Image.LANCZOS)
            self.paste(c, nm, (x, H * 0.30 + cnt.height * 0.9), smooth(t, 0.3, 1.0))
            sb = text_layer(sc.sub, "light", int(23 * u), PAPER_DIM, tr=0.6)
            self.paste(c, sb, (x, H * 0.30 + cnt.height * 0.9 + nm.height + 18 * u), smooth(t, 0.45, 1.2))
            self.footer(c, t)
        return c

    def s_duo(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        if self.mode == "stack":
            bh = H * 0.31
            bw = W * 0.415
            gap = W * 0.035
            total_w = bw * 2 + gap
            cnt = text_layer(sc.count, "serif_k", int(74 * u), RED, tr=2 * u)
            cnt = text_layer(sc.count, "serif_k", int(74 * u), RED, tr=2 * u)
            nm = text_layer(sc.name, "serif_b", int(48 * u), PAPER, tr=1.0)
            sb = text_layer(sc.sub, "light", int(23 * u), PAPER_DIM, tr=0.4)
            self.footer(c, t)
            block = bh + 40 * u + cnt.height * 0.9 + nm.height + 16 * u + sb.height
            top = (H - block) / 2 * 0.96
            cy = top + bh / 2
            x0 = W / 2 - total_w / 2
            for i, nmk in enumerate((sc.img1, sc.img2)):
                e = ease_out(smooth(t, 0.03 + i * 0.1, 0.5 + i * 0.1))
                self.show_card(c, nmk, (bw, bh), x0 + bw / 2, cy + (1 - e) * 26 * u,
                               smooth(t, i * 0.08, 0.4 + i * 0.08), 1.0, 1.0 + 0.05 * p)
                x0 += bw + gap
            y = top + bh + 40 * u
            self.paste(c, cnt, (W / 2 - cnt.width / 2, y), smooth(t, 0.3, 0.95))
            y += cnt.height * 0.9
            self.paste(c, nm, (W / 2 - nm.width / 2, y), smooth(t, 0.42, 1.1))
            y += nm.height + 16 * u
            self.paste(c, sb, (W / 2 - sb.width / 2, y), smooth(t, 0.55, 1.25))
        else:
            bh = H * 0.56
            b1 = bh * asset_ar(sc.img1)
            b2 = bh * asset_ar(sc.img2)
            gap = W * 0.02
            x0 = W * 0.845 - (b1 + gap + b2)
            cy = H * 0.48
            for i, nmk in enumerate((sc.img1, sc.img2)):
                e = ease_out(smooth(t, 0.03 + i * 0.1, 0.5 + i * 0.1))
                self.show_card(c, nmk, (bw, bh), x0 + bw / 2, cy + (1 - e) * 26 * u,
                               smooth(t, i * 0.08, 0.4 + i * 0.08), 1.0, 1.0 + 0.05 * p)
                x0 += bw + gap
            x = W * 0.075
            cnt = text_layer(sc.count, "serif_k", int(96 * u), RED, tr=2 * u)
            nm = text_layer(sc.name, "serif_b", int(48 * u), PAPER, tr=1.0)
            sb = text_layer(sc.sub, "light", int(22 * u), PAPER_DIM, tr=0.4)
            self.paste(c, cnt, (x, H * 0.30), smooth(t, 0.3, 0.95))
            self.paste(c, nm, (x, H * 0.30 + cnt.height * 0.92), smooth(t, 0.42, 1.1))
            self.rule(c, x, x + 90 * u, H * 0.30 + cnt.height * 0.92 + nm.height + 20 * u, 0.5)
            self.paste(c, sb, (x, H * 0.30 + cnt.height * 0.92 + nm.height + 42 * u), smooth(t, 0.55, 1.25))
        return c

    def s_brands(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        ti = text_layer("BRENDET PJESËMARRËSE", "serif_b", int(40 * u), PAPER, tr=5 * u)
        if ti.width > W * 0.9:
            k = W * 0.9 / ti.width
            ti = ti.resize((int(ti.width * k), int(ti.height * k)), Image.LANCZOS)
        ch = H * (0.24 if self.mode == "stack" else 0.30)
        im = Image.open(os.path.join(ASSETS, "brands.png")).convert("RGB")
        k = ch / im.height
        im = im.resize((int(im.width * k), int(ch)), Image.LANCZOS)
        cw = W
        span = max(0, im.width - cw)
        off = int((0.10 + 0.55 * p) * span) if span else 0
        im = im.crop((off, 0, off + cw, int(ch)))
        lay = Image.new("RGBA", (int(cw), int(ch)), (0, 0, 0, 0))
        lay.paste(im, (0, 0))
        # 6% background so the logos sit on our own dark field
        dim = Image.new("RGBA", lay.size, (12, 10, 9, 120))
        lay = Image.alpha_composite(lay.convert("RGBA"), dim)
        mask = Image.new("L", (int(cw), int(ch)), 255)
        md = ImageDraw.Draw(mask)
        fe = int(cw * 0.08)
        for i in range(fe):
            v = int(255 * i / fe)
            md.line([(i, 0), (i, ch)], fill=v)
            md.line([(cw - 1 - i, 0), (cw - 1 - i, ch)], fill=v)
        lay.putalpha(mask)

        cap = text_layer("Njëzet e më shumë marka pjesëmarrëse — kuponin e gjeni në qendër.",
                         "light", int(21 * u), PAPER_DIM, tr=0.4)
        if cap.width > W * 0.92:
            kk = W * 0.92 / cap.width
            cap = cap.resize((int(cap.width * kk), int(cap.height * kk)), Image.LANCZOS)
        block = ti.height + 46 * u + ch + 34 * u + cap.height
        top = (H - block) / 2 + H * 0.03
        self.paste(c, ti, (W / 2 - ti.width / 2, top), smooth(t, 0.1, 0.8))
        self.rule(c, W / 2 - 70 * u, W / 2 + 70 * u, top + ti.height + 18 * u, 0.55 * smooth(t, 0.2, 0.9))
        self.paste(c, lay, (0, top + ti.height + 46 * u), smooth(t, 0.3, 1.1))
        self.paste(c, cap, (W / 2 - cap.width / 2, top + ti.height + 46 * u + ch + 34 * u),
                   smooth(t, 1.2, 2.1))
        return c

    def s_end(self, sc, t, p):
        c = self.bg.copy()
        u, W, H = self.u, self.W, self.H
        logo = Image.open(os.path.join(ASSETS, "logo.png")).convert("RGB")
        tagline = "Një histori që vazhdon të ndërtohet bashkë me ju."
        if self.mode == "stack":
            side = W * (0.30 if self.square else 0.34)
            lx, ly = W / 2, H * (0.32 if self.square else 0.335)
            tx = W / 2
            center = True
            tw_max = W * 0.86
        else:
            side = H * 0.46
            lx, ly = W * 0.225, H * 0.47
            tx = W * 0.44
            center = False
            tw_max = W * 0.46
        # halo + mark
        halo = Image.new("RGBA", (int(side * 2.0), int(side * 2.0)), (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse([side * 0.35, side * 0.35, side * 1.65, side * 1.65], fill=(237, 27, 36, 46))
        halo = halo.filter(ImageFilter.GaussianBlur(int(34 * u)))
        self.paste(c, halo, (lx - halo.width / 2, ly - halo.height / 2), smooth(t, 0.0, 0.9))
        logo = logo.resize((int(side), int(side)), Image.LANCZOS).convert("RGBA")
        e = ease_out(smooth(t, 0.02, 0.8))
        self.paste(c, logo, (lx - side / 2, ly - side / 2 + (1 - e) * 20 * u), smooth(t, 0.0, 0.7))

        wt = text_layer("SHARRI CENTER", "serif_k", int(50 * u), PAPER, tr=int(6 * u))
        tg = text_layer(tagline, "serif_i", int(32 * u), GOLD_L, tr=0.3)
        if tg.width > tw_max:
            k = tw_max / tg.width
            tg = tg.resize((int(tg.width * k), int(tg.height * k)), Image.LANCZOS)
        ad = text_layer("Komoran · Llapushnik", "light", int(24 * u), PAPER_DIM, tr=3 * u)
        hd = text_layer("@SharriCenter", "med", int(21 * u), MUTED, tr=1.2)

        block = wt.height + 34 * u + 22 * u + tg.height + 34 * u + ad.height + 14 * u + hd.height
        y = ly + side / 2 + 56 * u
        if center:
            y = max(y, H * 0.5 - block / 2 + 40 * u)
        self.paste(c, wt, ((W / 2 - wt.width / 2) if center else tx, y), smooth(t, 0.35, 1.1))
        y += wt.height + 34 * u
        self.rule(c, (W / 2 - 80 * u) if center else tx,
                  (W / 2 + 80 * u * ease_out(smooth(t, 0.6, 1.6))) if center else (tx + 80 * u * ease_out(smooth(t, 0.6, 1.6))),
                  y - 20 * u, 0.55 * smooth(t, 0.5, 1.4))
        self.paste(c, tg, ((W / 2 - tg.width / 2) if center else tx, y), smooth(t, 0.7, 1.6))
        y += tg.height + 34 * u
        self.paste(c, ad, ((W / 2 - ad.width / 2) if center else tx, y), smooth(t, 1.1, 1.9))
        y += ad.height + 14 * u
        self.paste(c, hd, ((W / 2 - hd.width / 2) if center else tx, y), smooth(t, 1.3, 2.1))
        tag = text_layer("LOJË SHPËRBLYESE 2026 / 2027", "semi", int(19 * u), GOLD_L, tr=5 * u)
        self.paste(c, tag, (W / 2 - tag.width / 2, H * 0.925), smooth(t, 1.9, 2.7))
        return c

    def footer(self, c, t):
        u = self.u
        tag = text_layer("LOJË SHPËRBLYESE 2026 / 2027", "semi", int(18 * u), GOLD_L, tr=4.5 * u)
        self.paste(c, tag, (self.W / 2 - tag.width / 2, self.H * 0.925), smooth(t, 0.35, 1.1))
        return c

    # ---------------------------------------------------------------- frame
    def render(self, sc, t):
        p = clamp01((t - sc.start) / max(0.001, sc.dur))
        return getattr(self, "s_" + sc.kind)(sc, t - sc.start, p)

    def frame(self, t):
        idx = 0
        for i, s in enumerate(S):
            if s.start <= t < s.start + s.dur:
                idx = i
                break
        else:
            idx = len(S) - 1
        sc = S[idx]
        img = self.render(sc, t)
        # quick dissolve between beats
        if idx + 1 < len(S):
            nxt = S[idx + 1]
            f = 0.32
            if t > nxt.start - f:
                e = smooth(t, nxt.start - f, nxt.start)
                img = Image.blend(img.convert("RGB"), self.render(nxt, t).convert("RGB"), e)
        a = np.asarray(img.convert("RGB"), dtype=np.float32)
        a *= self.vig
        a += self.grain[int(t * FPS) % len(self.grain)]
        k = 1.0
        if t < 0.5:
            k *= smooth(t, 0.0, 0.5)
        if t > DUR - 1.1:
            k *= 1.0 - smooth(t, DUR - 1.1, DUR - 0.05)
        if k < 1.0:
            a *= k
        np.clip(a, 0, 255, out=a)
        return a.astype(np.uint8)


def sc_tagline():
    return "Një histori që vazhdon të ndërtohet bashkë me ju."


def encode(W, H, out_path, audio, crf=15, maxrate="12M", ss=1.5):
    """ss = supersampling factor: the frames are composed at ss*W x ss*H and
    Lanczos-downscaled inside ffmpeg, so type edges and hairlines stay razor sharp."""
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    RW = int(round(W * ss / 2)) * 2
    RH = int(round(H * ss / 2)) * 2
    p = Promo(RW, RH)
    frames = int(round(DUR * FPS))
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    cmd = [ff, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RW}x{RH}", "-r", str(FPS), "-i", "-",
           "-i", audio,
           "-vf", f"scale={W}:{H}:flags=lanczos+accurate_rnd+full_chroma_int",
           "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
           "-maxrate", maxrate, "-bufsize", "24M",
           "-x264-params", "aq-mode=3:aq-strength=1.0:deblock=-1,-1:psy-rd=1.0,0.15:ref=4",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-g", str(FPS), "-keyint_min", str(FPS // 2), "-sc_threshold", "0",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-shortest", "-movflags", "+faststart", out_path]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(frames):
        pr.stdin.write(p.frame(i / FPS).tobytes())
        if i % 150 == 0:
            print(f"  {W}x{H} {i}/{frames}", flush=True)
    pr.stdin.close()
    pr.wait()
    print("  ->", out_path, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default=os.path.join(ROOT, "build", "promo_score_v2.wav"))
    ap.add_argument("--still", default=None, help="dump a still: WxH@t")
    ap.add_argument("--outdir", default=os.path.join(ROOT, "build"))
    ap.add_argument("--only", default=None, choices=("9x16", "1x1", "16x9"))
    a = ap.parse_args()
    if a.still:
        spec, t = a.still.split("@")
        W, H = (int(x) for x in spec.split("x"))
        p = Promo(W, H)
        os.makedirs(a.outdir, exist_ok=True)
        Image.fromarray(p.frame(float(t))).save(os.path.join(a.outdir, f"still_{W}x{H}_{t}.png"))
        print("still ok")
    else:
        for W, H, name, crf in ((1080, 1920, "9x16", 15), (1080, 1080, "1x1", 15), (1920, 1080, "16x9", 15)):
            if a.only and a.only != name:
                continue
            encode(W, H, os.path.join(a.outdir, f"promo_{name}.mp4"), a.audio, crf)
