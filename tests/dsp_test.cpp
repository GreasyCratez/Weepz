// DSP tests for src/weep_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
#include "weep_engine.h"
#include "weep_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <memory>
#include <vector>

using namespace wep;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    std::unique_ptr<Engine> e{ new Engine() };
    std::vector<float> L, R;
    Run() { e->prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const Settings& s, const std::function<float(int)>& fr = nullptr)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), b(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) { a[k] = f(i + k); b[k] = fr ? fr(i + k) : a[k]; }
            e->set(s);
            e->process(a.data(), b.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    float rms(int from, int to) const
    {
        double s = 0; int c = 0;
        for (int i = from; i < to; ++i) { s += (double)L[i] * L[i]; ++c; }
        return (float)std::sqrt(s / std::max(1, c));
    }
    bool finite(float lim = 1.0001f) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
    // relative spread of the RMS over 20 ms windows: how much the chorus moves the level
    float movement(int from, int to) const
    {
        std::vector<float> r;
        for (int i = from; i + 960 <= to; i += 960) r.push_back(rms(i, i + 960));
        double m = 0; for (float x : r) m += x; m /= (double)r.size();
        double v = 0; for (float x : r) v += (x - m) * (x - m);
        return (float)(std::sqrt(v / (double)r.size()) / std::max(m, 1e-9));
    }
};

static std::function<float(int)> sine(float hz, float amp = 0.25f) { return [=](int i) { return amp * (float)std::sin(2.0 * 3.14159265358979 * (double)hz * (double)i / (double)FS); }; }
static std::function<float(int)> noise(float amp = 0.25f)
{
    auto r = std::make_shared<Rng>(77u);
    return [=](int) { return amp * r->next(); };
}

static Settings wetOnly()
{
    Settings s; s.mix = 1.0f; s.tone = 1.0f; s.wobble = 0; s.sorrow = 0; s.depth = 0; s.spread = 0; s.voices = 0;
    return s;
}

