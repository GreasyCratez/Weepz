#!/usr/bin/env python3
"""Weepz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

Look: an upright graphite stompbox (bone print, red accent, smooth black knobs with a red arc, chrome footswitch + LED)
with the weeping mask as its logo, and an outboard panel beside it. No textures.

Two tabs:
  WEEPZ  three cards, each one Q-Link column of four read top to bottom (knobs, then the switch):
           MOVEMENT  Mix, Rate, Depth, Voices (2 / 4 / 6 buttons)
           MOOD      Sorrow, Wobble, Spread, Tone
           OUT       Level
  BENT   the circuit-bent chorus board (tools/bent_board.py, shared; tools/bent_spec.py). Two Q-Link columns.

One layout table drives both the TUI.json and the preview renders.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
"""
import argparse
import json
import math
import os
import shutil
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402
import bent_spec   # noqa: E402  (registers Weepz's plum mask, the weeping mask mascot and the two-column layout)

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

PARAMS = ["Level", "Voices", "Rate", "Depth", "Sorrow", "Wobble", "Spread", "Tone", "Mix",
          "Xtal", "Finger", "Regen", "Leak", "Starve", "Square", "Wiring", "Bend", "Engage"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Voices": ["2", "4", "6"], "Wiring": ["Stock", "Swap", "Flip"]}
BOOLS = ["Bend", "Engage"]


def H(name):
    return "Parameter %d" % P[name]


GRAPHITE_TOP, GRAPHITE_BOT = (34, 35, 39), (18, 19, 22)
CARD = (40, 41, 46)
CARD_LINE = (74, 75, 82)
BONE = (238, 236, 230)
BONE_DIM = (150, 148, 144)
RED = (226, 38, 43)
W, HT = 1280, 628
SS = 4
KNOB = 84
PILL_DY, VAL_H = 6, 22
LABEL_DY = 54                    # printed name centre above the knob centre


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def text_width(text, fnt, track):
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    return sum(tmp.textlength(ch, font=fnt) for ch in text) + track * (len(text) - 1)


def rotated_text(text, fnt, fill, track=1.5, pad=4):
    """Text rotated 90 degrees counter-clockwise (reads bottom to top), as an RGBA image."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    im = Image.new("RGB", (size, size))
    px = im.load()
    cx, cy = centre[0] * size, centre[1] * size
    r = size / 2
    for y in range(size):
        for x in range(size):
            t = min(1.0, math.hypot(x - cx, y - cy) / r) ** power
            px[x, y] = mix(inner, outer, t)
    return im


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    im = Image.new("RGB", (w, h))
    px = im.load()
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    lo, hi = min(proj), max(proj)
    for y in range(h):
        for x in range(w):
            px[x, y] = mix(c1, c2, (x * dx + y * dy - lo) / (hi - lo))
    return im


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------

FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a



def knob_cell_def(strip, size, vcol, pill_dy, pw):
    """Knob + value readout. The cell is the knob plus a strip below it (the printed name is in the background)."""
    w = max(size + 40, 120)
    h = size + pill_dy + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcol), 21.0), "%d %d %d %d" % ((w - pw) // 2, size + pill_dy - 1, pw, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000"), w, h


def lever_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (size, size),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


cell_defs_size = {}



# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------

FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a



def knob_cell_def(strip, size, vcol, pill_dy, pw):
    """Knob + value readout. The cell is the knob plus a strip below it (the printed name is in the background)."""
    w = max(size + 40, 120)
    h = size + pill_dy + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcol), 21.0), "%d %d %d %d" % ((w - pw) // 2, size + pill_dy - 1, pw, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000"), w, h



# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127, sweep=300.0):
    """Smooth black knob inside a red arc that fills as the knob turns."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.17, big * 0.20, big * 0.87, big * 0.90], fill=(0, 0, 0, 170))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    body_r = big * 0.31
    body = radial(big, (74, 75, 82), (16, 16, 19), centre=(0.40, 0.34), power=0.9)
    base.paste(body, (0, 0), circle_mask(big, body_r, c, c))
    d = ImageDraw.Draw(base)
    d.ellipse([c - body_r, c - body_r, c + body_r, c + body_r], outline=(8, 8, 10, 255), width=int(SS * 1.5))
    d.ellipse([c - body_r * 0.72, c - body_r * 0.72, c + body_r * 0.72, c + body_r * 0.72], outline=(255, 255, 255, 22), width=SS)
    arc_r = big * 0.43
    box = [c - arc_r, c - arc_r, c + arc_r, c + arc_r]
    a0 = -90 - sweep / 2
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        dd.arc(box, a0, a0 + sweep, fill=(70, 71, 78, 255), width=int(SS * 3))
        if v > 0.004:
            dd.arc(box, a0, a0 + sweep * v, fill=rgba(RED), width=int(SS * 3))
        ang = math.radians(a0 + sweep * v)
        p0 = (c + math.cos(ang) * body_r * 0.30, c + math.sin(ang) * body_r * 0.30)
        p1 = (c + math.cos(ang) * body_r * 0.86, c + math.sin(ang) * body_r * 0.86)
        dd.line([p0, p1], fill=rgba(BONE), width=int(SS * 3))
        for p in (p0, p1):
            dd.ellipse([p[0] - SS * 1.5, p[1] - SS * 1.5, p[0] + SS * 1.5, p[1] + SS * 1.5], fill=rgba(BONE))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def voice_button(text, on, w, h):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    if on:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=10 * SS, fill=rgba(RED))
        col = rgba(BONE)
    else:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=10 * SS, fill=(14, 14, 17, 255), outline=rgba(CARD_LINE), width=int(SS * 1.6))
        col = rgba(BONE_DIM)
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, 22 * SS), col, track=SS)
    return downsample(big, w, h)


