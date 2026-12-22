// Head angle from the accelerometer, and averages of it.
// + = the top of the head leans toward the room (same sign as NOD in hardware/cad/receiver_geometry.py).
#pragma once
#include <stdint.h>

typedef struct {
    float offset_x, gain_x;   // LSB, LSB/g
    float offset_z, gain_z;
    float zero_deg;           // reading when the head box is level
} tilt_calibration_t;

float tilt_degrees(const tilt_calibration_t *c, int16_t raw_x, int16_t raw_z);

typedef struct {
    uint32_t n;
    double deg, x, y, z;      // sums
    float lowest, highest;
} tilt_window_t;

void tilt_window_reset(tilt_window_t *w);
void tilt_window_add(tilt_window_t *w, float deg, const int16_t raw[3]);