int main()
{
    // 1. core: the impulse response of a static chorus has one tap per voice at its base delay
    {
        Settings s = wetOnly();
        Run r;
        r.feed(2000, [](int i) { return i == 100 ? 1.0f : 0.0f; }, s);
        auto peakNear = [&](int c) { int best = c; for (int i = c - 6; i <= c + 6; ++i) if (std::fabs(r.L[i]) > std::fabs(r.L[best])) best = i; return best; };
        const int p0 = peakNear(100 + 336), p1 = peakNear(100 + 504);
        std::printf("core: taps at %d and %d samples (7.0 ms = 336, 10.5 ms = 504), heights %.2f %.2f\n", p0 - 100, p1 - 100,
                    r.L[p0], r.L[p1]);
        CHECK(std::abs(p0 - 100 - 336) <= 1 && std::abs(p1 - 100 - 504) <= 3, "tap positions");
        CHECK(r.L[p0] > 0.3f && r.L[p1] > 0.3f, "tap heights");
    }
    // 2. mix 0 is the dry signal, bit for bit (any other control)
    {
        Settings s; s.mix = 0.0f; s.depth = 1; s.sorrow = 1; s.wobble = 1;
        Run r;
        r.feed(20000, sine(440), s);
        bool same = true;
        for (int i = 0; i < 20000; ++i) { float x = sine(440)(i); if (r.L[i] != x) same = false; }
        CHECK(same, "mix 0 is not bit-exact dry");
    }
    // 3. depth moves the level (pitch / comb motion), sorrow moves it too and darkens the wet
    {
        Settings s = wetOnly(); s.rate = 0.6f;
        float mv[3];
        const float dv[3] = { 0.0f, 0.3f, 1.0f };
        for (int k = 0; k < 3; ++k) { s.depth = dv[k]; Run r; r.feed(48000 * 4, sine(1000), s); mv[k] = r.movement(48000, 48000 * 4); }
        std::printf("depth 0 / 0.3 / 1 -> level movement %.4f %.4f %.4f\n", mv[0], mv[1], mv[2]);
        CHECK(mv[0] < 0.005f && mv[1] > 0.05f && mv[2] > 0.05f, "depth does not move the sound");
        s.depth = 0;
        float ms[2];
        for (int k = 0; k < 2; ++k) { s.sorrow = (float)k; Run r; r.feed(48000 * 6, sine(1000), s); ms[k] = r.movement(48000, 48000 * 6); }
        std::printf("sorrow 0 / 1 -> level movement %.4f %.4f\n", ms[0], ms[1]);
        CHECK(ms[1] > ms[0] * 5 && ms[1] > 0.03f, "sorrow does not sag the voices");
        s.sorrow = 0; Run a; a.feed(48000, sine(8000), s);
        s.sorrow = 1; Run b; b.feed(48000, sine(8000), s);
        std::printf("sorrow darkens 8 kHz by %.1f dB\n", 20 * std::log10(b.rms(20000, 48000) / a.rms(20000, 48000)));
        CHECK(b.rms(20000, 48000) < a.rms(20000, 48000) * 0.8f, "sorrow does not darken");
    }
    // 4. tone, spread
    {
        Settings s = wetOnly();
        s.tone = 1; Run a; a.feed(48000, sine(8000), s);
        s.tone = 0; Run b; b.feed(48000, sine(8000), s);
        const float d = 20 * std::log10(b.rms(20000, 48000) / a.rms(20000, 48000));
        std::printf("tone 0 vs 1 at 8 kHz: %.1f dB\n", d);
        CHECK(d < -10.0f, "tone");
        s = wetOnly(); s.depth = 0.5f; s.wobble = 0.5f; s.spread = 0.0f;
        Run c; c.feed(48000, noise(), s);
        bool same = true; for (int i = 0; i < 48000; ++i) if (c.L[i] != c.R[i]) same = false;
        CHECK(same, "spread 0 should give identical channels from a mono input");
        s.spread = 1.0f;
        Run d2; d2.feed(48000, noise(), s);
        double diff = 0; for (int i = 0; i < 48000; ++i) diff += std::fabs(d2.L[i] - d2.R[i]);
        CHECK(diff / 48000 > 0.01, "spread 1 should widen (diff %.4f)", diff / 48000);
    }
    // 5. Bend Off is bit-identical to stock whatever the bend knobs say
    {
        Settings a; a.depth = 0.7f; a.sorrow = 0.6f; a.wobble = 0.5f; a.voices = 2;
        Settings b = a;
        b.xtal = 1; b.finger = 1; b.regen = 1; b.leak = 1; b.starve = 1; b.square = 1; b.wiring = 2; b.bend = false;
        Run ra, rb;
        ra.feed(96000, noise(), a); rb.feed(96000, noise(), b);
        bool same = true;
        for (int i = 0; i < 96000; ++i) if (ra.L[i] != rb.L[i] || ra.R[i] != rb.R[i]) same = false;
        CHECK(same, "Bend Off is not bit-identical");
        b.bend = true;
        Run rc; rc.feed(96000, noise(), b);
        bool diff = false; for (int i = 0; i < 96000; ++i) if (ra.L[i] != rc.L[i]) diff = true;
        CHECK(diff, "Bend On changes nothing");
        // Patch only acts while Bend is on: Bend Off + Patch 1 / 2 is still bit-identical to stock
        for (int pch = 1; pch <= 2; ++pch)
        {
            Settings c = b; c.bend = false; c.bPatch = pch;
            Run rp; rp.feed(96000, noise(), c);
            bool same2 = true;
            for (int i = 0; i < 96000; ++i) if (ra.L[i] != rp.L[i] || ra.R[i] != rp.R[i]) same2 = false;
            CHECK(same2, "Bend Off + Patch %d is not bit-identical", pch);
        }
    }
    // 5a. Bend On, bend knobs at 0: Vibe and Bloom each differ clearly from Norm; Vibe is wet only; Bloom ducks the wet
    {
        Settings a; a.bend = true; a.mix = 0.8f; a.depth = 0.5f; a.voices = 1;
        Run r0; r0.feed(48000 * 2, noise(0.3f), a);
        // a Patch 0 run with Bend on is the stock sound (all bends at 0)
        Settings st = a; st.bend = false;
        Run rs; rs.feed(48000 * 2, noise(0.3f), st);
        bool same0 = true; for (int i = 0; i < 96000; ++i) if (r0.L[i] != rs.L[i]) same0 = false;
        CHECK(same0, "Bend On, bends at 0, Patch 0 should equal stock");
        for (int pch = 1; pch <= 2; ++pch)
        {
            Settings c = a; c.bPatch = pch;
            Run rp; rp.feed(48000 * 2, noise(0.3f), c);
            double d = 0, e = 0;
            for (int i = 24000; i < 96000; ++i) { d += (double)(rp.L[i] - r0.L[i]) * (rp.L[i] - r0.L[i]); e += (double)r0.L[i] * r0.L[i]; }
            const double rel = std::sqrt(d / std::max(e, 1e-12));
            std::printf("patch %d vs Norm: relative difference %.3f\n", pch, rel);
            CHECK(rel > 0.15, "Patch %d barely differs from Norm (%.3f)", pch, rel);
            CHECK(rp.finite(), "Patch %d not finite", pch);
        }
        // Vibe at Mix 0 is still wet only (not the dry input)
        Settings v = a; v.mix = 0.0f; v.bPatch = 1;
        Run rv; rv.feed(48000, noise(0.3f), v);
        CHECK(rv.rms(24000, 48000) > 0.05f, "Vibe at Mix 0 is silent (rms %.3f)", rv.rms(24000, 48000));
        // Bloom: the wet is much quieter during a loud passage than in the gap after it
        Settings bl = wetOnly(); bl.bend = true; bl.bPatch = 2; bl.depth = 0.2f;
        Run rb; rb.feed(48000 * 3, [](int i) { return i < 48000 ? 0.4f * (float)std::sin(0.06 * i) : 0.0f; }, bl);
        Settings bn = bl; bn.bPatch = 0;
        Run rn; rn.feed(48000 * 3, [](int i) { return i < 48000 ? 0.4f * (float)std::sin(0.06 * i) : 0.0f; }, bn);
        const float duck = rb.rms(30000, 46000) / std::max(rn.rms(30000, 46000), 1e-9f);
        std::printf("bloom: wet while playing is %.2f x Norm\n", duck);
        CHECK(duck < 0.5f, "Bloom does not duck (%.2f)", duck);
    }
    // 5b. Engage Off is the input bit for bit, Engage On is exactly the same as before, and toggling does not click
    {
        Settings a; a.depth = 0.7f; a.sorrow = 0.6f; a.wobble = 0.5f; a.mix = 1.0f;
        Settings off = a; off.engage = false;
        Run ron, roff;
        ron.feed(48000, sine(440), a); roff.feed(48000, sine(440), off);
        bool dry = true, differs = false;
        for (int i = 0; i < 48000; ++i) { if (roff.L[i] != sine(440)(i)) dry = false; if (ron.L[i] != roff.L[i]) differs = true; }
        CHECK(dry, "Engage Off is not the dry input");
        CHECK(differs, "Engage On sounds like bypass");
        Run rt;   // switch off and on again mid-sine, in odd places
        std::vector<float> o;
        for (int seg = 0; seg < 6; ++seg)
        {
            Settings s = a; s.engage = (seg % 2) == 0;
            std::vector<float> in(4800), il(4800), ol(4800), orr(4800);
            for (int i = 0; i < 4800; ++i) il[i] = sine(440)(seg * 4800 + i);
            for (int i = 0; i + 100 <= 4800; i += 100) { rt.e->set(s); rt.e->process(&il[i], &il[i], &ol[i], &orr[i], 100); }
            o.insert(o.end(), ol.begin(), ol.end());
        }
        float step = 0; for (size_t i = 1; i < o.size(); ++i) step = std::max(step, std::fabs(o[i] - o[i - 1]));
        std::printf("engage toggling: largest sample step %.4f (the sine itself steps %.4f)\n", step, 0.25f * 2 * kPi * 440 / FS);
        CHECK(step < 0.04f, "engage clicks (step %.4f)", step);
    }
    // 6. bends bounded at full travel, each alone and together, all voice counts, odd block sizes via the same loop
    {
        for (int v = 0; v < 3; ++v)
            for (int which = 0; which < 8; ++which)
            {
                Settings s; s.voices = v; s.bend = true; s.depth = 1; s.sorrow = 1; s.wobble = 1; s.mix = 0.8f; s.levelDb = 0;
                if (which == 0 || which == 7) s.xtal = 1;
                if (which == 1 || which == 7) s.finger = 1;
                if (which == 2 || which == 7) s.regen = 1;
                if (which == 3 || which == 7) s.leak = 1;
                if (which == 4 || which == 7) s.starve = 1;
                if (which == 5 || which == 7) s.square = 1;
                if (which == 6 || which == 7) s.wiring = 1 + (v & 1);
                Run r; r.feed(48000 * 5, noise(0.4f), s);
                CHECK(r.finite(1.0001f), "bend %d voices %d not finite / under full scale", which, v);
                Run q; q.feed(48000 * 3, sine(300, 0.5f), s);
                CHECK(q.finite(1.0001f), "bend %d voices %d sine", which, v);
            }
    }
    // 6b. every bend at 100 % with Patch 1 / 2, hot input, worst-case knobs: finite and inside the same bound
    {
        for (int pch = 1; pch <= 2; ++pch)
            for (int v = 0; v < 3; ++v)
                for (int mixi = 0; mixi < 2; ++mixi)
                {
                    Settings s; s.voices = v; s.bend = true; s.bPatch = pch; s.depth = 1; s.sorrow = 1; s.wobble = 1;
                    s.mix = mixi ? 1.0f : 0.0f; s.levelDb = 0;
                    s.xtal = s.finger = s.regen = s.leak = s.starve = s.square = 1; s.wiring = 1 + (v & 1);
                    Run r; r.feed(48000 * 4, noise(0.9f), s);
                    CHECK(r.finite(1.0001f), "all bends patch %d voices %d mix %d not finite / under full scale", pch, v, mixi);
                    Run q; q.feed(48000 * 3, sine(300, 0.95f), s);
                    CHECK(q.finite(1.0001f), "all bends patch %d voices %d sine", pch, v);
                }
    }
    // 6c. switching Patch every few hundred samples for several seconds with everything bent: finite and bounded
    {
        Run r; std::vector<float> a(B), b(B), oa(B), ob(B);
        bool ok = true; float mx = 0; int cnt = 0;
        Rng rg(31u);
        for (int blk = 0; blk < 48000 * 6 / B; ++blk)
        {
            Settings s; s.voices = 2; s.bend = true; s.depth = 1; s.sorrow = 1; s.wobble = 1; s.mix = 0.7f;
            s.xtal = s.finger = s.regen = s.leak = s.starve = s.square = 1;
            s.bPatch = (blk * B / 300) % 3;
            for (int k = 0; k < B; ++k) { a[k] = 0.8f * rg.next(); b[k] = 0.8f * rg.next(); }
            r.e->set(s); r.e->process(a.data(), b.data(), oa.data(), ob.data(), B);
            for (int k = 0; k < B; ++k) { ++cnt; if (!std::isfinite(oa[k]) || !std::isfinite(ob[k])) ok = false; mx = std::max(mx, std::max(std::fabs(oa[k]), std::fabs(ob[k]))); }
        }
        std::printf("patch switching: peak %.3f over %d samples\n", mx, cnt);
        CHECK(ok, "patch switching produced a non-finite sample");
        CHECK(mx < 1.0001f, "patch switching peak %.3f", mx);
    }
    // 7. random-parameter stress, 20 s, every block
    {
        Rng rg(4242u);
        Run r; std::vector<float> a(B), b(B), oa(B), ob(B);
        bool ok = true; float mx = 0;
        for (int blk = 0; blk < 48000 * 20 / B; ++blk)
        {
            Settings s;
            s.voices = (int)(rg.uni() * 2.999f); s.rate = 0.05f + 8 * rg.uni(); s.depth = rg.uni(); s.sorrow = rg.uni();
            s.wobble = rg.uni(); s.spread = rg.uni(); s.tone = rg.uni(); s.mix = rg.uni(); s.levelDb = -24 + 30 * rg.uni();
            s.bend = rg.uni() < 0.7f; s.xtal = rg.uni(); s.finger = rg.uni(); s.regen = rg.uni(); s.leak = rg.uni();
            s.starve = rg.uni(); s.engage = rg.uni() < 0.8f; s.square = rg.uni(); s.wiring = (int)(rg.uni() * 2.999f); s.bPatch = (int)(rg.uni() * 2.999f);
            for (int k = 0; k < B; ++k) { a[k] = 0.5f * rg.next(); b[k] = 0.5f * rg.next(); }
            r.e->set(s);
            r.e->process(a.data(), b.data(), oa.data(), ob.data(), B);
            for (int k = 0; k < B; ++k) { if (!std::isfinite(oa[k]) || !std::isfinite(ob[k])) ok = false; mx = std::max(mx, std::max(std::fabs(oa[k]), std::fabs(ob[k]))); }
        }
        std::printf("stress: peak %.2f\n", mx);
        CHECK(ok, "stress produced a non-finite sample");
        CHECK(mx < 3.0f, "stress peak %.2f", mx);   // level up to +6 dB over a 0.5 noise bed
    }
    // 8. block-size independence of the stock path (32 vs 512 frames give the same sound)
    {
        Settings s; s.depth = 0.6f; s.wobble = 0.4f; s.sorrow = 0.5f;
        std::vector<float> x(48000); Rng g(5); for (auto& v : x) v = 0.3f * g.next();
        std::vector<float> o1(48000), o2(48000), t(48000);
        for (int pass = 0; pass < 2; ++pass)
        {
            Engine e; e.prepare(FS); e.set(s);
            const int bs = pass ? 512 : 32;
            for (int i = 0; i + bs <= 48000; i += bs)
                e.process(&x[i], &x[i], pass ? &o2[i] : &o1[i], &t[i], bs);
        }
        double d = 0; for (int i = 0; i < 48000 - 512; ++i) d = std::max(d, (double)std::fabs(o1[i] - o2[i]));
        CHECK(d < 1e-4, "block size changes the sound (max diff %g)", d);
    }
    // 9. CPU: 6 voices, everything on, as a fraction of real time on this PC
    {
        Settings s; s.voices = 2; s.depth = 0.8f; s.sorrow = 0.5f; s.wobble = 0.5f; s.bend = true; s.xtal = 0.3f; s.finger = 0.3f;
        s.regen = 0.3f; s.leak = 0.3f; s.starve = 0.3f; s.square = 0.3f;
        Run r; r.e->set(s);
        std::vector<float> a(B, 0.1f), oa(B), ob(B);
        const int blocks = 48000 * 10 / B;
        auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < blocks; ++i) { for (int k = 0; k < B; ++k) a[k] = 0.1f * std::sin(0.05f * (float)(i * B + k)); r.e->process(a.data(), a.data(), oa.data(), ob.data(), B); }
        double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("CPU (6 voices, bend on): %.2f %% of one core on this PC (%.0fx real time)\n", sec / 10.0 * 100.0, 10.0 / sec);
    }
    std::printf(fails ? "FAILED: %d\n" : "all DSP tests passed\n", fails);
    return fails ? 1 : 0;
}