def mask_icon(size, col=BONE, tear=RED):
    """The weeping theatre mask: an oval face, sad slanted eyes, a downturned mouth, one red tear."""
    big = size * SS
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = big / 100.0
    d.ellipse([14 * s, 6 * s, 86 * s, 94 * s], outline=rgba(col), width=int(4 * s))
    for sx in (1, -1):                                       # eyes: slanted down toward the outside
        cx = 50 + sx * 17
        d.line([(cx - sx * 9) * s if False else (50 + sx * 7) * s, 38 * s, (50 + sx * 26) * s, 46 * s], fill=rgba(col), width=int(4 * s))
        d.arc([(cx - 8) * s, 40 * s, (cx + 8) * s, 56 * s], 20, 160, fill=rgba(col), width=int(3 * s))
    d.arc([32 * s, 66 * s, 68 * s, 90 * s], 200, 340, fill=rgba(col), width=int(4 * s))     # frown
    tx, ty = 61 * s, 58 * s
    d.polygon([(tx, ty - 8 * s), (tx - 5 * s, ty + 2 * s), (tx + 5 * s, ty + 2 * s)], fill=rgba(tear))
    d.ellipse([tx - 5 * s, ty - 3 * s, tx + 5 * s, ty + 7 * s], fill=rgba(tear))
    return downsample(im, size, size)


