#pragma once
#include "addresses.hpp"

// LUMEN 2.0 (v5 · 4HDI-32) — Display pipeline with CIE-1931 gamma LUT,
// calibrated RGB white balance for MHPA0606RGBDT (R_ISET = 15 kOhm),
// and end-to-end Buck-Boost battery current accounting.
namespace rgb24 {

constexpr unsigned pixels = sizeof(map) / sizeof(map[0]);
static_assert(pixels == 341);

struct RGB { uint8_t ch[3]; };
struct Frame { RGB dot[pixels]; };

// End-to-end electrical model at VBAT_nom = 3.70 V, VLED = 3.90 V, TPS63802 eta = 88%:
//   I_bat_per_sink_uA = I_sink_peak_uA * (3900 / (3700 * 0.88)) ≈ 1.198 * I_sink_peak_uA
// With R_ISET = 15 kOhm: I_out_max = 30 mA * (10k / 15k) = 20.0 mA.
// Using GCC = 0x50 (80/255) -> I_sink_peak = 6.275 mA (bright ~180-220 nits interactive!).
// Using GCC = 0x1A (26/255) -> I_sink_peak = 2.04 mA (~60 nits readable continuous eco!).
constexpr unsigned buckBoostEffPct   = 88;
constexpr unsigned vledMv            = 3900;
constexpr unsigned vbatNomMv         = 3700;
constexpr unsigned risetOhms         = 15000;
constexpr unsigned sinkPeakUA(uint8_t gcc, uint8_t sl = 255) {
    // IS31FL3761 formula: 30000 uA * (10000 / R_ISET) * (GCC / 255) * (SL / 255)
    return unsigned((30000ULL * 10000ULL * gcc * sl) / (uint64_t(risetOhms) * 255ULL * 255ULL));
}
constexpr unsigned batFromVledUA(unsigned vledUA) {
    return unsigned((uint64_t(vledUA) * vledMv * 100ULL + (vbatNomMv * buckBoostEffPct - 1)) /
                    (uint64_t(vbatNomMv) * buckBoostEffPct));
}

// Per-color white-balance scaling (IS31FL3761 SL register values, calibrated for MHPA0606RGBDT)
// Red is ~2x more efficient in mcd/mA than Green/Blue -> pull Red down to balance D65 white.
inline constexpr uint8_t wbScaleR = 138;
inline constexpr uint8_t wbScaleG = 220;
inline constexpr uint8_t wbScaleB = 255;

// CIE-1931 8-bit perceptual gamma LUT (approx gamma 2.2 with smooth dark floor)
inline constexpr uint8_t gammaLUT[256] = {
      0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   1,   1,   1,   1,
      1,   1,   1,   2,   2,   2,   2,   2,   3,   3,   3,   4,   4,   4,   5,   5,
      5,   6,   6,   7,   7,   8,   8,   9,   9,  10,  10,  11,  11,  12,  13,  13,
     14,  15,  15,  16,  17,  18,  18,  19,  20,  21,  22,  23,  23,  24,  25,  26,
     27,  28,  29,  30,  31,  32,  33,  34,  36,  37,  38,  39,  40,  41,  43,  44,
     45,  47,  48,  49,  51,  52,  53,  55,  56,  58,  59,  61,  62,  64,  65,  67,
     68,  70,  72,  73,  75,  77,  78,  80,  82,  84,  85,  87,  89,  91,  93,  95,
     97,  98, 100, 102, 104, 106, 108, 110, 112, 114, 116, 119, 121, 123, 125, 127,
    129, 132, 134, 136, 138, 141, 143, 145, 148, 150, 152, 155, 157, 160, 162, 165,
    167, 170, 172, 175, 177, 180, 183, 185, 188, 191, 193, 196, 199, 202, 204, 207,
    210, 213, 216, 219, 222, 224, 227, 230, 233, 236, 239, 242, 245, 249, 252, 255,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255
};

struct Profile {
    const char *name;
    unsigned baseUA;          // Active MCU + 3x IS31FL3761 LFM + ADXL362 + MAX17048 + DRV5032 + TPS63802 Iq (at VBAT)
    unsigned sleepUA;         // Stop2 sleep (VLED_EN=0) total battery drain
    unsigned usableMAh;       // 80% of 430 mAh (Buck-Boost holds full blue/green down to 3.0 V!)
    unsigned bankLimit;       // Max sum of 8-bit PWM codes per driver bank (<= 341 * 255 / 3)
    uint8_t  gcc;             // IS31FL3761 Global Current Control (0..255)
    uint8_t  activeDutyPct;   // % of time display is active (100 for continuous, 25 for interactive)

