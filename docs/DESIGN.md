# Weepz design notes

Own design after the concept of a "fabled multi-chorus" (Freakshow Industries' Mouth of Sorrow); no manual, no copied
code or art. Names, skin and program names use none of their names.

| File | Contents |
|---|---|
| `src/weep_engine.h` | The DSP: delay line, 2 / 4 / 6 Hermite voices, LFO, wobble, sorrow sag, tone, bends. |
| `src/weep_params.h` | Parameter order (17, frozen once released). |
| `src/Weepz.cpp` | Parameters, programs, plugin glue. |
| `tests/dsp_test.cpp`, `tests/program_test.cpp` | Engine measurements; every program through the real plugin class. |
| `tools/make_skin.py`, `face_geom.py`, `face_paint.py`, `render_pedal.py`, `tools/chassis/` | The 3D PEDAL skin (0.4.0): geometry, print, Blender bake, checked-in plate and anchors; the live parts and the control deck. |
| `tools/fs_bent.py`, `fs_lab.py`, `fs_art.py` | The BENT page (the mod bay) and the Q-Link map; the shared Freakshow kit. |

Engine notes: per-voice base delay 7 to 15.5 ms; LFO = phasor through a parabolic sine; wobble = held random target,
one-pole smoothed (0.1 s); sorrow = asymmetric slow sag (long rise, 22 % recovery, 1.2 Hz smoothing) up to 30 ms plus
up to 55 % lower tone cutoff. The line is written after the reads, so the read offset is d - 1. Bends use their own
RNG and are only evaluated when Bend is on; a gentle limiter runs only on the bent path.