def chrome(big, r, cx, cy, light=(245, 245, 248), dark=(120, 118, 124)):
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    g = linear(big, big, light, dark, 60)
    layer.paste(g, (0, 0), circle_mask(big, r, cx, cy))
    return layer


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def toggle_strip(size, positions):
    """Mini bat toggle seen from above. positions: list of lever directions per frame: -1 left, 0 centre, 1 right."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(hex_points(c + SS * 2, c + SS * 4, big * 0.34, 30), fill=(0, 0, 0, 150))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    nut = linear(big, big, (232, 232, 236), (122, 120, 128), 50)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hex_points(c, c, big * 0.34, 30), fill=255)
    base.paste(nut, (0, 0), m)
    d = ImageDraw.Draw(base)
    d.polygon(hex_points(c, c, big * 0.34, 30), outline=(90, 88, 96, 255), width=SS)
    base = Image.alpha_composite(base, chrome(big, big * 0.21, c, c, (210, 210, 216), (90, 88, 96)))
    d = ImageDraw.Draw(base)
    d.ellipse([c - big * 0.13, c - big * 0.13, c + big * 0.13, c + big * 0.13], fill=(40, 36, 44, 255))
    strip = Image.new("RGBA", (size, size * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        im = base.copy()
        dd = ImageDraw.Draw(im)
        tip = (c + pos * big * 0.30, c)
        if pos:
            for k in range(14, 0, -1):
                t = k / 14
                w_ = big * (0.075 + 0.04 * (1 - t))
                px_ = c + (tip[0] - c) * t
                col = mix((250, 250, 252), (130, 128, 136), 0.25 + 0.5 * (1 - t))
                dd.ellipse([px_ - w_, c - w_, px_ + w_, c + w_], fill=rgba(col))
            dd.ellipse([tip[0] - big * 0.10, tip[1] - big * 0.10, tip[0] + big * 0.10, tip[1] + big * 0.10], fill=(236, 236, 240, 255),
                       outline=(110, 108, 116, 255), width=SS)
            dd.ellipse([tip[0] - big * 0.05, tip[1] - big * 0.07, tip[0] + big * 0.02, tip[1] - big * 0.01], fill=(255, 255, 255, 200))
        else:
            im = Image.alpha_composite(im, chrome(big, big * 0.12, c, c, (255, 255, 255), (130, 128, 136)))
            dd = ImageDraw.Draw(im)
            dd.ellipse([c - big * 0.12, c - big * 0.12, c + big * 0.12, c + big * 0.12], outline=(100, 98, 106, 255), width=SS)
            dd.ellipse([c - big * 0.06, c - big * 0.08, c + big * 0.01, c - big * 0.02], fill=(255, 255, 255, 220))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def stomp(size, pressed=False):
    """3PDT footswitch from above: dark hex nut, chrome ring, domed chrome cap."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.04, big * 0.08, big * 0.98, big * 1.0], fill=(0, 0, 0, 170))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.03, big * 0.03, big * 0.97, big * 0.97], fill=(28, 26, 30, 255))
    im = Image.alpha_composite(im, chrome(big, big * 0.40, c, c, (238, 238, 242), (96, 94, 102)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.40, c - big * 0.40, c + big * 0.40, c + big * 0.40], outline=(70, 68, 76, 255), width=SS)
    capr = big * (0.27 if not pressed else 0.255)
    im = Image.alpha_composite(im, chrome(big, capr, c, c + (SS * 2 if pressed else 0), (252, 252, 254), (140, 138, 146)))
    d = ImageDraw.Draw(im)
    for k, a in enumerate((0.22, 0.16)):
        d.ellipse([c - big * a, c - big * a, c + big * a, c + big * a], outline=(150, 148, 156, 160 - 40 * k), width=SS)
    d.ellipse([c - big * 0.15, c - big * 0.20, c - big * 0.02, c - big * 0.10], fill=(255, 255, 255, 170))
    return downsample(im, size, size)


