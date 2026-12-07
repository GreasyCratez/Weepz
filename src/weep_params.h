// weep_params.h - Weepz parameter order. FROZEN once released: only ever append.
//
// SPDX-License-Identifier: MIT
#pragma once

namespace wpp {

enum P
{
    kLevel,                                   // 0: master level in dB (the host nudges parameter 0 on load: harmless)
    kVoices, kRate, kDepth, kSorrow, kWobble, kSpread, kTone, kMix,   // the face
    // --- BENT page: circuit bends, all inert while Bend is down ---
    kBXtal, kBFinger, kBRegen, kBLeak, kBStarve, kBSquare, kBWiring, kBend,
    kEngage,                                  // 17: footswitch, appended in 0.2.0 (Off = true bypass)
    kBPatch,                                  // 18: BENT re-patch: Norm / Vibe / Bloom (appended after 0.2.0)
    kNumParams
};

}  // namespace wpp
