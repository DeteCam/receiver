#include "tilt.h"
#include <math.h>
#include <string.h>

float tilt_degrees(const tilt_calibration_t *c, int16_t raw_x, int16_t raw_z) {
    float x = ((float)raw_x - c->offset_x) / c->gain_x;
    float z = ((float)raw_z - c->offset_z) / c->gain_z;
    // The sensor's x arrow points toward the room, so it points down when the head leans forward and reads negative.
    return atan2f(-x, z) * 57.2957795f - c->zero_deg;
}

void tilt_window_reset(tilt_window_t *w) { memset(w, 0, sizeof *w); }

void tilt_window_add(tilt_window_t *w, float deg, const int16_t raw[3]) {
    if (w->n == 0 || deg < w->lowest) w->lowest = deg;
    if (w->n == 0 || deg > w->highest) w->highest = deg;
    w->n++;
    w->deg += (double)deg;
    w->x += raw[0];
    w->y += raw[1];
    w->z += raw[2];
}
