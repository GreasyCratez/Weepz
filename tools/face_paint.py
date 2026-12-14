"""The Weepz face print (0.4.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

Our own design, not a copy of any product: the freak-lab stompbox of the earlier skins as a blush-pink enamel box under
a cream and plum screen print.
- the Greasy.wtf mark in a banner at the top, the WEEPZ wordmark with teal tears dripping off the letters;
- seven knobs in three rows (purple caps: the sorrow knobs, teal caps: the rest), a printed scale round every knob and
  the name under it (a standing knob hides what is behind it, never what is under it);
- VOICES, a 3-way toggle: 2, 4 or 6;
- a picture window with the weeping eyes, a lamp and the ENGAGE footswitch with its BYPASS / WEEP caption.
Everything is drawn from code with fixed seeds. Nothing is traced or copied. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5                                                # texture pixels per face unit
FONT_ARCHIVO = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

PINK = (226, 140, 164)                               # the enamel (the 3D box uses the same colour)
CREAM = (250, 242, 232)
PLUM = (70, 28, 76)
TEAL = (52, 170, 176)
PURPLE = (118, 58, 128)
SKY = (120, 214, 240)
INK = (24, 12, 28)


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


def font(path, size):
    return ImageFont.truetype(path, int(round(size * K)))


def P(pts):
    return [(x * K, y * K) for x, y in pts]


class Canvas:
    def __init__(self, base):
        self.im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def refresh(self):
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def text(self, xy, s, size, fill=CREAM, path=FONT_ARCHIVO, track=0.0, anchor="mm"):
        """Tracked text centred (or left / right anchored) on xy, in face units."""
        f = font(path, size)
        ws = [self.d.textlength(ch, font=f) for ch in s]
        total = sum(ws) + track * K * (len(s) - 1)
        x = xy[0] * K - (total / 2 if anchor[0] == "m" else (total if anchor[0] == "r" else 0))
        for ch, w_ in zip(s, ws):
            self.d.text((x, xy[1] * K), ch, font=f, fill=tuple(fill) + (255,), anchor="l" + anchor[1])
            x += w_ + track * K
        return total / K

    def line(self, pts, w=1.0, fill=CREAM, alpha=255):
        self.d.line(P(pts), fill=tuple(fill) + (alpha,), width=max(1, int(round(w * K))), joint="curve")

    def disc(self, cx, cy, r, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=tuple(fill) + (alpha,))

    def ring(self, cx, cy, r, w, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], outline=tuple(fill) + (alpha,),
                       width=max(1, int(round(w * K))))

    def rrect(self, box, r, fill=None, outline=None, w=1.0, alpha=255):
        self.d.rounded_rectangle([v * K for v in box], radius=r * K, fill=None if fill is None else tuple(fill) + (alpha,),
                                 outline=None if outline is None else tuple(outline) + (alpha,), width=max(1, int(round(w * K))))

    def paste_mask(self, mask, xy, fill, alpha=255):
        layer = Image.new("RGBA", mask.size, tuple(fill) + (255,))
        layer.putalpha(mask.point(lambda v: v * alpha // 255))
        self.im.alpha_composite(layer, (int(round(xy[0])), int(round(xy[1]))))
        self.refresh()


# ----------------------------------------------------------------------------------------------------------------
# The ground: enamel with a faint orange peel
# ----------------------------------------------------------------------------------------------------------------
def ground():
    w, h = G.FW * K, G.FH * K
    rng = np.random.default_rng(3)
    peel = (value_noise(w, h, 3, rng) - 0.5) * 0.030 + (value_noise(w, h, 40 * K // 5 * 5 // 5, rng) - 0.5) * 0.05
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + peel - 0.05 * v
    return np.array(PINK, np.float32)[None, None, :] * lum[..., None]


# ----------------------------------------------------------------------------------------------------------------
# Parts of the print
# ----------------------------------------------------------------------------------------------------------------
def banner(c):
    mw = 84
    m = gc_mark.mask(int(mw * K))
    c.paste_mask(m, ((G.FW / 2 - mw / 2) * K, (33 - m.height / K / 2) * K), CREAM)
    for side in (-1, 1):
        x0 = G.FW / 2 + side * 54
        x1 = G.FW / 2 + side * 128
        c.line([(x0, 33), (x1, 33)], w=0.7, fill=CREAM, alpha=210)
        c.disc(x1, 33, 1.8, CREAM, 230)
        c.line([(x0, 29), (x0 + side * 10, 29)], w=0.5, fill=CREAM, alpha=140)
        c.line([(x0, 37), (x0 + side * 10, 37)], w=0.5, fill=CREAM, alpha=140)


def pinstripe(c):
    c.rrect([19, 19, G.FW - 19, G.FH - 19], 15, outline=CREAM, w=0.9, alpha=230)


def teardrop(c, x, y, r, fill, alpha=255):
    """A tear: round at the bottom, pointed at the top, centre (x, y) of the round part."""
    c.disc(x, y, r, fill, alpha)
    c.d.polygon(P([(x - r * 0.93, y - r * 0.35), (x, y - r * 2.3), (x + r * 0.93, y - r * 0.35)]), fill=tuple(fill) + (alpha,))


def wordmark(c):
    word = "WEEPZ"
    f = font(FONT_ARCHIVO, 56)
    ws = [c.d.textlength(ch, font=f) for ch in word]
    track = 3.0 * K
    total = sum(ws) + track * (len(word) - 1)
    x = G.FW * K / 2 - total / 2
    y = G.WORD_BASE * K
    # a plum drop shadow, then the lettering with a plum keyline
    sh = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    xx = x
    pos = []
    for ch, w_ in zip(word, ws):
        pos.append((xx, w_))
        sd.text((xx + 2.2 * K, y + 2.6 * K), ch, font=f, fill=(40, 10, 44, 150), anchor="ls", stroke_width=int(1.6 * K))
        xx += w_ + track
    c.im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(K * 1.0)))
    c.refresh()
    for (px_, w_), ch in zip(pos, word):
        c.d.text((px_, y), ch, font=f, fill=PLUM + (255,), anchor="ls", stroke_width=int(2.0 * K))
    for (px_, w_), ch in zip(pos, word):
        c.d.text((px_, y), ch, font=f, fill=CREAM + (255,), anchor="ls")
    # tears dripping off the letters
    rng = np.random.default_rng(11)
    base = G.WORD_BASE
    for i, (px_, w_) in enumerate(pos):
        cx = (px_ + w_ * (0.30 + 0.4 * rng.random())) / K
        ln = 8 + 12 * rng.random() if i % 2 == 0 else 3 + 4 * rng.random()
        c.line([(cx, base - 4), (cx, base + ln)], w=2.2, fill=TEAL)
        c.line([(cx - 0.4, base - 4), (cx - 0.4, base + ln)], w=0.7, fill=SKY, alpha=200)
        teardrop(c, cx, base + ln + 3.4, 3.4, TEAL)
        c.disc(cx - 1.0, base + ln + 2.6, 0.9, (230, 250, 252), 220)
    c.text((G.FW / 2, G.WORD_BASE + 21), "SORROWFUL  CHORUS", 11, PLUM, track=3.2, path=FONT_SEMI)


def scale_ticks(c, u, v, ink, kind):
    r0 = G.KNOB_R + 6.0
    n = {"dots": 9, "drops": 7}.get(kind, 11)
    for i in range(n):
        a = math.radians(-150 + 300 * i / (n - 1))
        end = i in (0, n - 1)
        x, y = u + r0 * math.sin(a), v - r0 * math.cos(a)
        if kind == "dots":
            c.disc(x, y, 1.5 if end else 1.15, ink, 235)
        elif kind == "drops":
            teardrop(c, x, y + 0.6, 1.3 + (0.9 if i / (n - 1) > 0.5 else 0.2) * i / (n - 1) * 2, ink, 235)
        else:
            rr = r0 + (4.4 if end else 2.6 if i == n // 2 else 1.6)
            c.line([(x, y), (u + rr * math.sin(a), v - rr * math.cos(a))], w=1.05 if end else 0.8, fill=ink, alpha=235)


SCALES = {"Mix": ("MIX", "ticks"), "Depth": ("DEPTH", "ticks"), "Rate": ("RATE", "dots"), "Sorrow": ("SORROW", "drops"),
          "Wobble": ("WOBBLE", "dots"), "Spread": ("SPREAD", "ticks"), "Tone": ("TONE", "ticks")}


def knob_scales(c):
    for name, (u, v) in G.KNOBS.items():
        label, kind = SCALES[name]
        ink = PLUM
        scale_ticks(c, u, v, ink, kind)
        c.text((u, v + 42), label, 12.5, ink, path=FONT_ARCHIVO, track=1.2)


def voices_labels(c):
    tx, ty = G.TOGGLE
    c.ring(tx, ty, 15.5, 0.9, PLUM, 200)
    for k, t in enumerate(("2", "4", "6")):
        c.text((tx + 31, ty - 21 + 21 * k), t, 11.5, PLUM, path=FONT_ARCHIVO)
        c.text((tx + 45, ty - 21 + 21 * k), "VOX", 7.5, PLUM, path=FONT_SEMI, track=1.0)
    c.text((tx, ty + 42), "VOICES", 12.5, PLUM, track=1.2)


def plaque(c):
    u, v = G.PLAQUE
    c.rrect([u - 36, v - 26, u + 36, v + 20], 6, fill=PLUM)
    c.rrect([u - 33, v - 23, u + 33, v + 17], 4, outline=CREAM, w=0.6, alpha=210)
    c.text((u, v - 11), "GC-33", 13, CREAM, track=1.6)
    c.line([(u - 26, v + 1), (u + 26, v + 1)], w=0.5, fill=CREAM, alpha=150)
    c.text((u, v + 9), "CRATE-DUG FILTH", 5.2, CREAM, path=FONT_SEMI, track=0.9)


def eye(c, cx, cy, rx, ry, look=0.0):
    c.d.ellipse([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], fill=(250, 248, 244, 255), outline=INK + (255,), width=int(1.6 * K))
    ix = cx + look * rx * 0.25
    c.disc(ix, cy + ry * 0.12, ry * 0.64, TEAL)
    c.ring(ix, cy + ry * 0.12, ry * 0.64, 0.8, INK)
    c.disc(ix, cy + ry * 0.12, ry * 0.30, INK)
    c.disc(ix - ry * 0.22, cy - ry * 0.12, ry * 0.15, (255, 255, 255))
    # the heavy lid, drooping at the outer corner
    c.d.pieslice([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], 180, 360, fill=PURPLE + (255,), outline=INK + (255,), width=int(1.2 * K))
    c.d.rectangle([(cx - rx) * K, (cy - 0.42 * ry) * K, (cx + rx) * K, (cy - ry * 0.40) * K], fill=INK + (255,))
    c.d.pieslice([(cx - rx + 1.2) * K, (cy - ry + 1.0) * K, (cx + rx - 1.2) * K, (cy + ry - 1.0) * K], 180, 360, fill=PURPLE + (255,))
    c.d.rectangle([(cx - rx + 2) * K, (cy - 0.40 * ry) * K, (cx + rx - 2) * K, (cy - 0.20 * ry) * K], fill=(250, 248, 244, 255))
    c.d.arc([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], 0, 180, fill=INK + (255,), width=int(1.6 * K))


def picture(c):
    x0, y0, x1, y1 = G.WINDOW
    # the window ground: light pink with a halftone, a plum frame
    c.rrect([x0, y0, x1, y1], 9, fill=(244, 190, 206))
    mask = Image.new("L", c.im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=9 * K, fill=255)
    dots = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for yy in np.arange(y0 + 3, y1, 5.0):
        for xx in np.arange(x0 + 3 + (int((yy - y0) / 5) % 2) * 2.5, x1, 5.0):
            dd.ellipse([(xx - 0.9) * K, (yy - 0.9) * K, (xx + 0.9) * K, (yy + 0.9) * K], fill=(226, 140, 164, 255))
    dots.putalpha(ImageChops.multiply(dots.getchannel("A"), mask))
    c.im.alpha_composite(dots)
    c.refresh()
    mid = (x0 + x1) / 2
    ey = y0 + 31
    for sx, look in ((-1, 0.6), (1, -0.6)):
        ex = mid + sx * 78
        eye(c, ex, ey, 36, 24, look)
        # tear streams from the eyes down to the water
        for dx, ln in ((-9, 0), (9, 4)):
            tx = ex + dx
            c.line([(tx, ey + 20), (tx + sx * 0.5, y1 - 8)], w=3.6, fill=SKY)
            c.line([(tx - 1.0, ey + 20), (tx - 1.0 + sx * 0.5, y1 - 8)], w=0.9, fill=(236, 252, 255), alpha=220)
    # the third eye and a worried mouth
    eye(c, mid, y0 + 17, 12, 8.5, 0.0)
    c.d.arc([(mid - 22) * K, (y0 + 44) * K, (mid + 22) * K, (y1 + 14) * K], 200, 340, fill=INK + (255,), width=int(2.4 * K))
    # the water at the foot of the window
    for i in range(0, int(x1 - x0), 14):
        c.disc(x0 + 7 + i, y1 - 2.5, 7.5, SKY)
    c.d.rectangle([(x0 + 1) * K, (y1 - 4) * K, (x1 - 1) * K, (y1 - 2.5) * K], fill=SKY + (255,))
    # clip anything that spilled outside the window, then the frame
    c.rrect([x0, y0, x1, y1], 9, outline=PLUM, w=2.6)
    c.rrect([x0 - 3.5, y0 - 3.5, x1 + 3.5, y1 + 3.5], 12, outline=CREAM, w=0.7, alpha=200)


def footswitch_marks(c):
    u, v = G.FS
    c.ring(u, v, 40, 0.9, PLUM, 200)
    lu, lv = G.LED
    c.disc(lu, lv, G.LED_R + 2.6, (24, 10, 28), 255)
    c.ring(lu, lv, G.LED_R + 2.6, 0.7, CREAM, 230)
    c.text((lu - 30, lv), "BYPASS", 9.5, PLUM, track=1.4, anchor="rm", path=FONT_ARCHIVO)
    c.text((lu + 30, lv), "WEEP", 9.5, PLUM, track=1.4, anchor="lm", path=FONT_ARCHIVO)
    c.text((u - 52, v), "ENGAGE", 11, PLUM, track=1.8, anchor="rm", path=FONT_ARCHIVO)
    c.text((u + 52, v), "TAP TO", 8, PLUM, track=1.4, anchor="lm", path=FONT_SEMI)
    c.text((u + 52, v + 10), "WEEP", 8, PLUM, track=1.4, anchor="lm", path=FONT_SEMI)


def paint():
    c = Canvas(ground())
    picture(c)
    wordmark(c)
    knob_scales(c)
    voices_labels(c)
    plaque(c)
    footswitch_marks(c)
    pinstripe(c)
    c.rrect([108, 15, G.FW - 108, 24], 0, fill=PINK)       # the stripe stops for the mark
    banner(c)
    return c.im.convert("RGB")


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))
