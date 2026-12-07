// weep_engine.h - Weepz DSP: a multi-voice chorus that cries. No plugin framework in here (shared with the tests).
//
// SPDX-License-Identifier: MIT
//
// Signal flow (per channel, left and right run the same circuit):
//
//   in --+--> [delay line, 16384 samples] --> 2 / 4 / 6 Hermite reads --+--> wet LP (TONE) --> mix --> level --> out
//        |                                                              |
//        +-------------------------------------- dry ---------------------+
//
// Each voice reads the line at  base + depth * LFO + wobble + sorrow * sag  (all in samples):
//   LFO     a phasor through a parabolic sine (no sin() per sample); every voice has its own rate ratio and phase,
//           and the right channel's phase runs SPREAD * half a cycle ahead.
//   WOBBLE  smooth random (a held random target, one-pole smoothed) that bends each voice's LFO speed and nudges
//           its delay, so the voices never lock into a pattern.
//   SORROW  each voice's delay sags slowly (a long rise, a short recovery, smoothed): the voice droops flat for
//           seconds, then catches up. The wet tone also darkens a little: a mournful detune.
// Voices fade in / out when the VOICES switch moves (no clicks). The wet sum is the average of the voices.
//
// BENT (circuit bends, all inert while Bend is off; the stock path is untouched and uses its own RNG):
//   Xtal    clock pot: delays run longer (x1..x3.5) and the wet is sample-and-held (aliasing, 1..4 samples)
//   Finger  body contact on the LFO cap: the rate follows the input level, plus a little mains hum in the delay
//   Regen   output back into the line input: flanger ring up to a (soft-clipped) howl
//   Leak    leaky caps: voices drop out for a moment, hiss
//   Starve  starved rails: the wet saturates, harder on the negative half
//   Square  the LFO op-amp driven into its rails: the sine squares off
//   Wiring  Stock / Swap (wet left <-> right) / Flip (wet polarity)
//   Patch   re-patch (only while Bend is on): Norm = as above;
//           Vibe  = the dry path is cut, wet only whatever MIX says (chorus to vibrato);
//           Bloom = the input envelope (5 ms attack, 400 ms release) is patched into the wet level: the wet ducks
//                   while you play and swells back in the gaps
//
// CPU: about 40 flops per voice and channel per sample; transcendental functions run once per block.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace wep {

constexpr float kPi = 3.14159265358979f;
constexpr int kMaxVoices = 6;
constexpr int kBuf = 16384;
constexpr int kMask = kBuf - 1;

struct Rng
{
    uint32_t s;
    explicit Rng(uint32_t seed = 1u) : s(seed ? seed : 1u) {}
    float next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(int32_t)s * (1.0f / 2147483648.0f); }   // -1 .. 1
    float uni() { return 0.5f + 0.5f * next(); }                                                                     // 0 .. 1
};

// sin(2 pi ph), ph in [0, 1): a parabola with the usual refinement (max error about 0.001)
inline float parabSine(float ph)
{
    const float w = ph * 2.0f - 1.0f;                       // -1 .. 1
    float y = -4.0f * w * (1.0f - std::fabs(w));
    return 0.225f * (y * std::fabs(y) - y) + y;
}

inline float wrap01(float x) { return x - std::floor(x); }

// 4-point Hermite read, d = delay in samples (>= 2) counted from the newest sample w (the current input is
// written after the reads, so callers pass d - 1 to get d samples of delay)
inline float readHermite(const float* b, int w, float d)
{
    const int di = (int)d;
    const float t = 1.0f - (d - (float)di);
    const int i = w - di;
    const float ym1 = b[(i - 2) & kMask], y0 = b[(i - 1) & kMask], y1 = b[i & kMask], y2 = b[(i + 1) & kMask];
    const float c1 = 0.5f * (y1 - ym1);
    const float c2 = ym1 - 2.5f * y0 + 2.0f * y1 - 0.5f * y2;
    const float c3 = 0.5f * (y2 - ym1) + 1.5f * (y0 - y1);
    return ((c3 * t + c2) * t + c1) * t + y0;
}

