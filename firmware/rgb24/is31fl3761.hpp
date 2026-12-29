#pragma once
#include <stddef.h>
#include <stdint.h>
#include "display.hpp"

// IS31FL3761 33x12 LED Matrix Driver — official SPI protocol (12 MHz max, shared MISO Hi-Z).
// SPI frame format: [CmdByte] [RegAddr] [Data...]
//   CmdByte = (R/W << 7) | (0b011 << 4) | (Page & 0x0F)
//     Write Page P: 0x30 | P    Read Page P: 0xB0 | P
namespace lumen::is31 {

inline constexpr uint8_t SpiCmdWrite  = 0x30; // D7=0, D6:D4=011
inline constexpr uint8_t SpiCmdRead   = 0xB0; // D7=1, D6:D4=011

inline constexpr uint8_t PagePwm0     = 0x00; // CS1..CS14 PWM (0x01..0xFC, 252 B)
inline constexpr uint8_t PagePwm1     = 0x01; // CS15..CS28 PWM (0x01..0xFC, 252 B)
inline constexpr uint8_t PagePwm2     = 0x02; // CS29..CS33 PWM (0x01..0x5A, 90 B) + function regs
inline constexpr uint8_t PageScale0   = 0x03; // Scaling / open-short regs
inline constexpr uint8_t PageConfig   = 0x04; // Function registers

// Function / configuration registers (consult Rev D datasheet table before bring-up)
inline constexpr uint8_t RegConfig    = 0x00; // [SSD, ..., SWS]
inline constexpr uint8_t RegGcc       = 0x01; // Global Current Control (0..255)
inline constexpr uint8_t RegPwmFreq   = 0x36; // PFS & LFM
inline constexpr uint8_t RegReset     = 0x3F; // Write 0xAE to reset
inline constexpr uint8_t RegUpdate    = 0xFD; // Write 0x00 to latch PWM frame

struct SpiBus {
    void *ctx;
    void (*csSelect)(void *ctx, uint8_t bank, bool active);
    bool (*transfer)(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len);
};

struct BankConfig {
    uint8_t gcc;
    bool    lowFreqMode;
    uint8_t slR;
    uint8_t slG;
    uint8_t slB;
};

bool writeReg(const SpiBus &bus, uint8_t bank, uint8_t page, uint8_t reg, uint8_t val);
bool readReg(const SpiBus &bus, uint8_t bank, uint8_t page, uint8_t reg, uint8_t &outVal);
bool initAll(const SpiBus &bus, const BankConfig &cfg);
bool uploadFrame(const SpiBus &bus, const rgb24::Image &img);
bool verifyConfigReadback(const SpiBus &bus, const BankConfig &cfg);
bool shutdownAll(const SpiBus &bus);

} // namespace lumen::is31
