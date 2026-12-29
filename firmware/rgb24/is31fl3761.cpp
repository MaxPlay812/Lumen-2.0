#include "is31fl3761.hpp"

namespace lumen::is31 {

bool writeReg(const SpiBus &bus, uint8_t bank, uint8_t page, uint8_t reg, uint8_t val) {
    uint8_t tx[3] = { uint8_t(SpiCmdWrite | (page & 0x0Fu)), reg, val };
    bus.csSelect(bus.ctx, bank, true);
    bool ok = bus.transfer(bus.ctx, tx, nullptr, 3);
    bus.csSelect(bus.ctx, bank, false);
    return ok;
}

bool readReg(const SpiBus &bus, uint8_t bank, uint8_t page, uint8_t reg, uint8_t &outVal) {
    uint8_t tx[3] = { uint8_t(SpiCmdRead | (page & 0x0Fu)), reg, 0x00u };
    uint8_t rx[3] = { 0, 0, 0 };
    bus.csSelect(bus.ctx, bank, true);
    bool ok = bus.transfer(bus.ctx, tx, rx, 3);
    bus.csSelect(bus.ctx, bank, false);
    if (ok) outVal = rx[2];
    return ok;
}

bool initAll(const SpiBus &bus, const BankConfig &cfg) {
    for (uint8_t b = 0; b < 3; ++b) {
        if (!writeReg(bus, b, PageConfig, RegReset, 0xAE)) return false;
        if (!writeReg(bus, b, PageConfig, RegConfig, 0x01)) return false;
        if (!writeReg(bus, b, PageConfig, RegGcc, cfg.gcc)) return false;
        if (!writeReg(bus, b, PageConfig, RegPwmFreq, cfg.lowFreqMode ? 0x08u : 0x00u)) return false;
        // Write per-channel white-balance scaling (SL) across all 33*12 slots on PageScale0
        uint8_t hdr[2] = { uint8_t(SpiCmdWrite | (PageScale0 & 0x0Fu)), 0x01u };
        bus.csSelect(bus.ctx, b, true);
        bool ok = bus.transfer(bus.ctx, hdr, nullptr, 2);
        for (int cs = 0; ok && cs < 33; ++cs) {
            uint8_t sl = (cs % 3 == 0) ? cfg.slR : (cs % 3 == 1) ? cfg.slG : cfg.slB;
            uint8_t row[12];
            for (int r = 0; r < 12; ++r) row[r] = sl;
            ok = bus.transfer(bus.ctx, row, nullptr, 12);
        }
        bus.csSelect(bus.ctx, b, false);
        if (!ok) return false;
    }
    return true;
}

bool uploadFrame(const SpiBus &bus, const rgb24::Image &img) {
    constexpr uint8_t pages[3]   = { PagePwm0, PagePwm1, PagePwm2 };
    constexpr size_t lengths[3]  = { 252, 252, 90 };
    constexpr size_t offsets[3]  = { 0, 252, 504 };
    for (uint8_t b = 0; b < 3; ++b) {
        for (int p = 0; p < 3; ++p) {
            uint8_t hdr[2] = { uint8_t(SpiCmdWrite | (pages[p] & 0x0Fu)), 0x01u };
            bus.csSelect(bus.ctx, b, true);
            bool ok = bus.transfer(bus.ctx, hdr, nullptr, 2);
            if (ok) ok = bus.transfer(bus.ctx, img.bytes[b] + offsets[p], nullptr, lengths[p]);
            bus.csSelect(bus.ctx, b, false);
            if (!ok) return false;
        }
        // Trigger PWM update register on Page 2 (0xFD <- 0x00)
        if (!writeReg(bus, b, PagePwm2, RegUpdate, 0x00)) return false;
    }
    return true;
}

bool verifyConfigReadback(const SpiBus &bus, const BankConfig &cfg) {
    for (uint8_t b = 0; b < 3; ++b) {
        uint8_t gcc = 0, mode = 0;
        if (!readReg(bus, b, PageConfig, RegGcc, gcc) || gcc != cfg.gcc) return false;
        if (!readReg(bus, b, PageConfig, RegConfig, mode) || (mode & 0x01u) != 0x01u) return false;
    }
    return true;
}

bool shutdownAll(const SpiBus &bus) {
    bool ok = true;
    for (uint8_t b = 0; b < 3; ++b)
        ok &= writeReg(bus, b, PageConfig, RegConfig, 0x00);
    return ok;
}

} // namespace lumen::is31