inline float softclip(float x) { return x / (1.0f + std::fabs(x)); }

struct Settings
{
    int voices = 1;              // 0 / 1 / 2 = 2 / 4 / 6 voices
    float rate = 0.6f;           // Hz
    float depth = 0.45f, sorrow = 0.25f, wobble = 0.2f, spread = 0.7f, tone = 0.7f, mix = 0.5f;   // 0 .. 1
    float levelDb = 0.0f;
    // BENT
    bool bend = false;
    float xtal = 0, finger = 0, regen = 0, leak = 0, starve = 0, square = 0;   // 0 .. 1
    int wiring = 0;              // 0 stock, 1 swap, 2 flip
    int bPatch = 0;              // 0 Norm, 1 Vibe (dry cut), 2 Bloom (envelope ducks the wet); acts only while bend is on
    bool engage = true;          // footswitch: off = true bypass (dry), ~5 ms ramp
};

class Engine
{
public:
    void set(const Settings& s) { st_ = s; }

    void prepare(float fs)
    {
        fs_ = std::clamp(fs, 8000.0f, 192000.0f);
        std::memset(buf_, 0, sizeof(buf_));
        w_ = 0;
        static const float ph0[kMaxVoices] = { 0.0f, 0.5f, 0.25f, 0.75f, 0.125f, 0.625f };
        static const float sg0[kMaxVoices] = { 0.0f, 0.5f, 0.33f, 0.83f, 0.17f, 0.67f };
        rng_ = Rng(12345u);
        brng_ = Rng(987654321u);
        for (int v = 0; v < kMaxVoices; ++v)
        {
            ph_[v] = ph0[v]; sagPh_[v] = sg0[v]; sag_[v] = 0.0f;
            wobT_[v] = 0.0f; wobV_[v] = 0.0f; wobCnt_[v] = 1 + v * 4000;
            gain_[v] = -1.0f;                       // -1 = jump to the target on the first block
            leakG_[v] = 1.0f; leakT_[v] = 1.0f; leakCnt_[v] = 1000 + v * 3000;
        }
        lpL_ = lpR_ = 0.0f; wetPrevL_ = wetPrevR_ = 0.0f;
        holdL_ = holdR_ = 0.0f; holdCnt_ = 0;
        env_ = 0.0f; bloomEnv_ = 0.0f; humPh_ = 0.0f; fingerWander_ = 0.0f; fingerT_ = 0.0f; fingerCnt_ = 1;
        fresh_ = true;
    }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const Settings& s = st_;
        const bool bend = s.bend;
        const int nv = 2 + 2 * std::clamp(s.voices, 0, 2);
        const float fs = fs_;

