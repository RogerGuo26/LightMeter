#ifndef LIGHTMETER_METER_H
#define LIGHTMETER_METER_H

#include <float.h>
#include <stdbool.h>
#include <stdint.h>

// DTS, TI SBOS993A eq. 6. A direct-ray estimate for the assembled window,
// not a calibration. A measured +1 EV brightness correction doubles gain.
#define DTS_LUX_PER_CODE 0.0004375f
#define REFLECTED_K 12.5f
#define WINDOW_SR 0.08176f
#ifndef LIGHT_CAL_GAIN
#define LIGHT_CAL_GAIN 1.0f
#endif
#define OPT_MAX_CODES (0xfffffUL << 8)
#define MIN_USABLE_CODES 160u // Provisional 0.070 lx floor at 50 ms, see protocol.

typedef struct {
    uint32_t usec;
    const char *label;
} Shutter;

static const Shutter shutters[] = {
    {125, "8000"}, {250, "4000"}, {500, "2000"}, {1000, "1000"},
    {2000, "500"}, {4000, "250"}, {8000, "125"}, {16667, "60"},
    {33333, "30"}, {66667, "15"}, {125000, "8"}, {250000, "4"},
    {500000, "2"}, {1000000, "1s"}, {2000000, "2s"}, {4000000, "4s"},
    {8000000, "8s"}, {15000000, "15s"}, {30000000, "30s"}
};

static inline uint8_t parity(uint32_t value)
{
    value ^= value >> 16;
    value ^= value >> 8;
    value ^= value >> 4;
    return (uint8_t)((0x6996u >> (value & 0x0fu)) & 1u);
}

static inline bool decode_opt4001(const uint8_t data[4], uint32_t *codes)
{
    if (!data || !codes) {
        return false;
    }
    uint32_t word = ((uint32_t)data[0] << 24) | ((uint32_t)data[1] << 16)
                  | ((uint32_t)data[2] << 8) | data[3];
    uint8_t exponent = (uint8_t)(data[0] >> 4);
    uint8_t crc = (uint8_t)(parity(word & 0xfffffff0UL)
                | (parity(word & 0xaaaaaaa0UL) << 1)
                | (parity(word & 0x88888880UL) << 2)
                | (parity(word & 0x08080800UL) << 3));
    if (exponent > 8u || crc != (data[3] & 0x0fu)) {
        return false;
    }
    *codes = ((word >> 8) & 0xfffffUL) << exponent;
    return true;
}

// t = K*N^2/(S*L), where L is inferred from sensor-plane illuminance.
// Caller handles dark samples separately. Zero means invalid input here.
static inline float exposure_us(uint32_t codes, uint16_t aperture10, uint16_t iso)
{
    if (!codes || codes > OPT_MAX_CODES || !aperture10 || !iso || !(LIGHT_CAL_GAIN > 0.0f)) {
        return 0.0f;
    }
    return (10000.0f * REFLECTED_K * WINDOW_SR) * aperture10 * aperture10
         / ((float)codes * DTS_LUX_PER_CODE * iso * LIGHT_CAL_GAIN);
}

static inline const char *shutter_label(float usec)
{
    if (!(usec > 0.0f && usec <= FLT_MAX)) {
        return "ERR";
    }
    uint8_t last = (uint8_t)(sizeof(shutters) / sizeof(shutters[0]) - 1u);
    if (usec < (float)shutters[0].usec) {
        return "HI";
    }
    if (usec > (float)shutters[last].usec) {
        return "LO";
    }
    // The geometric midpoint is the halfway point in exposure stops.
    float squared = usec * usec;
    for (uint8_t i = 0; i < last; ++i) {
        if (squared <= (float)shutters[i].usec * (float)shutters[i + 1u].usec) {
            return shutters[i].label;
        }
    }
    return shutters[last].label;
}

static inline const char *choose_shutter(uint32_t codes, uint16_t aperture10, uint16_t iso)
{
    if (!aperture10 || !iso) {
        return "ERR";
    }
    return codes < MIN_USABLE_CODES ? "LO" : shutter_label(exposure_us(codes, aperture10, iso));
}

// Omit the increment at a limit, but always allow movement back from it.
static inline int8_t add_step(int8_t count, int8_t step)
{
    if ((count >= 127 && step > 0) || (count <= -127 && step < 0)) {
        return count;
    }
    return (int8_t)(count + step);
}

static inline int8_t quadrature_step(uint8_t current, uint8_t *previous, int8_t *edges)
{
    static const int8_t transitions[] = {
         0,  1, -1,  0, -1,  0,  0,  1,
         1,  0,  0, -1,  0, -1,  1,  0
    };
    if (current > 3u || *previous > 3u || (current ^ *previous) == 3u) {
        *edges = 0;
    } else {
        *edges += transitions[(*previous << 2) | current];
    }
    *previous = current;
    if (*edges == 4 || *edges == -4) {
        int8_t step = *edges > 0 ? 1 : -1;
        *edges = 0;
        return step;
    }
    return 0;
}

#endif
