#!/usr/bin/env python3
"""Weepz skin (0.2.1, gothic Y2K futurism): the Freakshow wave's shared kit (tools/fs_y2k.py) fed this plugin's SPEC.

PEDAL  the pedal upright on the left (plum translucent plastic, blue chrome rim, three lancet strips), the OUTBOARD window on the
       right (the weeping mask on its CRT). Q-Link columns, top to bottom:
         A  DEPTH, RATE, VOICES (3-way lever), ENGAGE (footswitch)
         B  MIX, SORROW
         C  WOBBLE, TONE
         D  SPREAD, LEVEL                         (outboard window)
BENT   the circuit-bent board (tools/bent_board.py + tools/bent_spec.py), unchanged.

The 0.2.0 skin script is kept in tools/legacy/ for reference.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
"""
import fs_y2k

SPEC = dict(
    product="Weepz",
    params=["Level", "Voices", "Rate", "Depth", "Sorrow", "Wobble", "Spread", "Tone", "Mix",
            "Xtal", "Finger", "Regen", "Leak", "Starve", "Square", "Wiring", "Bend", "Engage"],
    choices={"Voices": ["2", "4", "6"], "Wiring": ["Stock", "Swap", "Flip"]},
    bools=["Bend", "Engage"],
    paint=(62, 14, 70),                 # plum
    accent=(210, 116, 255),             # lilac
    mascot="mask",
    wordmark="Weepz",
    word_w=300,
    tagline="SORROWFUL CHORUS",
    rev="GC-33",
    face=[dict(knobs=["Depth", "Rate"], toggle="Voices", foot="Engage"),
          dict(knobs=["Mix", "Sorrow"]),
          dict(knobs=["Wobble", "Tone"])],
    legends={"Voices": ["2 VOX", "4 VOX", "6 VOX"]},
    labels={"Engage": "ENGAGE"},
    outboard=dict(title="TEARS.EXE",
                  display=dict(kind="art", caption="> CRYING IN 6 VOICES"),
                  columns=[dict(label="STEREO / OUT", items=["Spread", "Level"])]),
    status_l="GC-33 // CRATE-DUG FILTH",
    demo={"Voices": 1, "Engage": 1},
)

if __name__ == "__main__":
    fs_y2k.run(SPEC)
