#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <random>
#include "day.hpp"
#include "is31fl3761.hpp"
#include "max17048.hpp"
#include "power_mgr.hpp"

static void check(bool ok, int line) {
    if (!ok) {
        std::fprintf(stderr, "LUMEN 2.0 invariant failed at line %d\n", line);
        std::exit(1);
    }
}
#define REQUIRE(expr) check((expr), __LINE__)

// In-memory mock implementing exact IS31FL3761 SPI protocol: [CmdByte][RegAddr][Data...]
struct MockIs31 {
    uint8_t selectedBank = 0xFF;
    uint8_t curPage = 0;
    uint16_t curReg = 0;
    uint8_t regs[3][5][512] = {};
    bool burstNext = false;

    static void cs(void *ctx, uint8_t bank, bool active) {
        auto *m = static_cast<MockIs31 *>(ctx);
        m->selectedBank = active ? bank : 0xFF;
        if (!active) m->burstNext = false;
    }
    static bool xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len) {
        auto *m = static_cast<MockIs31 *>(ctx);
        if (m->selectedBank >= 3 || len == 0) return false;
        const uint8_t b = m->selectedBank;
        if (!m->burstNext && len == 3 && ((tx[0] & 0x70u) == 0x30u)) {
            const uint8_t page = tx[0] & 0x0Fu;
            if (page >= 5) return false;
            if ((tx[0] & 0x80u) && rx) {
                rx[0] = 0; rx[1] = 0;
                rx[2] = m->regs[b][page][tx[1]];
            } else {
                m->regs[b][page][tx[1]] = tx[2];
            }
            return true;
        }
        if (!m->burstNext && len == 2 && ((tx[0] & 0xF0u) == 0x30u)) {
            m->curPage = tx[0] & 0x0Fu;
            m->curReg = tx[1];
            m->burstNext = true;
            return m->curPage < 5;
        }
        if (m->burstNext) {
            for (size_t i = 0; i < len && m->curReg < 512; ++i)
                m->regs[b][m->curPage][m->curReg++] = tx[i];
            return true;
        }
        return false;
    }
};

int main() {
    using namespace rgb24;
    // 1. Validate all 341 unique pixel addresses & bank slots
    bool seen[21][21] = {}, slots[3][33][12] = {};
    for (auto a : rgb24::map) {
        REQUIRE(a.x < 21 && a.y < 21 && !seen[a.x][a.y]);
        seen[a.x][a.y] = true;
        REQUIRE(a.bank < 3 && a.sw < 12 && a.cs <= 30 && (a.cs % 3) == 0);
        for (unsigned k = 0; k < 3; ++k) {
            REQUIRE(!slots[a.bank][a.cs + k][a.sw]);
            slots[a.bank][a.cs + k][a.sw] = true;
        }
    }

    // 2. Validate IS31FL3761 shared-MISO SPI driver + config readback + frame upload
    MockIs31 mock{};
    lumen::is31::SpiBus bus{ &mock, MockIs31::cs, MockIs31::xfer };
    lumen::is31::BankConfig cfg{ interactive.gcc, true, wbScaleR, wbScaleG, wbScaleB };
    REQUIRE(lumen::is31::initAll(bus, cfg));
    REQUIRE(lumen::is31::verifyConfigReadback(bus, cfg));
    Frame wf{};
    for (auto &d : wf.dot) d = { { 255, 255, 255 } };
    Image img{};
    auto wm = buildImage(wf, img, interactive);
    REQUIRE(wm.after <= interactive.ceilingActive());
    REQUIRE(wm.meanUA <= interactive.ceilingMean());
    REQUIRE(lumen::is31::uploadFrame(bus, img));
    REQUIRE(lumen::is31::shutdownAll(bus));

    // 3. Validate byte packing across 2000 random frames
    std::mt19937 rng(2026);
    for (int n = 0; n < 2000; ++n) {
        Frame f{};
        for (auto &d : f.dot)
            for (auto &c : d.ch) c = uint8_t(rng());
        Image encoded{};
        const auto m = buildImage(f, encoded, interactive);
        for (int bank = 0; bank < 3; ++bank) {
            unsigned sum = 0;
            for (int j = 0; j < 594; ++j) {
                const uint8_t v = encoded.bytes[bank][j];
                if (j % 3 == 2 || !slots[bank][j / 18][2 * ((j % 18) / 3) + (j % 3)]) REQUIRE(!v);
                sum += v;
            }
            REQUIRE(sum == m.pwm[bank]);
        }
    }

    // 4. Validate MAX17048 conversions & power manager Stop2 state machine
    REQUIRE(lumen::max17048::vcellRawToMv(0xC000) == 3840);
    REQUIRE(lumen::max17048::socRawToTenthsPct(50 * 256) == 500);
    REQUIRE(lumen::max17048::remainingUAh(100 * 256, 344) == 344000);
    lumen::power::Manager pm;
    REQUIRE(pm.step(0, true, false, 800).vledEnable == true);
    REQUIRE(pm.step(35000, false, false, 800).gccScale == 110);
    REQUIRE(pm.step(65000, false, false, 800).vledEnable == false); // Stop2 cuts VLED!
    REQUIRE(pm.step(70000, true, false, 800).vledEnable == true);   // Wake on motion/Hall!
    REQUIRE(pm.step(71000, false, false, 40).vledEnable == false);  // Low SoC protection!
    REQUIRE(pm.step(72000, false, true, 40).chargeEnable == true);  // Autonomous charging!

    // 5. Validate remainingBudget() derating
    auto derated = remainingBudget(continuousEco, 200000, 1440, 7000);
    REQUIRE(derated.bankLimit <= continuousEco.bankLimit);
    REQUIRE(!remainingBudget(interactive, 344000, 0, 7200).bankLimit);

    // 6. Emit full CSV power & brightness report across all scenes & 3 honest profiles
    std::puts("profile,scene,frames,active_mA,mean_mA,slot_peak_mA,est_nits,usable_mAh,hours");
    for (Profile prof : { interactive, continuousBright, continuousEco }) {
        for (int mi = 0; mi < int(lumen::scenes::Mode::Count); ++mi) {
            const auto mode = lumen::scenes::Mode(mi);
            const unsigned frames = (mode == lumen::scenes::Mode::White) ? 1u : 240u;
            double actSum = 0.0, meanSum = 0.0, nitSum = 0.0;
            unsigned peakMax = 0;
            for (unsigned t = 0; t < frames; ++t) {
                Frame f{};
                lumen::scenes::renderFrame(mode, float(t) / 30.0f, f);
                applyGamma(f);
                const auto m = limit(f, prof);
                actSum += m.after / 1000.0;
                meanSum += m.meanUA / 1000.0;
                nitSum += m.estNits();
                peakMax = std::max(peakMax, m.peak);
            }
            const double meanMa = meanSum / frames;
            std::printf("%s,%s,%u,%.2f,%.2f,%.2f,%.1f,%u,%.2f\n",
                        prof.name, lumen::scenes::modeName(mode), frames,
                        actSum / frames, meanMa, peakMax / 1000.0, nitSum / frames,
                        prof.usableMAh, double(prof.usableMAh) / meanMa);
        }
    }
    return 0;
}
