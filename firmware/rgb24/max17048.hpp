#pragma once
#include <stdint.h>

// MAX17048G+T10 I2C1 ModelGauge fuel gauge register map & unit conversions.
namespace lumen::max17048 {

inline constexpr uint8_t Addr7Bit     = 0x36;
inline constexpr uint8_t RegVcell     = 0x02; // 78.125 uV / LSB
inline constexpr uint8_t RegSoc       = 0x04; // 1/256 % / LSB
inline constexpr uint8_t RegMode      = 0x06;
inline constexpr uint8_t RegVersion   = 0x08;
inline constexpr uint8_t RegConfig    = 0x0C; // ATHD = 32 - pct (low-SoC alert)
inline constexpr uint8_t RegCommand   = 0xFE; // 0x5400 POR

constexpr unsigned vcellRawToMv(uint16_t raw) {
    return unsigned((uint64_t(raw) * 78125ULL) / 1000000ULL);
}
constexpr unsigned socRawToTenthsPct(uint16_t raw) {
    return unsigned((uint64_t(raw) * 10ULL) / 256ULL);
}
constexpr unsigned remainingUAh(uint16_t socRaw, unsigned usableMAh = 344) {
    return unsigned((uint64_t(socRaw) * usableMAh * 1000ULL) / (256ULL * 100ULL));
}

} // namespace lumen::max17048
