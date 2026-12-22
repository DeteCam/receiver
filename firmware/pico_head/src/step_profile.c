#include "step_profile.h"
#include <math.h>

static uint32_t min_u32(uint32_t a, uint32_t b) { return a < b ? a : b; }

void step_profile_init(step_profile_t *p, uint32_t total, float accel, float speed) {
    p->accel = accel;
    p->speed = speed;
    p->total = total;
    p->ramp = (uint32_t)(speed * speed / (2.0f * accel));
}

float step_profile_interval_us(const step_profile_t *p, uint32_t k) {
    // Steps from the nearer end of the move: the slow-down mirrors the speed-up.
    uint32_t j = min_u32(k, p->total - k + 1u);
    if (j > p->ramp) return 1e6f / p->speed;
    // Step j is reached at sqrt(2 j / a). This form of the difference does not lose digits when j is large.
    float unit = sqrtf(2.0f / p->accel);
    return 1e6f * unit / (sqrtf((float)j) + sqrtf((float)(j - 1u)));
}

void step_profile_stop(step_profile_t *p, uint32_t done) {
    uint32_t slow_down = min_u32(done, p->ramp);
    p->total = min_u32(p->total, done + slow_down);
}
