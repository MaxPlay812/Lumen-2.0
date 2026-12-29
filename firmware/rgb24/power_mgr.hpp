#pragma once
#include <stdint.h>

// LUMEN 2.0 interactive power state machine:
//   Stop2Sleep (VLED_EN=0, ~9 uA) <-> ActiveBright (60 Hz) <-> Dim (30 s idle) -> Stop2Sleep (60 s idle)
namespace lumen::power {

enum class State : uint8_t { Stop2Sleep = 0, Active = 1, Dim = 2, Charging = 3, LowBattery = 4 };

struct Outputs {
    bool vledEnable;   // PA5 -> U9 TPS63802 EN
    bool ledDriversEn; // PB0 -> U1/U2/U8 SDB
    bool chargeEnable; // PA4 -> U5 CE_N (active low: true means drive LOW)
    uint8_t gccScale;  // 0..255 multiplier
};

class Manager {
public:
    static constexpr uint32_t DimAfterMs   = 30000u;
    static constexpr uint32_t SleepAfterMs = 60000u;
    static constexpr uint16_t LowSocTenths = 50u;   // 5.0%

    State state() const { return state_; }

    Outputs step(uint32_t nowMs, bool motionOrHall, bool chargerAttached, uint16_t socTenths) {
        if (motionOrHall) {
            lastEventMs_ = nowMs;
            if (state_ == State::Stop2Sleep || state_ == State::Dim) state_ = State::Active;
        }
        if (chargerAttached) {
            state_ = State::Charging;
        } else if (socTenths <= LowSocTenths) {
            state_ = State::LowBattery;
        } else if (state_ == State::Charging || state_ == State::LowBattery) {
            state_ = State::Active;
            lastEventMs_ = nowMs;
        } else {
            uint32_t idle = nowMs - lastEventMs_;
            if (idle >= SleepAfterMs) state_ = State::Stop2Sleep;
            else if (idle >= DimAfterMs) state_ = State::Dim;
        }

        switch (state_) {
            case State::Active:     return { true,  true,  true,  255 };
            case State::Dim:        return { true,  true,  true,  110 };
            case State::Charging:   return { true,  true,  true,   90 };
            case State::LowBattery: return { false, false, true,    0 };
            case State::Stop2Sleep:
            default:                return { false, false, true,    0 };
        }
    }

private:
    State    state_       = State::Active;
    uint32_t lastEventMs_ = 0;
};

} // namespace lumen::power