def led_strip(size, colours):
    """LED: chrome bezel and a lens per frame (None = dark)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if col:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], fill=rgba(col, 150))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
        im = Image.alpha_composite(im, chrome(big, big * 0.27, c, c, (240, 240, 244), (100, 98, 106)))
        d = ImageDraw.Draw(im)
        lens = col if col else (60, 44, 50)
        d.ellipse([c - big * 0.17, c - big * 0.17, c + big * 0.17, c + big * 0.17], fill=rgba(lens))
        if col:
            d.ellipse([c - big * 0.09, c - big * 0.09, c + big * 0.09, c + big * 0.09], fill=rgba(mix(col, (255, 255, 255), 0.6)))
        d.ellipse([c - big * 0.10, c - big * 0.13, c - big * 0.01, c - big * 0.06], fill=(255, 255, 255, 150))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip



# ------------------------------------------------------------------------------------------------------------------
# Layout: an upright pedal (three strips) and an outboard column, all on one screen
# ------------------------------------------------------------------------------------------------------------------
RED_LED = (255, 70, 60)
POINTER = BONE
STRIP = 156
PED_X, PED_Y, PED_W, PED_H = 296, 22, 468, 598
OUT_X, OUT_W = 794, 190
PCX = [PED_X + STRIP // 2 + STRIP * c for c in range(3)]
OUTCX = OUT_X + OUT_W // 2
K1, K2 = 100, 252
TOG_CY, TOG = 396, 66
FOOT_CY, FOOT = 534, 84
LED_CY = 462
LEG_W, LEG_H = 48, 26
GAP = 8
COLS = [["Mix", "Rate", "Voices"], ["Depth", "Sorrow"], ["Wobble", "Level", "Engage"], ["Spread", "Tone"]]
KNOB_POS = {"Mix": (0, K1), "Rate": (0, K2), "Depth": (1, K1), "Sorrow": (1, K2), "Wobble": (2, K1), "Level": (2, K2)}


def face_widgets():
    wg = []
    for p, (c, cy) in KNOB_POS.items():
        wg.append(dict(kind="knob", param=p, cx=PCX[c], cy=cy, size=KNOB, strip="knob_face.png", pill=PILL_DY, pw=104, vcol=BONE))
    for p, cy in (("Spread", K1), ("Tone", K2)):
        wg.append(dict(kind="knob", param=p, cx=OUTCX, cy=cy, size=KNOB, strip="knob_face.png", pill=PILL_DY, pw=104, vcol=BONE))
    wg.append(dict(kind="lever", param="Voices", cx=PCX[0], cy=TOG_CY, size=TOG, strip="tog3_lcr.png", frames=3))
    for k, t in enumerate(("2", "4", "6")):
        wg.append(dict(kind="legend", param="Voices", idx=k, n=3, x=PCX[0] - LEG_W * 3 // 2 + k * LEG_W, y=TOG_CY + 36, w=LEG_W,
                       h=LEG_H, img="vc_%d" % k, text=t))
    wg.append(dict(kind="led", param="Engage", cx=PCX[2], cy=LED_CY, size=30, strip="led_red.png", frames=2))
    wg.append(dict(kind="stomp", param="Engage", cx=PCX[2], cy=FOOT_CY, size=FOOT))
    return wg


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        cw = max(wd["size"] + 40, 120)
        return wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, wd["size"] + wd["pill"] + VAL_H
    if k in ("lever", "stomp", "led"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def face_qrects():
    out = []
    for names in COLS:
        boxes = [widget_box(wd) for wd in face_widgets() if wd["param"] in names]
        l = min(b[0] for b in boxes) - GAP
        t = min(b[1] for b in boxes) - GAP
        r = max(b[0] + b[2] for b in boxes) + GAP
        btm = max(b[1] + b[3] for b in boxes) + GAP
        out.append("%d %d %d %d" % (l, t, r - l, btm - t))
    return out


def screw(d, x, y, r=7):
    d.ellipse([x - r, y - r, x + r, y + r], fill=(150, 150, 156, 255), outline=(60, 60, 66, 255), width=1)
    d.line([x - r + 2, y + 2, x + r - 2, y - 2], fill=(50, 50, 56, 255), width=2)


def jack(im, x, y):
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x - 15, y - 14, x + 15, y + 10], radius=5, fill=(34, 34, 38, 255), outline=(10, 10, 12, 255))
    d.ellipse([x - 11, y - 18, x + 11, y + 4], fill=(180, 180, 188, 255), outline=(70, 70, 76, 255), width=2)
    d.ellipse([x - 5, y - 12, x + 5, y - 2], fill=(20, 20, 24, 255))


def draw_face():
    im = linear(W, HT, (30, 31, 35), (14, 15, 17), 90).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    nf = font(FONT_SEMI, 16)
    # jacks on the top edge: IN, 9V, OUT
    for x in (PED_X + 90, PED_X + PED_W // 2, PED_X + PED_W - 90):
        jack(im, x, PED_Y + 2)
    # the enclosure: die-cast graphite, a soft top light, a thin bone edge
    box = [PED_X, PED_Y, PED_X + PED_W, PED_Y + PED_H]
    shadow = Image.new("RGBA", (W, HT), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([b + (6 if i > 1 else -0) for i, b in enumerate(box)], radius=36, fill=(0, 0, 0, 150))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))
    body = linear(PED_W, PED_H, (58, 59, 65), (26, 27, 31), 90).convert("RGBA")
    msk = Image.new("L", (PED_W, PED_H), 0)
    ImageDraw.Draw(msk).rounded_rectangle([0, 0, PED_W - 1, PED_H - 1], radius=36, fill=255)
    im.paste(body, (PED_X, PED_Y), msk)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle(box, radius=36, outline=(10, 10, 12, 255), width=3)
    d.rounded_rectangle([PED_X + 5, PED_Y + 5, PED_X + PED_W - 5, PED_Y + PED_H - 5], radius=32, outline=(255, 255, 255, 26), width=1)
    for sx in (PED_X + 22, PED_X + PED_W - 22):
        for sy in (PED_Y + 22, PED_Y + PED_H - 22):
            screw(d, sx, sy)
    # the outboard panel
    ox, oy, ow = OUT_X, PED_Y + 70, OUT_W
    bx = face_qrects()[3].split()
    d.rounded_rectangle([ox, int(bx[1]) - 30, ox + ow, int(bx[1]) + int(bx[3]) + 24], radius=16, fill=rgba(CARD), outline=rgba(CARD_LINE), width=1)
    tracked(d, (OUTCX, int(bx[1]) - 22), "OUTBOARD", font(FONT_SEMI, 13), rgba(RED), track=4)
    # printed labels, value pills
    for wd in face_widgets():
        if wd["kind"] == "knob":
            tracked(d, (wd["cx"], wd["cy"] - KNOB // 2 - 10), wd["param"].upper(), nf, rgba(BONE), track=2.5)
            pill = Image.new("RGBA", (wd["pw"] * SS, VAL_H * SS), (0, 0, 0, 0))
            ImageDraw.Draw(pill).rounded_rectangle([0, 0, wd["pw"] * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=(0, 0, 0, 120))
            im.alpha_composite(downsample(pill, wd["pw"], VAL_H), (wd["cx"] - wd["pw"] // 2, wd["cy"] + KNOB // 2 + PILL_DY))
    tracked(d, (PCX[0], TOG_CY - TOG // 2 - 8), "VOICES", nf, rgba(BONE), track=2.5)
    tracked(d, (PCX[2], FOOT_CY + FOOT // 2 + 14), "ENGAGE", nf, rgba(BONE), track=2.5)
    # the logo: the weeping mask, the name, the tag
    cx = PCX[1] - 4
    im.alpha_composite(mask_icon(96), (cx - 48, 340))
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (cx, 462), "WEEPZ", font(FONT_SEMI, 40), rgba(BONE), track=7)
    d.rectangle([cx - 90, 488, cx + 90, 490], fill=rgba(RED))
    tracked(d, (cx, 504), "MULTI-CHORUS", font(FONT_MED, 15), rgba(BONE_DIM), track=4)
    tracked(d, (PCX[0] - 6, 580), "CRATE-DUG FILTH • MADE FOR MPC", font(FONT_MED, 12), rgba(BONE_DIM), track=2, anchor="lm")
    return im


FONT_NAME = "Titillium Web"


def lever_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (size, size),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


def voice_legend(text, on, w, h):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    if on:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=(h // 2 - 1) * SS, fill=rgba(RED))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, 17 * SS), rgba(BONE if on else BONE_DIM), track=SS)
    return downsample(big, w, h)


def build_tui(widgets, cell_defs, cell_sizes):
    defs = list(cell_defs.items())
    bgc = "ff121316"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        remap = [("Data", H(p))]
        if k == "knob":
            name = "knob_%d" % wd["size"]
            cw, chh = cell_sizes[name]
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
        elif k == "lever":
            s = wd["size"]
            ch.append(entry(p + " lever", "lever_tog", obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "Yes", "Hide", "Always", remap=remap))
        elif k == "legend":
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "stomp":
            s = wd["size"]
            ch.append(entry(p, "Button", button_data("stomp_on.png", "stomp_off.png", 1, 1),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always",
                            remap=remap))
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, bgc, bg_image="bg_face.png")),
                ("qlinkBoundsData", face_qrects()))]
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = [obj(("key", H(n)), ("value", list(c))) for n, c in CHOICES.items()]
    replacements += [obj(("key", H(n)), ("value", ["Off", "On"])) for n in BOOLS]
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def build_qlinks():
    def qmap_cols(cols):
        m = {}
        for c, params in enumerate(cols):
            for r, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap_cols([["Mix", "Rate", "Voices", "Engage"], ["Depth", "Sorrow", "Wobble", "Level"], ["Spread", "Tone", "Regen", "Bend"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


DEMO = {"Level": 0.8, "Voices": 1, "Rate": 0.26, "Depth": 0.45, "Sorrow": 0.25, "Wobble": 0.2, "Spread": 0.7, "Tone": 0.7, "Mix": 0.5,
        "Engage": 1}
DEMO_TEXT = {"Level": "0.0 dB", "Rate": "0.60 Hz", "Depth": "45 %", "Sorrow": "25 %", "Wobble": "20 %", "Spread": "70 %",
             "Tone": "70 %", "Mix": "50 %"}


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrect=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            im.alpha_composite(frame(assets[wd["strip"]], int(round(DEMO[p] * 126)), 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["cx"], wd["cy"] + s // 2 + wd["pill"] + VAL_H / 2), DEMO_TEXT[p], vf, rgba(wd["vcol"]), track=0.5)
        elif k == "lever":
            s = wd["size"]
            im.alpha_composite(frame(assets[wd["strip"]], DEMO[p], wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "legend":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if DEMO[p] == wd["idx"] else "_off.png")], (wd["x"], wd["y"]))
        elif k == "stomp":
            s = wd["size"]
            im.alpha_composite(assets["stomp_on.png" if DEMO[p] else "stomp_off.png"], (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "led":
            s = wd["size"]
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO[p]), wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
    if qrect:
        x, y, w, h = map(int, qrect.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    a = ap.parse_args()
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB))
    save("tog3_lcr.png", toggle_strip(TOG, [-1, 0, 1]))
    save("stomp_off.png", stomp(FOOT))
    save("stomp_on.png", stomp(FOOT, pressed=True))
    save("led_red.png", led_strip(30, [None, RED_LED]))
    for wd in face_widgets():
        if wd["kind"] == "legend":
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"), voice_legend(wd["text"], on, wd["w"], wd["h"]))
    bg_face = draw_face()
    bg_face.convert("RGB").save(os.path.join(a.out, "bg_face.png"), optimize=True)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs, cell_sizes = {}, {}
    cd, cw, chh = knob_cell_def("knob_face.png", KNOB, BONE, PILL_DY, 104)
    cell_defs["knob_%d" % KNOB] = cd
    cell_sizes["knob_%d" % KNOB] = (cw, chh)
    cell_defs["lever_tog"] = lever_def("tog3_lcr.png", TOG, 3)
    tui = build_tui(face_widgets(), cell_defs, cell_sizes)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for f in os.listdir(a.preview):
            if f.startswith("Weepz - FACE"):
                os.remove(os.path.join(a.preview, f))
        render_preview(bg_face, face_widgets(), assets, face_qrects()[0]).convert("RGB").save(os.path.join(a.preview, "Weepz - PEDAL.png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Weepz - BENT.png"))
        sheet = Image.new("RGB", (W, HT))
        for k, qr in enumerate(face_qrects()):
            sheet.paste(render_preview(bg_face, face_widgets(), assets, qr).convert("RGB").resize((W // 2, HT // 2)),
                        ((k % 2) * W // 2, (k // 2) * HT // 2))
        sheet.save(os.path.join(a.preview, "qlink-columns.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
