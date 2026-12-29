#pragma once
#include <stdint.h>

// LUMEN 2.0 (RGB24 v5 · 4HDI-32) — STM32L432KCU6 (UFQFPN-32) pin map & board constants.
// Generated to match hardware/RGB/day/host.py & power.py exactly.
namespace lumen::board {

enum class Port : uint8_t { A = 0, B = 1, C = 2 };

struct Pin {
    Port port;
    uint8_t num;
};

// Shared SPI1 bus: all 4 slaves (U1, U2, U8, U4) share SCK/MISO/MOSI (IS31FL3761 MISO is Hi-Z when CS high)
inline constexpr Pin Spi1Sck   { Port::B, 3 };   // Pin 26, AF5
inline constexpr Pin Spi1Miso  { Port::B, 4 };   // Pin 27, AF5 (shared across U1/U2/U8/U4)
inline constexpr Pin Spi1Mosi  { Port::B, 5 };   // Pin 28, AF5

// SPI chip selects (active low, external 47k pull-ups to VIO)
inline constexpr Pin CsBankA   { Port::A, 7 };   // Pin 13 -> U1.6 (NCS_A)
inline constexpr Pin CsBankB   { Port::A, 8 };   // Pin 18 -> U2.6 (NCS_B)
inline constexpr Pin CsBankC   { Port::A, 6 };   // Pin 12 -> U8.6 (NCS_C)
inline constexpr Pin CsAccel   { Port::A, 15 };  // Pin 25 -> U4.8 (ACC_CS)

// I2C1 bus -> MAX17048G+T10 fuel gauge (4k7 pull-ups to VIO)
inline constexpr Pin I2c1Scl   { Port::B, 6 };   // Pin 29, AF4 -> U10.7
inline constexpr Pin I2c1Sda   { Port::B, 7 };   // Pin 30, AF4 -> U10.8
inline constexpr Pin FgAlert   { Port::A, 1 };   // Pin 7  <- U10.5 (open-drain, 100k pull-up R33)

// Power & control
inline constexpr Pin VledEn    { Port::A, 5 };   // Pin 11 -> U9.1 TPS63802 EN (100k pull-down R32)
inline constexpr Pin LedEn     { Port::B, 0 };   // Pin 14 -> U1/U2/U8.9 SDB (100k pull-down R5)
inline constexpr Pin ChgCeN    { Port::A, 4 };   // Pin 10 -> U5.4 CE_N (10k pull-down R10 => autonomous charge!)
inline constexpr Pin ChgStat1  { Port::A, 2 };   // Pin 8  <- U5.9 (15k pull-up R11)
inline constexpr Pin ChgStat2  { Port::A, 3 };   // Pin 9  <- U5.3 (15k pull-up R12)

// Wake inputs
inline constexpr Pin HallWkup  { Port::A, 0 };   // Pin 6  <- U11.2 DRV5032FADBZR (WKUP1)
inline constexpr Pin AccInt1   { Port::B, 1 };   // Pin 15 <- U4.11 ADXL362 INT1

// Board electrical parameters
inline constexpr uint32_t VledMv        = 3900;   // TPS63802 regulated output (R27=680k, R28=100k, Vfb=0.50V)
inline constexpr uint32_t VioMv         = 2800;   // TPS7A0228 LDO output
inline constexpr uint32_t BatNominalMv  = 3700;   // LiPo nominal plateau
inline constexpr uint32_t BatMaxMv      = 4200;   // BQ25185 R9=18k -> 4.20V / ILIM500
inline constexpr uint32_t BatChargeMa   = 200;    // BQ25185 R8=1k5 -> 300/1500 = 200 mA
inline constexpr uint32_t BatRatedMah   = 430;    // LPR653027 rated capacity
inline constexpr uint32_t BatUsableMah  = 344;    // 80% usable capacity (Buck-Boost holds VLED to 3.0V!)
inline constexpr uint32_t RisetOhms     = 15000;  // IS31FL3761 R_ISET (in-spec 20 mA max sink)
inline constexpr uint8_t  Max17048Addr7 = 0x36;   // 7-bit I2C address

} // namespace lumen::board