        // ---- block-rate setup (the only place with exp / pow / cos) ----
        const float rate = std::clamp(s.rate, 0.02f, 12.0f);
        const float inc0 = rate / fs;
        const float depthS = std::clamp(s.depth, 0.0f, 1.0f) * 0.0060f * fs;           // +- 6 ms at full depth
        const float sorrow = std::clamp(s.sorrow, 0.0f, 1.0f);
        const float sorrowS = sorrow * 0.030f * fs;                                     // up to 30 ms of sag
        const float wob = std::clamp(s.wobble, 0.0f, 1.0f);
        const float spread = std::clamp(s.spread, 0.0f, 1.0f);
        const float spreadOff = spread * 0.5f;
        const float tone = std::clamp(s.tone, 0.0f, 1.0f);
        float fc = 800.0f * std::pow(22.5f, tone) * (1.0f - 0.55f * sorrow);
        fc = std::min(fc, 0.45f * fs);
        const float lpA = 1.0f - std::exp(-2.0f * kPi * fc / fs);
        const float mixv = std::clamp(s.mix, 0.0f, 1.0f);
        float tDry = std::cos(mixv * 0.5f * kPi), tWet = std::sin(mixv * 0.5f * kPi);
        const int patch = bend ? std::clamp(s.bPatch, 0, 2) : 0;       // the re-patch only exists while Bend is on
        if (patch == 1) { tDry = 0.0f; tWet = 1.0f; }                  // Vibe: dry cut, wet only (the gains glide, no click)
        const float bloomA = 1.0f - std::exp(-1.0f / std::max(1.0f, 0.005f * fs));   // Bloom attack ~5 ms
        const float bloomR = 1.0f - std::exp(-1.0f / std::max(1.0f, 0.400f * fs));   // Bloom release ~400 ms
        const float tLevel = std::pow(10.0f, std::clamp(s.levelDb, -48.0f, 12.0f) * 0.05f);
        if (fresh_) { sDry_ = tDry; sWet_ = tWet; sLevel_ = tLevel; eng_ = s.engage ? 1.0f : 0.0f; fresh_ = false; }
        const float engT = s.engage ? 1.0f : 0.0f;
        const float engStep = 1.0f / std::max(1.0f, 0.005f * fs);
        const float sm = 0.0015f;
        const float wobK = 1.0f / (0.10f * fs);
        const float sagK = 1.0f - std::exp(-2.0f * kPi * 1.2f / fs);
        const float gainK = 0.0008f;
        const float maxD = std::min((float)(kBuf - 8), 0.15f * fs);

        float xm = 1.0f, fb = 0.0f, fingerK = 0.0f, sqGain = 1.0f, leakK = 0.0f, starveK = 0.0f;
        int holdN = 1;
        if (bend)
        {
            xm = 1.0f + 2.5f * s.xtal;
            holdN = 1 + (int)(std::clamp(s.xtal, 0.0f, 1.0f) * 3.2f);
            fb = 0.9f * std::clamp(s.regen, 0.0f, 1.0f);
            fingerK = std::clamp(s.finger, 0.0f, 1.0f);
            sqGain = 1.0f + 9.0f * std::clamp(s.square, 0.0f, 1.0f);
            leakK = std::clamp(s.leak, 0.0f, 1.0f);
            starveK = 3.0f * std::clamp(s.starve, 0.0f, 1.0f);
        }
        static const float kBase[kMaxVoices] = { 7.0f, 10.5f, 13.5f, 9.0f, 15.5f, 12.0f };      // ms
        static const float kRate[kMaxVoices] = { 1.00f, 1.09f, 0.93f, 1.17f, 0.86f, 1.24f };
        static const float kSagHz[kMaxVoices] = { 0.13f, 0.17f, 0.11f, 0.19f, 0.15f, 0.09f };
        static const float kAlt[kMaxVoices] = { 1.0f, -1.0f, 1.0f, -1.0f, 1.0f, -1.0f };
        float tgt[kMaxVoices], gl[kMaxVoices], gr[kMaxVoices], inc[kMaxVoices], sagInc[kMaxVoices], baseS[kMaxVoices];
        for (int v = 0; v < kMaxVoices; ++v)
        {
            tgt[v] = v < nv ? 1.0f / (float)nv : 0.0f;
            if (gain_[v] < 0.0f) gain_[v] = tgt[v];
            gl[v] = 1.0f + spread * 0.6f * kAlt[v];
            gr[v] = 1.0f - spread * 0.6f * kAlt[v];
            inc[v] = inc0 * kRate[v];
            sagInc[v] = kSagHz[v] / fs;
            baseS[v] = kBase[v] * 0.001f * fs * xm;
        }
        const float noiseHold = (int)(0.25f * fs) > 0 ? (float)(int)(0.25f * fs) : 1.0f;

