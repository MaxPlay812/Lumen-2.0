#pragma once
#include <stdint.h>

// ADXL362 3-axis ultra-low-power SPI accelerometer driver header (shared SPI1).
namespace lumen::adxl362 {

inline constexpr uint8_t CmdWriteReg   = 0x0A;
inline constexpr uint8_t CmdReadReg    = 0x0B;
inline constexpr uint8_t RegDevIdAd    = 0x00; // expects 0xAD
inline constexpr uint8_t RegPartId     = 0x02; // expects 0xF2
inline constexpr uint8_t RegXDataL     = 0x0E;
inline constexpr uint8_t RegSoftReset  = 0x1F; // write 0x52
inline constexpr uint8_t RegThreshActL = 0x20;
inline constexpr uint8_t RegActInact   = 0x27;
inline constexpr uint8_t RegIntMap1    = 0x2A;
inline constexpr uint8_t RegPowerCtl   = 0x2D;

struct Sample { int16_t x, y, z; };

// Convert raw 12-bit +/-2g sample to mg (1 mg/LSB at +/-2g range).
constexpr int32_t rawToMg(int16_t raw) { return int32_t(raw); }

} // namespace lumen::adxl362
