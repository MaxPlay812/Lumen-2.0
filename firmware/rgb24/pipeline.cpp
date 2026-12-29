#include "display.hpp"

// Host/target boundary. Caller owns buffer lifetime through SPI1 DMA completion.
namespace rgb24 {
Meter buildImage(Frame &requests, Image &buffer, bool eco) {
    return buildImage(requests, buffer, eco ? continuousEco : interactive);
}
Meter buildImage(Frame &requests, Image &buffer, Profile budget) {
    applyGamma(requests);
    auto estimate = limit(requests, budget);
    buffer.encode(requests);
    return estimate;
}
} // namespace rgb24
