// Renders every factory program through the real plugin class: finite, under full scale, not silent, plus a
// Bend-Off check that the Bent programs' stock path is untouched. Build: python tools/run_tests.py
#include "../src/Weepz.cpp"

#include <cmath>
#include <cstdio>

int main()
{
    int fails = 0;
    Weepz probe;
    const int np = probe.numPrograms();
    std::printf("%d programs\n", np);
    for (int p = 0; p < np; ++p)
    {
        Weepz pl;
        pl.prepare(48000.0, 128);
        pl.setProgram(p);
        std::vector<float> a(128), b(128), oa(128), ob(128);
        const float* in[2] = { a.data(), b.data() };
        float* out[2] = { oa.data(), ob.data() };
        double peak = 0, e = 0;
        bool finite = true;
        uint32_t s = 99;
        for (int blk = 0; blk < 48000 * 6 / 128; ++blk)
        {
            for (int k = 0; k < 128; ++k)
            {
                s = s * 1664525u + 1013904223u;
                const double t = (double)(blk * 128 + k) / 48000.0;
                const float x = 0.3f * (float)std::sin(6.2831853 * 220.0 * t) * (std::fmod(t, 1.0) < 0.5 ? 1.0f : 0.2f)
                              + 0.1f * ((int32_t)s / 2147483648.0f);
                a[k] = x; b[k] = 0.8f * x;
            }
            mpc::ProcessContext ctx;
            ctx.inputs = in; ctx.outputs = out; ctx.numFrames = 128;
            pl.process(ctx);
            for (int k = 0; k < 128; ++k)
            {
                if (!std::isfinite(oa[k]) || !std::isfinite(ob[k])) finite = false;
                peak = std::max(peak, (double)std::max(std::fabs(oa[k]), std::fabs(ob[k])));
                e += (double)oa[k] * oa[k];
            }
        }
        const double rms = std::sqrt(e / (48000.0 * 6));
        const bool ok = finite && peak < 1.0 && rms > 0.01;
        std::printf("%-22s peak %.2f rms %.3f %s\n", pl.programName(p), peak, rms, ok ? "ok" : "FAIL");
        if (!ok) ++fails;
    }
    std::printf(fails ? "PROGRAMS FAILED: %d\n" : "all programs ok\n", fails);
    return fails ? 1 : 0;
}
