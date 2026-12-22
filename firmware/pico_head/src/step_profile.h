// Speed profile of one move: constant acceleration, constant speed, constant deceleration.
#pragma once
#include <stdint.h>

typedef struct {
    float accel;      // steps/s^2
    float speed;      // top speed, steps/s
    uint32_t total;   // steps in the move
    uint32_t ramp;    // steps needed to reach the top speed
} step_profile_t;

void step_profile_init(step_profile_t *p, uint32_t total, float accel, float speed);

// Time from step k-1 to step k in microseconds, k = 1..total.
float step_profile_interval_us(const step_profile_t *p, uint32_t k);

// Shortens the move so that it slows down from where it is now. `done` = steps already taken.
void step_profile_stop(step_profile_t *p, uint32_t done);
