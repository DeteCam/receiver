// Nod motor through the TMC2209 (STEP, DIR, EN). Steps come from a timer interrupt.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define MOTOR_STEPS_PER_TURN 1600u   // 200 full steps x 8 (MS1 and MS2 are left open)

void motor_safe_pins(void);          // first thing in main(): driver off, STEP low
void motor_begin(void);
void motor_power(bool on);           // off also ends a move at once
bool motor_powered(void);
void motor_move(int32_t steps, bool invert, float accel, float speed);   // steps/s^2, steps/s
void motor_slow_down(void);          // ends the move early, but not abruptly
bool motor_moving(void);
int32_t motor_steps_done(void);      // signed, since the last motor_move()
