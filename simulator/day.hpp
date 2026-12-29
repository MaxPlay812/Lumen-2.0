#pragma once
#include <cmath>
#include <cstdint>
#include "display.hpp"

// Self-contained procedural animation frame generator for LUMEN 2.0 (341 RGB circular disc).
namespace lumen::scenes {

enum class Mode : uint8_t {
    White = 0,
    Water,
    Waves,
    Clock,
    Heart,
    Ripple,
    Orbit,
    Count
};

inline const char *modeName(Mode m) {
    switch (m) {
        case Mode::White:  return "WHITE";
        case Mode::Water:  return "WATER";
        case Mode::Waves:  return "WAVES";
        case Mode::Clock:  return "CLOCK";
        case Mode::Heart:  return "HEART";
        case Mode::Ripple: return "RIPPLE";
        case Mode::Orbit:  return "ORBIT";
        default:           return "UNKNOWN";
    }
}

inline uint8_t clampU8(float v) {
    if (v <= 0.0f) return 0;
    if (v >= 255.0f) return 255;
    return uint8_t(v + 0.5f);
}

inline void renderFrame(Mode mode, float tSec, rgb24::Frame &out) {
    for (unsigned i = 0; i < rgb24::pixels; ++i) {
        const auto a = rgb24::map[i];
        const float x = (float(a.x) - 10.0f) / 10.0f;
        const float y = (float(a.y) - 10.0f) / 10.0f;
        const float r = std::hypot(x, y);
        const float ang = std::atan2(y, x);
        float rf = 0.0f, gf = 0.0f, bf = 0.0f;

        switch (mode) {
            case Mode::White:
                rf = gf = bf = 255.0f;
                break;
            case Mode::Water: {
                // Deep teal/cyan fluid slosh with bright surface crest
                const float crest = 0.18f * std::sin(3.2f * x + 2.4f * tSec) + 0.12f * std::cos(2.7f * y - 1.9f * tSec);
                const float h = (y + crest + 1.0f) * 0.5f;
                if (h > 0.35f) {
                    const float d = std::min(1.0f, (h - 0.35f) / 0.65f);
                    rf = 18.0f * (1.0f - d) + 12.0f;
                    gf = 160.0f * (1.0f - 0.55f * d) + 40.0f;
                    bf = 235.0f * (1.0f - 0.35f * d) + 20.0f;
                }
                const float foam = std::exp(-std::pow((h - 0.35f) * 14.0f, 2.0f));
                rf += 210.0f * foam;
                gf += 235.0f * foam;
                bf += 250.0f * foam;
                break;
            }
            case Mode::Waves: {
                const float w = 0.5f + 0.5f * std::sin(5.0f * x - 3.0f * tSec) * std::cos(4.0f * y + 2.0f * tSec);
                rf = 40.0f * w;
                gf = 180.0f * w + 25.0f;
                bf = 255.0f * (0.4f + 0.6f * w);
                break;
            }
            case Mode::Clock: {
                const float hourA = (tSec / 360.0f) * 6.283185f;
                const float minA  = (tSec / 60.0f) * 6.283185f;
                const float tick  = (std::fabs(r - 0.90f) < 0.08f && std::fabs(std::sin(ang * 6.0f)) < 0.14f) ? 1.0f : 0.0f;
                const float dh = std::fabs(std::sin(ang - hourA));
                const float dm = std::fabs(std::sin(ang - minA));
                const float hh = (r < 0.58f && dh < 0.14f && std::cos(ang - hourA) > 0.0f) ? 1.0f : 0.0f;
                const float mm = (r < 0.85f && dm < 0.09f && std::cos(ang - minA) > 0.0f) ? 1.0f : 0.0f;
                rf = 255.0f * tick + 240.0f * hh;
                gf = 180.0f * tick + 120.0f * hh + 230.0f * mm;
                bf = 90.0f * tick + 255.0f * mm;
                break;
            }
            case Mode::Heart: {
                const float beat = 0.72f + 0.14f * std::pow(0.5f + 0.5f * std::sin(5.8f * tSec), 4.0f);
                const float sx = x / beat, sy = -y / beat;
                const float f = std::pow(sx * sx + sy * sy - 0.45f, 3.0f) - sx * sx * sy * sy * sy;
                if (f < 0.0f) {
                    const float glow = std::min(1.0f, 0.55f + 0.45f * std::exp(-r * 1.4f));
                    rf = 255.0f * glow;
                    gf = 28.0f * glow;
                    bf = 64.0f * glow;
                }
                break;
            }
            case Mode::Ripple: {
                const float v = 0.5f + 0.5f * std::sin(11.0f * r - 5.0f * tSec);
                const float env = std::exp(-0.55f * r);
                rf = 20.0f * v * env;
                gf = 215.0f * v * env;
                bf = 255.0f * (0.25f + 0.75f * v) * env;
                break;
            }
            case Mode::Orbit: {
                for (int k = 0; k < 3; ++k) {
                    const float a0 = tSec * (1.5f + 0.6f * k) + k * 2.094395f;
                    const float rr = 0.35f + 0.22f * k;
                    const float d = std::hypot(x - rr * std::cos(a0), y - rr * std::sin(a0));
                    const float g = std::exp(-d * d * 28.0f);
                    rf += (k == 0 ? 255.0f : 40.0f) * g;
                    gf += (k == 1 ? 255.0f : 90.0f) * g;
                    bf += (k == 2 ? 255.0f : 120.0f) * g;
                }
                break;
            }
            default:
                break;
        }
        out.dot[i] = { { clampU8(rf), clampU8(gf), clampU8(bf) } };
    }
}

} // namespace lumen::scenes
