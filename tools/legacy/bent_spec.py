"""bent_spec.py - Weepz's BENT page: the multi-chorus board after a circuit bender got to it (drawn by tools/bent_board.py,
the family's shared board; this file only says what is on Weepz's board).

The board is an analog multi-voice chorus: the bucket-brigade line (U1) on its clock driver (U2) and crystal (Y1), a six-phase
triangle LFO (U3) with its timing cap (C5), the output mixer (U4), a leaky electrolytic (C3) and two trimmers. The bends:
  XTAL    a pot hot-glued beside the crystal            -> the clock runs slow: longer delays, aliasing grit
  REGEN   a bodge wire from the mixer back to the BBD   -> feedback: flanger ring, then a howl
  STARVE  a trimmer on the supply rail                  -> starved rails: the wet saturates, harder on one half
  FINGER  two body contacts on the LFO timing cap       -> the rate follows the input level, mains hum gets in
  LEAK    a leaky electrolytic on the bias line         -> voices drop out for a moment, hiss
  SQUARE  the LFO op-amp's gain cranked into the rails  -> the sine squares off
  WIRING  three jumper positions above the switch       -> Stock / Swap (left <-> right) / Flip (polarity)
  BEND    the toggle that switches all of it in (down = the stock chorus)
Plum solder mask, a weeping theatre mask in the copper, REV GC-33.

The plum mask, the mask mascot and the two-column layout are registered here so bent_board.py stays identical to
MoodRing's master. Q-Links in COLUMNS (house direction):
  left column  (Q-Link bank 1)   Xtal, Regen, Starve, Finger
  right column (Q-Link bank 2)   Leak, Square, Wiring, BEND (last, bottom right)
"""

import math

import bent_board as bb

bb.MASKS.setdefault("plum", dict(sub=(44, 10, 38), pour=(104, 32, 88), hi=(128, 44, 106), hi2=(160, 76, 134),
                                 hatch=(152, 70, 128), panel=(30, 6, 26), line=(240, 206, 230), dim=(230, 190, 218),
                                 edge=(32, 4, 26), bevel=(140, 52, 114)))

_mascot_mask = bb.mascot_mask


def _weeping_mask(kind, x, y, s=1.0):
    """A weeping theatre mask: an oval face with slanted eyes and a frown cut out, and one tear (gold line)."""
    if kind != "weeping mask":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    d.ellipse(bb.pts([T(10, 0), T(190, 230)]), fill=255)                                  # the face
    for sx in (-1, 1):                                                                      # sad slanted eyes (cut out)
        cx = 100 + sx * 40
        d.polygon(bb.pts([T(cx - sx * 26, 74), T(cx + sx * 28, 92), T(cx + sx * 14, 112), T(cx - sx * 24, 98)]), fill=0)
    d.arc(bb.pts([T(58, 150), T(142, 210)]), 200, 340, fill=0, width=bb.PW(11 * s))        # the frown
    extras.append((bb.bezier(T(138, 108), T(150, 140), T(146, 164), T(138, 176), 24), 3.0))   # the tear's track
    dots.append((T(138, 182)[0], T(138, 182)[1], 8 * s))
    return m, extras, dots


bb.mascot_mask = _weeping_mask

# ---- the two-column layout (registered into the shared board at import) ----
COL_X = (40, 962)
ROW_Y = (44, 186, 328, 470)


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts ----
Y1 = (450, 110)          # crystal (XTAL)
U1 = (640, 118)          # the bucket brigade
U2 = (862, 118)          # clock driver
U3 = (560, 372)          # six-phase LFO
BC = ((452, 334), (506, 334))   # body contacts on the timing cap (FINGER)
U4 = (800, 420)          # output mixer (REGEN taps its output)
VR2 = (590, 480)         # rail trimmer (STARVE)
C3 = (900, 250)          # leaky electrolytic (LEAK)
VR1 = (900, 340)         # LFO gain trimmer (SQUARE)


def parts(d, lyr):
    _ = lyr
    bb.crystal(d, Y1[0], Y1[1], "3.579")
    bb.silk_text(d, (Y1[0] - 30, Y1[1] - 36), "Y1  CLOCK", 13)
    bb.dip(d, U1[0], U1[1], 28, 200, 56, ["BBD 6 x 1024", "CHORUS LINE"], print_size=14)
    bb.silk_text(d, (U1[0] - 98, U1[1] - 72), "U1  IN  OUT1-6", 13)
    bb.dip(d, U2[0], U2[1], 16, 120, 50, ["CLOCK", "DRIVER"], print_size=14)
    bb.silk_text(d, (U2[0] - 58, U2[1] + 42), "U2  PHI1 PHI2", 13)
    bb.dip(d, U3[0], U3[1], 16, 130, 52, ["LFO", "6 PHASE"], print_size=14)
    bb.silk_text(d, (U3[0] - 20, U3[1] + 44), "U3  TRI x6", 13)
    for x, y in BC:
        bb.body_contact(d, x, y)
    bb.electrolytic(d, 444, 408, 15, "C5 1u")
    bb.silk_text(d, (410, 448), "C5 TIMING", 13)
    bb.dip(d, U4[0], U4[1], 16, 120, 50, ["MIXER", "6 > 2"], print_size=14)
    bb.silk_text(d, (U4[0] - 58, U4[1] + 42), "U4  OUT L R", 13)
    bb.trimpot(d, VR2[0], VR2[1], 26, 30)
    bb.silk_text(d, (VR2[0] - 30, VR2[1] - 38), "VR2 RAIL", 13)
    bb.electrolytic(d, C3[0], C3[1], 16, "C3 10u")
    bb.silk_text(d, (C3[0] - 24, C3[1] - 40), "BIAS", 13)
    bb.trimpot(d, VR1[0], VR1[1], 26, 50)
    bb.silk_text(d, (VR1[0] - 30, VR1[1] - 38), "VR1 GAIN", 13)
    bb.film_box(d, 700, 232, 46, 20, "100n")
    bb.resistor(d, 640, 716, 300)
    bb.silk_text(d, (660, 312), "R7", 13)


