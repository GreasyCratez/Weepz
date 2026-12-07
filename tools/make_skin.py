#!/usr/bin/env python3
"""Weepz skin (0.3.0, freak lab hardware): the Freakshow wave's shared kit (tools/fs_lab.py + tools/fs_art.py)
and its BENT page kit (tools/fs_bent.py), fed this plugin's SPEC.

PEDAL  the main unit on the left (blush box, pink panel, three weeping eyes in the picture window),
       the side module on the right (the weeping face on its monitor, bar faders, tears with eyes dripping out).
       Q-Link columns, top to bottom:
         A  DEPTH (hero dial), RATE, VOICES (3-way slide switch), ENGAGE (key)
         B  MIX, SORROW
         C  WOBBLE, TONE
         D  SPREAD, LEVEL (side module, bar faders)
BENT   the mod bay (tools/fs_bent.py): the lid off, six bend knobs with label-maker notes, and the patch module.
       Q-Link columns, top to bottom:
         A  XTAL, REGEN, STARVE
         B  FINGER, LEAK, SQUARE
         C  WIRING (3-way slide switch), PATCH (the cable: NORM / VIBE / BLOOM), BEND (the master, bottom right)

Older skin scripts are kept in tools/legacy/ for reference.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--screenshot <png>]
"""
import fs_lab

SPEC = dict(
    product="Weepz",
    params=["Level", "Voices", "Rate", "Depth", "Sorrow", "Wobble", "Spread", "Tone", "Mix",
            "Xtal", "Finger", "Regen", "Leak", "Starve", "Square", "Wiring", "Bend", "Engage", "Patch"],
    choices={"Voices": ["2", "4", "6"], "Wiring": ["Stock", "Swap", "Flip"], "Patch": ["Norm", "Vibe", "Bloom"]},
    bools=["Bend", "Engage"],
    theme=dict(body=(238, 222, 216), bezel=(72, 44, 74), panel=(232, 150, 170), ink_panel=(64, 24, 64), module=(150, 198, 202),
               hood=(52, 36, 58), lcd=(130, 224, 244), streaks=[(110, 214, 255), (255, 130, 180)], lamp=(110, 214, 255),
               icons="drops",
               knobs=[((246, 242, 234), (52, 170, 176)), ((246, 242, 234), (118, 58, 128)), ((246, 242, 234), (52, 170, 176))],
               hero=((246, 242, 234), (118, 58, 128)), crt=(190, 230, 240),
               creature=("eyedrips", [(120, 214, 240), (52, 170, 176)])),
    mascot="mask",
    wordmark="Weepz",
    tagline="SORROWFUL CHORUS",
    bent=dict(
        rev="GC-33",
        cols=[["Xtal", "Regen", "Starve"], ["Finger", "Leak", "Square"]],
        notes={"Xtal": "SLOW THE CLOCK", "Regen": "FEED IT BACK", "Starve": "STARVE IT", "Finger": "LICK THE CAP", "Leak": "LEAKY", "Square": "SQUASH IT"},
        switch=dict(param="Wiring", options=["STOCK", "SWAP", "FLIP"], note="ALL CRYING"),
        patch=dict(param="Patch", options=["NORM", "VIBE", "BLOOM"], jacks=[("DRY", "GND"), ("ENV", "VCA")], note="CUT THE DRY",
                   screens=[
                       dict(chain=["IN", "LINE", "VOICES", "MIX", "OUT"], arcs=[("IN", "MIX", "DRY")], text=["STOCK", "WIRING"]),
                       dict(chain=["IN", "LINE", "VOICES", "MIX", "OUT"], arcs=[("IN", "MIX", "DRY", "cut")], text=["DRY CUT:", "VIBRATO", "ONLY"]),
                       dict(chain=["IN", "LINE", "VOICES", "MIX", "OUT"], arcs=[("IN", "MIX", ""), ("IN", "VOICES", "ENV", "hot")], text=["PLAYING", "DUCKS", "THE WET.", "IT BLOOMS", "IN GAPS"])]),
        bend="Bend", bend_note="MAKE IT CRY", tank="KEEP WET"),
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
    fs_lab.run(SPEC)