        for (int k = 0; k < n; ++k)
        {
            const float xl = inL[k], xr = inR[k];
            // ---- bend: input envelope, finger wander (own RNG) ----
            float fingerRate = 1.0f;
            float humD = 0.0f;
            if (bend && fingerK > 0.0f)
            {
                env_ += (0.5f * (std::fabs(xl) + std::fabs(xr)) - env_) * 0.0008f;
                if (--fingerCnt_ <= 0) { fingerT_ = brng_.next(); fingerCnt_ = (int)(0.3f * fs); }
                fingerWander_ += (fingerT_ - fingerWander_) * 0.0003f;
                fingerRate = std::max(0.05f, 1.0f + fingerK * (3.0f * env_ + 0.8f * fingerWander_));
                humPh_ += 50.0f / fs; humPh_ -= std::floor(humPh_);
                humD = fingerK * 0.00025f * fs * parabSine(humPh_);
            }

            float wetL = 0.0f, wetR = 0.0f;
            for (int v = 0; v < kMaxVoices; ++v)
            {
                gain_[v] += (tgt[v] - gain_[v]) * gainK;
                if (tgt[v] == 0.0f && gain_[v] < 1e-5f) { gain_[v] = 0.0f; continue; }
                // wobble: a held random target, smoothed
                if (--wobCnt_[v] <= 0) { wobT_[v] = rng_.next(); wobCnt_[v] = (int)(noiseHold * (0.4f + 1.2f * rng_.uni())); }
                wobV_[v] += (wobT_[v] - wobV_[v]) * wobK;
                ph_[v] += inc[v] * (1.0f + 0.5f * wob * wobV_[v]) * fingerRate;
                ph_[v] -= std::floor(ph_[v]);
                float lfoL = parabSine(ph_[v]);
                float lfoR = parabSine(wrap01(ph_[v] + spreadOff));
                if (bend && sqGain > 1.0f) { lfoL = std::clamp(lfoL * sqGain, -1.0f, 1.0f); lfoR = std::clamp(lfoR * sqGain, -1.0f, 1.0f); }
                // sorrow: a long rise, a short recovery, smoothed
                sagPh_[v] += sagInc[v]; sagPh_[v] -= std::floor(sagPh_[v]);
                const float p = sagPh_[v];
                const float shape = p < 0.78f ? p * (1.0f / 0.78f) : (1.0f - p) * (1.0f / 0.22f);
                sag_[v] += (shape - sag_[v]) * sagK;
                const float common = baseS[v] + wob * wobV_[v] * 0.0015f * fs + sorrowS * sag_[v] + humD;
                float dL = common + depthS * lfoL, dR = common + depthS * lfoR;
                dL = std::clamp(dL, 4.0f, maxD); dR = std::clamp(dR, 4.0f, maxD);
                float g = gain_[v];
                if (bend && leakK > 0.0f)
                {
                    if (--leakCnt_[v] <= 0)
                    {
                        leakT_[v] = brng_.uni() < 0.35f ? 1.0f - 0.95f * leakK * brng_.uni() : 1.0f;
                        leakCnt_[v] = (int)(fs * (0.08f + 0.4f * brng_.uni()));
                    }
                    leakG_[v] += (leakT_[v] - leakG_[v]) * 0.002f;
                    g *= leakG_[v];
                }
                wetL += gl[v] * g * readHermite(bufL(), w_, dL - 1.0f);
                wetR += gr[v] * g * readHermite(bufR(), w_, dR - 1.0f);
            }

            // ---- bend: sample-and-hold (clock too slow) ----
            if (bend && holdN > 1)
            {
                if (++holdCnt_ >= holdN) { holdCnt_ = 0; holdL_ = wetL; holdR_ = wetR; }
                wetL = holdL_; wetR = holdR_;
            }
            // ---- tone: one-pole low-pass on the wet ----
            lpL_ += lpA * (wetL - lpL_);
            lpR_ += lpA * (wetR - lpR_);
            wetL = lpL_; wetR = lpR_;
            if (bend)
            {
                if (starveK > 0.0f)
                {
                    wetL = wetL / (1.0f + starveK * (wetL > 0.0f ? wetL : -1.8f * wetL));
                    wetR = wetR / (1.0f + starveK * (wetR > 0.0f ? wetR : -1.8f * wetR));
                }
                if (leakK > 0.0f)
                {
                    wetL += 0.012f * leakK * brng_.next();
                    wetR += 0.012f * leakK * brng_.next();
                }
            }
            // ---- write the line (regen feeds the wet back in) ----
            float wl = xl, wr = xr;
            if (bend && fb > 0.0f) { wl += softclip(fb * wetPrevL_); wr += softclip(fb * wetPrevR_); }
            w_ = (w_ + 1) & kMask;
            bufL()[w_] = wl; bufR()[w_] = wr;
            wetPrevL_ = wetL; wetPrevR_ = wetR;

            if (bend)
            {
                if (s.wiring == 1) std::swap(wetL, wetR);
                else if (s.wiring == 2) { wetL = -wetL; wetR = -wetR; }
            }
            if (patch == 2)
            {
                // Bloom: input envelope (fast up, slow down) ducks the wet; only ever attenuates, so it stays bounded
                const float lv = 0.5f * (std::fabs(xl) + std::fabs(xr));
                bloomEnv_ += (lv - bloomEnv_) * (lv > bloomEnv_ ? bloomA : bloomR);
                const float bg = 1.0f / (1.0f + 8.0f * bloomEnv_);
                wetL *= bg; wetR *= bg;
            }
            sDry_ += (tDry - sDry_) * sm; sWet_ += (tWet - sWet_) * sm; sLevel_ += (tLevel - sLevel_) * sm;
            float ol = (xl * sDry_ + wetL * sWet_) * sLevel_;
            float orr = (xr * sDry_ + wetR * sWet_) * sLevel_;
            if (bend) { ol = limit(ol); orr = limit(orr); }
            ol = guard(ol); orr = guard(orr);
            if (eng_ != engT) { eng_ += eng_ < engT ? engStep : -engStep; if (std::fabs(eng_ - engT) < engStep) eng_ = engT; }
            if (eng_ >= 1.0f) { outL[k] = ol; outR[k] = orr; }          // engaged: exactly the effect
            else if (eng_ <= 0.0f) { outL[k] = xl; outR[k] = xr; }       // bypassed: exactly the input
            else { outL[k] = xl + (ol - xl) * eng_; outR[k] = xr + (orr - xr) * eng_; }
        }
    }