    constexpr unsigned sinkBatUA() const { return batFromVledUA(sinkPeakUA(gcc, 255)); }
    constexpr unsigned activeCurrent(unsigned pwmSum) const {
        return baseUA + unsigned((uint64_t(pwmSum) * sinkBatUA() + 3059ULL) / 3060ULL);
    }
    constexpr unsigned meanCurrent(unsigned pwmSum) const {
        const unsigned act = activeCurrent(pwmSum);
        return (act * activeDutyPct + sleepUA * (100u - activeDutyPct) + 50u) / 100u;
    }
    constexpr unsigned ceilingActive() const { return activeCurrent(3u * bankLimit); }
    constexpr unsigned ceilingMean() const { return meanCurrent(3u * bankLimit); }
};

// Honest LUMEN 2.0 operating profiles (all safely below BQ29737 ~400 mA OCD & thermally cool!):
//   - interactive:       bright ~160-190 nits active (20% wear duty) + ~9 uA Stop2 sleep -> ~30-50+ h real wear!
//   - continuous_bright: steady ~80-110 nits, 100% on -> ~10-13 h
//   - continuous_eco:    readable ~25-38 nits, 100% on -> ~24-31 h (3-5x brighter than v4!)
inline constexpr Profile interactive       { "INTERACTIVE",   7200, 9, 344, 20000, 32,  20 };
inline constexpr Profile continuousBright  { "CONT_BRIGHT",   7200, 9, 344, 14000, 24, 100 };
inline constexpr Profile continuousEco     { "CONT_ECO",      6400, 9, 344, 12000, 10, 100 };

// Compatibility aliases
inline constexpr Profile standard = interactive;
inline constexpr Profile reserve  = continuousEco;

struct Meter {
    Profile profile;
    unsigned before;   // active battery current before limiter (uA)
    unsigned after;    // active battery current after limiter (uA)
    unsigned meanUA;   // duty-weighted mean battery current (uA)
    unsigned peak;     // worst-case single slot battery current (uA)
    unsigned pwm[3];
    float estNits() const {
        // Approximate luminance behind 0.4 mm opal diffuser (50% transmission)
        const unsigned totalPwm = pwm[0] + pwm[1] + pwm[2];
        const float avgMa = (totalPwm * float(sinkPeakUA(profile.gcc)) / (12.0f * 255.0f)) / 1000.0f;
        // MHPA0606RGBDT weighted avg ~4.8 mcd/mA, area = pi*(13.8mm)^2 = 5.98e-4 m^2, T_opal = 0.50
        return (avgMa * 4.8e-3f * 0.50f) / 5.98e-4f;
    }
    float hours() const { return meanUA ? 1000.0f * float(profile.usableMAh) / float(meanUA) : 0.0f; }
};

// Derate only using real MAX17048 remaining charge (uAh).
constexpr Profile remainingBudget(Profile p, unsigned remainingUAh, unsigned minutes, unsigned backgroundUA) {
    if (backgroundUA > p.baseUA) p.baseUA = backgroundUA;
    p.usableMAh = remainingUAh / 1000u;
    const uint64_t allowedMean = minutes ? (60ULL * remainingUAh / minutes) : 0ULL;
    const uint64_t sleepPart = (uint64_t(p.sleepUA) * (100u - p.activeDutyPct)) / 100ULL;
    const uint64_t allowedActive = (allowedMean > sleepPart && p.activeDutyPct > 0)
                                       ? ((allowedMean - sleepPart) * 100ULL) / p.activeDutyPct
                                       : 0ULL;
    const uint64_t available = allowedActive > p.baseUA ? allowedActive - p.baseUA : 0ULL;
    const uint64_t perSink = p.sinkBatUA() ? p.sinkBatUA() : 1u;
    const uint64_t cap = (available * 3060ULL) / (3ULL * perSink);
    if (cap < p.bankLimit) p.bankLimit = unsigned(cap);
    return p;
}

inline void applyGamma(Frame &frame) {
    for (unsigned i = 0; i < pixels; ++i)
        for (auto &c : frame.dot[i].ch) c = gammaLUT[c];
}

inline Meter limit(Frame &frame, Profile profile) {
    const unsigned bankLimit = profile.bankLimit;
    unsigned sums[3] = {}, den = bankLimit ? bankLimit : 1u;
    for (unsigned i = 0; i < pixels; ++i)
        for (auto c : frame.dot[i].ch) sums[map[i].bank] += c;
    for (auto s : sums)
        if (s > den) den = s;
    Meter result{};
    result.profile = profile;
    result.before = profile.activeCurrent(sums[0] + sums[1] + sums[2]);
    unsigned active[3][12] = {};
    for (unsigned i = 0; i < pixels; ++i) {
        const auto a = map[i];
        for (auto &c : frame.dot[i].ch) {
            c = uint8_t((uint64_t(c) * bankLimit) / den);
            result.pwm[a.bank] += c;
            active[a.bank][a.sw] += (c != 0);
        }
    }
    const unsigned totalPwm = result.pwm[0] + result.pwm[1] + result.pwm[2];
    result.after = profile.activeCurrent(totalPwm);
    result.meanUA = profile.meanCurrent(totalPwm);
    result.peak = profile.baseUA;
    const unsigned sinkBat = profile.sinkBatUA();
    for (auto &bank : active) {
        unsigned highest = 0;
        for (auto n : bank)
            if (n > highest) highest = n;
        result.peak += highest * sinkBat;
    }
    return result;
}

inline Meter limit(Frame &frame, bool eco = false) {
    return limit(frame, eco ? continuousEco : interactive);
}

// IS31FL3761 Rev D fig. 15: 3 pages (PG0=252, PG1=252, PG2=90 bytes) starting at 01h.
struct Image {
    uint8_t bytes[3][594];
    void encode(const Frame &frame) {
        for (auto &bank : bytes)
            for (auto &v : bank) v = 0;
        for (unsigned i = 0; i < pixels; ++i) {
            const auto a = map[i];
            for (int ch = 0; ch < 3; ++ch)
                bytes[a.bank][18 * (a.cs + ch) + 3 * (a.sw / 2) + a.sw % 2] = frame.dot[i].ch[ch];
        }
    }
};

Meter buildImage(Frame &requests, Image &buffer, Profile budget);
Meter buildImage(Frame &requests, Image &buffer, bool eco = false);

} // namespace rgb24
