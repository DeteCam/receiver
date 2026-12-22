#include "motor.h"
#include <stdlib.h>
#include "hardware/gpio.h"
#include "hardware/sync.h"
#include "hardware/timer.h"
#include "pico/stdlib.h"
#include "pins.h"
#include "step_profile.h"

// The driver's quiet mode tunes itself while it stands still at full current. That needs one step and then more than
// 130 ms (TMC2209 datasheet 6.1), so every time the driver is switched on the first step is followed by a pause.
#define WAKE_PAUSE_US 150000u

static uint alarm_num;
static step_profile_t profile;
static volatile bool moving;
static volatile uint32_t steps_done;     // steps of `profile` already taken
static volatile uint32_t wake_steps;     // 1 if the wake-up step was taken, not part of `profile`
static bool forward;
static uint64_t next_step_us;

void motor_safe_pins(void) {
    gpio_init(PIN_MOTOR_EN);
    gpio_put(PIN_MOTOR_EN, 1);
    gpio_set_dir(PIN_MOTOR_EN, GPIO_OUT);
    gpio_init(PIN_MOTOR_STEP);
    gpio_set_dir(PIN_MOTOR_STEP, GPIO_OUT);
    gpio_init(PIN_MOTOR_DIR);
    gpio_set_dir(PIN_MOTOR_DIR, GPIO_OUT);
}

static void pulse(void) {
    gpio_put(PIN_MOTOR_STEP, 1);
    busy_wait_us_32(2);
    gpio_put(PIN_MOTOR_STEP, 0);
}

static void on_alarm(uint alarm) {
    while (moving) {
        pulse();
        steps_done++;
        if (steps_done >= profile.total) {
            moving = false;
            return;
        }
        next_step_us += (uint64_t)step_profile_interval_us(&profile, steps_done + 1u);
        if (!hardware_alarm_set_target(alarm, from_us_since_boot(next_step_us))) return;
        next_step_us = time_us_64();     // already late: go on from now instead of rushing to catch up
    }
}

void motor_begin(void) {
    alarm_num = (uint)hardware_alarm_claim_unused(true);
    hardware_alarm_set_callback(alarm_num, on_alarm);
}

void motor_power(bool on) {
    if (!on) {
        uint32_t irq = save_and_disable_interrupts();
        moving = false;
        restore_interrupts(irq);
    }
    gpio_put(PIN_MOTOR_EN, !on);
}

bool motor_powered(void) { return !gpio_get_out_level(PIN_MOTOR_EN); }

void motor_move(int32_t steps, bool invert, float accel, float speed) {
    if (moving) return;
    forward = steps > 0;
    steps_done = 0;
    wake_steps = 0;
    if (steps == 0) return;
    uint32_t total = (uint32_t)abs(steps);
    uint32_t pause = 0;
    gpio_put(PIN_MOTOR_DIR, forward != invert);
    if (!motor_powered()) {
        motor_power(true);
        busy_wait_us_32(100);
        pulse();
        wake_steps = 1;
        pause = WAKE_PAUSE_US;
        if (--total == 0) return;
    }
    step_profile_init(&profile, total, accel, speed);
    moving = true;
    next_step_us = time_us_64() + pause + (uint64_t)step_profile_interval_us(&profile, 1);
    hardware_alarm_set_target(alarm_num, from_us_since_boot(next_step_us));
}

void motor_slow_down(void) {
    uint32_t irq = save_and_disable_interrupts();
    if (moving) {
        step_profile_stop(&profile, steps_done);
        if (steps_done >= profile.total) moving = false;
    }
    restore_interrupts(irq);
}

bool motor_moving(void) { return moving; }

int32_t motor_steps_done(void) {
    uint32_t irq = save_and_disable_interrupts();
    int32_t n = (int32_t)(steps_done + wake_steps);
    restore_interrupts(irq);
    return forward ? n : -n;
}
