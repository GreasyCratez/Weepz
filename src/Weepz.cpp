// Weepz.cpp - Weepz: a multi-voice chorus that cries, for standalone MPCs (an effect).
//
// SPDX-License-Identifier: MIT
//
// Signal flow: input -> delay line -> 2 / 4 / 6 modulated Hermite reads -> wet low-pass (Tone) -> Mix -> Level.
// Rate / Depth set the LFOs, Sorrow makes the voices sag flat and darkens the wet, Wobble adds smooth random to each
// voice, Spread widens the stereo image. The BENT page (Xtal, Finger, Regen, Leak, Starve, Square, Wiring, Bend)
// holds eight circuit bends that do nothing while Bend is Off. All DSP is in src/weep_engine.h.
//
// Realtime: process() only reads parameters and runs the engine (fixed buffers, no allocation, locks or I/O).
// prepare()/reset() may arrive on another thread, so they only raise a flag; the engine is reset on the audio thread.
// Inspired by Freakshow Industries' Mouth of Sorrow.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "weep_engine.h"
#include "weep_params.h"

#include <atomic>
#include <memory>
#include <string>
#include <vector>

using namespace wpp;

class Weepz : public mpc::Plugin
{
public:
    Weepz() : mpc::Plugin(makeInfo()), engine_(new wep::Engine())
    {
        using namespace mpc;
        addParam(floatParam("level", "Level", -24.0f, 6.0f, 0.0f, " dB", 1));            // 0: master
        addParam(choiceParam("voices", "Voices", { "2", "4", "6" }, 1));
        addParam(floatParam("rate", "Rate", 0.05f, 8.0f, 0.6f, " Hz", 2, 0.5f));
        addParam(floatParam("depth", "Depth", 0.0f, 100.0f, 45.0f, " %", 0));
        addParam(floatParam("sorrow", "Sorrow", 0.0f, 100.0f, 25.0f, " %", 0));
        addParam(floatParam("wobble", "Wobble", 0.0f, 100.0f, 20.0f, " %", 0));
        addParam(floatParam("spread", "Spread", 0.0f, 100.0f, 70.0f, " %", 0));
        addParam(floatParam("tone", "Tone", 0.0f, 100.0f, 70.0f, " %", 0));
        addParam(floatParam("mix", "Mix", 0.0f, 100.0f, 50.0f, " %", 0));
        // BENT (plugin only; all inert while Bend is down)
        addParam(floatParam("b_xtal", "Xtal", 0.0f, 100.0f, 0.0f, " %", 0));     // clock pot: longer, aliased delays
        addParam(floatParam("b_finger", "Finger", 0.0f, 100.0f, 0.0f, " %", 0)); // body contact: rate follows the input
        addParam(floatParam("b_regen", "Regen", 0.0f, 100.0f, 0.0f, " %", 0));   // output back into the input
        addParam(floatParam("b_leak", "Leak", 0.0f, 100.0f, 0.0f, " %", 0));     // leaky caps: dropouts, hiss
        addParam(floatParam("b_starve", "Starve", 0.0f, 100.0f, 0.0f, " %", 0)); // starved rails: the wet saturates
        addParam(floatParam("b_square", "Square", 0.0f, 100.0f, 0.0f, " %", 0)); // LFO driven into its rails
        addParam(choiceParam("b_wiring", "Wiring", { "Stock", "Swap", "Flip" }, 0));
        addParam(boolParam("b_bend", "Bend", false));                            // the master: Off = stock
        addParam(boolParam("engage", "Engage", true));                           // footswitch: Off = true bypass
        addParam(choiceParam("b_patch", "Patch", { "Norm", "Vibe", "Bloom" }, 0)); // re-patch: dry cut / envelope ducks wet
        if (numParams() != kNumParams) mpc::log("Weepz: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
    }
    void reset() override { pendingFs_.store(fs_ > 0 ? fs_ : 48000.0, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double nf = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (nf > 0.0) { fs_ = nf; engine_->prepare((float)fs_); }
        wep::Settings s;
        s.levelDb = get(kLevel);
        s.voices = (int)(get(kVoices) + 0.5f);
        s.rate = get(kRate);
        s.depth = get(kDepth) * 0.01f; s.sorrow = get(kSorrow) * 0.01f; s.wobble = get(kWobble) * 0.01f;
        s.spread = get(kSpread) * 0.01f; s.tone = get(kTone) * 0.01f; s.mix = get(kMix) * 0.01f;
        s.bend = get(kBend) >= 0.5f;
        s.xtal = get(kBXtal) * 0.01f; s.finger = get(kBFinger) * 0.01f; s.regen = get(kBRegen) * 0.01f;
        s.leak = get(kBLeak) * 0.01f; s.starve = get(kBStarve) * 0.01f; s.square = get(kBSquare) * 0.01f;
        s.wiring = (int)(get(kBWiring) + 0.5f);
        s.engage = get(kEngage) >= 0.5f;
        s.bPatch = std::clamp((int)(get(kBPatch) + 0.5f), 0, 2);
        engine_->set(s);
        const int n = ctx.numFrames;
        engine_->process(ctx.inputs[0], ctx.inputs[1], ctx.outputs[0], ctx.outputs[1], n);
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Weepz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('W', 'e', 'e', 'p');   // == "uid" in plugin.json
        i.version = 3020;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        std::vector<float> def((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) def[(size_t)i] = param(i).def;
        struct KV { int p; float v; };
        auto prog = [&](const char* name, std::initializer_list<KV> kv) {
            std::vector<float> v = def;
            for (const KV& x : kv) v[(size_t)x.p] = x.v;
            addProgram(name, v);
        };
        prog("Init", {});
        prog("Matinee", { { kVoices, 1 }, { kRate, 0.5f }, { kDepth, 35 }, { kSorrow, 0 }, { kWobble, 10 }, { kMix, 45 } });
        prog("Curtain Call", { { kVoices, 2 }, { kRate, 0.8f }, { kDepth, 55 }, { kSorrow, 10 }, { kSpread, 100 }, { kMix, 55 } });
        prog("Slow Funeral", { { kVoices, 2 }, { kRate, 0.15f }, { kDepth, 60 }, { kSorrow, 85 }, { kWobble, 30 }, { kTone, 40 }, { kMix, 60 } });
        prog("Rain On Glass", { { kVoices, 1 }, { kRate, 2.5f }, { kDepth, 20 }, { kSorrow, 20 }, { kWobble, 60 }, { kTone, 85 }, { kMix, 40 } });
        prog("Understudy", { { kVoices, 0 }, { kRate, 0.9f }, { kDepth, 40 }, { kSorrow, 0 }, { kWobble, 0 }, { kSpread, 50 }, { kMix, 50 } });
        prog("Choir Of Moths", { { kVoices, 2 }, { kRate, 3.5f }, { kDepth, 25 }, { kSorrow, 30 }, { kWobble, 80 }, { kTone, 60 }, { kMix, 55 } });
        prog("Seasick Sob", { { kVoices, 1 }, { kRate, 0.35f }, { kDepth, 90 }, { kSorrow, 60 }, { kWobble, 45 }, { kMix, 65 } });
        prog("Last Act", { { kVoices, 2 }, { kRate, 0.25f }, { kDepth, 70 }, { kSorrow, 100 }, { kWobble, 50 }, { kTone, 30 }, { kMix, 70 } });
        prog("Greasepaint", { { kVoices, 1 }, { kRate, 1.4f }, { kDepth, 30 }, { kSorrow, 15 }, { kWobble, 20 }, { kTone, 95 }, { kMix, 35 } });
        prog("Bent: Cold Crystal", { { kBend, 1 }, { kBXtal, 55 }, { kBLeak, 25 }, { kDepth, 50 }, { kSorrow, 40 } });
        prog("Bent: Howling Mask", { { kBend, 1 }, { kBRegen, 55 }, { kBSquare, 40 }, { kRate, 0.4f }, { kMix, 60 } });
        prog("Bent: Starved Tears", { { kBend, 1 }, { kBStarve, 60 }, { kBFinger, 50 }, { kBWiring, 1 }, { kSorrow, 70 } });
        prog("Bent: Hollow Vibrato", { { kBend, 1 }, { kBPatch, 1 }, { kRate, 4.5f }, { kDepth, 35 }, { kSorrow, 10 }, { kWobble, 15 }, { kLevel, 2 } });
    }

    std::unique_ptr<wep::Engine> engine_;
    std::atomic<double> pendingFs_{ 48000.0 };
    double fs_ = 0.0;
};

GC_PLUGIN_ENTRY(Weepz)