private:
    float* bufL() { return buf_[0]; }
    float* bufR() { return buf_[1]; }
    static float guard(float x) { return (x > -16.0f && x < 16.0f) ? x : 0.0f; }
    static float limit(float x)       // gentle ceiling for the bent sound only (stock is never touched)
    {
        const float a = std::fabs(x);
        if (a < 0.8f) return x;
        const float u = (a - 0.8f) * 5.0f;
        const float y = 0.8f + 0.2f * (u / (1.0f + u));
        return x < 0.0f ? -y : y;
    }

    Settings st_;
    float fs_ = 48000.0f;
    float buf_[2][kBuf] = {};
    int w_ = 0;
    float ph_[kMaxVoices] = {}, sagPh_[kMaxVoices] = {}, sag_[kMaxVoices] = {};
    float wobT_[kMaxVoices] = {}, wobV_[kMaxVoices] = {};
    int wobCnt_[kMaxVoices] = {};
    float gain_[kMaxVoices] = {};
    float leakG_[kMaxVoices] = {}, leakT_[kMaxVoices] = {};
    int leakCnt_[kMaxVoices] = {};
    float lpL_ = 0, lpR_ = 0, wetPrevL_ = 0, wetPrevR_ = 0, holdL_ = 0, holdR_ = 0;
    int holdCnt_ = 0;
    float bloomEnv_ = 0;
    float env_ = 0, humPh_ = 0, fingerWander_ = 0, fingerT_ = 0;
    int fingerCnt_ = 1;
    float sDry_ = 1, sWet_ = 0, sLevel_ = 1, eng_ = 1.0f;
    bool fresh_ = true;
    Rng rng_{ 12345u }, brng_{ 987654321u };
};

}  // namespace wep