SPEC = dict(
    mask="plum",
    title="WEEPZ",
    rev="REV GC-33",
    mascot=("weeping mask", 372, 196, 0.55),
    seed=33,
    top=[
        dict(kind="knob", param="Xtal", name="Xtal", pad_dx=LPAD, to=(Y1[0] - 30, Y1[1]),
             path=bb.route_hv(lpad(0), (Y1[0] - 30, Y1[1]))),
        dict(kind="knob", param="Regen", name="Regen", pad_dx=LPAD, to=(U4[0] - 60, U4[1] + 14),
             path=[lpad(1), (372, lpad(1)[1]), (388, lpad(1)[1] - 16), (388, 300), (404, 284), (U4[0] - 90, 284),
                   (U4[0] - 74, 300), (U4[0] - 74, U4[1] + 14), (U4[0] - 60, U4[1] + 14)]),
        dict(kind="knob", param="Starve", name="Starve", pad_dx=LPAD, to=(VR2[0] - 13, VR2[1]),
             path=bb.route_hv(lpad(2), (VR2[0] - 13, VR2[1]))),
        dict(kind="knob", param="Finger", name="Finger", pad_dx=LPAD, to=BC[0],
             path=[lpad(3), (372, lpad(3)[1]), (388, lpad(3)[1] - 16), (388, 334), (BC[0][0], 334)]),
    ],
    bottom=[
        dict(kind="knob", param="Leak", name="Leak", pad_dx=RPAD, to=(C3[0] + 16, C3[1]),
             path=bb.route_hv(rpad(0), (C3[0] + 16, C3[1]))),
        dict(kind="knob", param="Square", name="Square", pad_dx=RPAD, to=(VR1[0] + 13, VR1[1]),
             path=bb.route_hv(rpad(1), (VR1[0] + 13, VR1[1]))),
        dict(kind="seg", param="Wiring", name="Wiring", options=["STOCK", "SWAP", "FLIP"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(Y1[0] + 40, Y1[1]), (U2[0] - 70, Y1[1]), (U2[0] - 70, U2[1])],                 # crystal -> clock driver
        [(U2[0] - 60, U2[1] + 8), (U1[0] + 102, U1[1] + 8)],                             # clock -> BBD
        [(U1[0] - 102, U1[1] + 18), (U1[0] - 130, U1[1] + 18), (U1[0] - 130, 250), (U3[0], 250), (U3[0], U3[1] - 30)],
        [(U1[0] + 20, U1[1] + 38), (U1[0] + 20, 270), (U4[0], 270), (U4[0], U4[1] - 30)],
    ],
    parts=parts,
    tape=[(700, 540, 58, 15, 28, 5), (520, 250, 46, 13, -20, 6)],
    wires=[
        ((U4[0] - 60, U4[1] - 22), (U4[0] - 120, 250), (U1[0] - 70, 200), (U1[0] - 60, U1[1] - 24), (240, 200, 40)),   # REGEN
        ((VR1[0] - 12, VR1[1] + 8), (850, 380), (800, 300), (U3[0] + 60, U3[1] - 20), (60, 160, 236)),                 # VR1 -> U3
    ],
    leads=[],
    glue=[(Y1[0] + 6, Y1[1] + 30, 16, 11)],
    kapton=[(U2[0] - 20, U2[1] - 40, 40, 16, -12, 21)],
    sticker=(760, 528),
    notes=[
        (350, 160, "slow the clock", 19, -3),
        (540, 296, "lick the cap", 19, 3),
        (520, 500, "starve it", 19, 4),
        (800, 470, "feed it back", 19, -3),
        (826, 214, "leaky", 18, 4),
        (690, 346, "squash it", 18, -3),
        (640, 190, "6 voices, all crying", 17, 2),
    ],
    arrows=[[(844, 470), (900, 440), (946, 410)], [(918, 600), (938, 598), (954, 586)]],
    skulls=[(700, 390, 10)],
    stars=[(360, 300), (940, 520)],
    tag=(400, 452),
    legend=(360, 524),
)

PRODUCT = "Weepz"
DEMO = {"Xtal": (0.3, "30 %"), "Regen": (0.2, "20 %"), "Starve": (0.0, "Off"), "Finger": (0.4, "40 %"),
        "Leak": (0.35, "35 %"), "Square": (0.25, "25 %"), "Wiring": (1, ""), "Bend": (1, "")}
