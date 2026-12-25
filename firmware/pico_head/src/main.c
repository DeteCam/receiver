// Receiver head controller on a Raspberry Pi Pico H: antenna switch, nod motor, nod angle.
// The host (CM4) sends text lines over USB serial. The command list is in firmware/README.md.
//
// Safe state: motor driver off, all antenna ports off. It holds from the first lines of main(), after a restart, and
// whenever the host goes quiet or closes the port.
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "hardware/adc.h"
#include "hardware/gpio.h"
#include "hardware/watchdog.h"
#include "pico/bootrom.h"
#include "pico/stdlib.h"
#include "pico/unique_id.h"
#include "adxl345.h"
#include "motor.h"
#include "pins.h"
#include "settings.h"
#include "switch_table.h"
#include "tilt.h"

#define FIRMWARE_VERSION "0.2.0"
#define PROTOCOL_VERSION 1
#define WATCHDOG_MS 1000u

#define TARGET_LIMIT_DEG 40.0f   // clearances and the spring were designed for +-40 degrees (assembly steps, G2)
#define CUT_OFF_DEG 45.0f        // a move that is measured beyond this is cut off
#define TRACK_LIMIT_DEG 6.0f     // largest difference between measured angle and counted steps during a move
#define ARRIVED_DEG 0.5f         // a nod that stops further away than this gets another move
#define NOD_MOVES 3u
#define JOG_LIMIT_DEG 360.0f

#define RECENT_READINGS 32u      // 0.16 s
#define TRACK_READINGS 16u
// After the last step the driver goes on holding the motor for this long. By then all RECENT_READINGS were taken with
// the motor at rest, so their average tells whether the head arrived; then the driver is switched off. This is not a
// pause for vibration to die down: "nod done" is sent at the moment the driver goes off.
#define SETTLE_US 180000u
#define SENSOR_POLL_US 10000u
#define SENSOR_SILENT_US 100000u
#define SENSOR_RETRY_US 500000u

typedef enum { JOB_NONE, JOB_NOD, JOB_JOG } job_kind_t;

static settings_t settings;
static bool settings_saved;

static uint32_t switch_state;
static uint32_t switch_pads;     // levels read back from the pins, to find a shorted or bridged wire
static uint32_t switch_changes;  // running number of the last change, so that the host can see that it missed none
static uint64_t switch_us;       // when the lines changed; the host pairs packets with antennas by this time

static bool sensor_ok;
static uint64_t sensor_next_us, sensor_heard_us;
static float recent[RECENT_READINGS];
static uint32_t recent_count;
static tilt_window_t state_window;   // since the last "sw"
static tilt_window_t asked_window;   // since the last "ang"

static struct {
    job_kind_t kind;
    bool stopping;
    float start_deg, target_deg;
    uint32_t moves;
    uint64_t settled_us;
} job;
static bool hold;                    // keep the driver on after a move
static const char *fault = "none";

static bool host_active;
static uint64_t host_heard_us;
static uint32_t host_losses;

static char tag[16];                 // "#12 " of the command being answered, or empty

#define REPLY(format, ...) printf("%s" format "\n", tag, ##__VA_ARGS__)
#define NOTICE(format, ...) printf("! " format " t=%llu\n", ##__VA_ARGS__, time_us_64())

// ---------------------------------------------------------------- outputs

static void switch_apply(uint32_t state, uint32_t levels) {
    // All nine lines change together: one at a time, another port would open for a moment.
    gpio_put_masked(SWITCH_PIN_MASK, levels);
    switch_us = time_us_64();
    switch_state = state;
    switch_changes++;
    busy_wait_us_32(2);
    switch_pads = gpio_get_all() & SWITCH_PIN_MASK;
}

static void switch_off(void) { switch_apply(SWITCH_ALL_OFF, switch_levels(SWITCH_ALL_OFF)); }

static void print_switch(void) {
    printf("t=%llu seq=%lu sw=%lu pads=0x%03lx", switch_us, (unsigned long)switch_changes,
           (unsigned long)switch_state, (unsigned long)switch_pads);
}

static void switch_safe_pins(void) {
    gpio_init_mask(SWITCH_PIN_MASK);
    gpio_put_masked(SWITCH_PIN_MASK, switch_levels(SWITCH_ALL_OFF));
    gpio_set_dir_out_masked(SWITCH_PIN_MASK);
    switch_off();
    switch_changes = 0;
}

static void led_update(uint64_t now) {
    bool lit = host_active;                                            // steady: a host is talking to us
    if (strcmp(fault, "none") != 0) lit = (now / 100000u) % 2u == 0;   // fast blink: a move was cut off
    else if (!host_active) lit = (now / 500000u) % 2u == 0;            // slow blink: running, no host
    gpio_put(PIN_LED, lit);
}

// ---------------------------------------------------------------- angle

static float recent_mean(uint32_t n) {
    float sum = 0;
    for (uint32_t i = 1; i <= n; i++) sum += recent[(recent_count - i) % RECENT_READINGS];
    return sum / (float)n;
}

static bool angle_ready(void) { return sensor_ok && recent_count >= RECENT_READINGS; }

static void angle_restart(void) {
    recent_count = 0;
    tilt_window_reset(&state_window);
    tilt_window_reset(&asked_window);
}

static float steps_per_degree(void) {
    return settings.value[SET_GEAR] * (float)MOTOR_STEPS_PER_TURN / 360.0f;
}

static void cut_off(const char *reason) {
    motor_power(false);
    fault = reason;
    NOTICE("fault %s", reason);
    job.kind = JOB_NONE;
}

static void watch_move(void) {
    if (!motor_moving() || recent_count < TRACK_READINGS) return;
    float deg = recent_mean(TRACK_READINGS);
    if (fabsf(deg) > CUT_OFF_DEG && fabsf(deg) > fabsf(job.start_deg) + 1.0f) {
        cut_off("limit");
    } else {
        float moved = deg - job.start_deg;
        float counted = (float)motor_steps_done() / steps_per_degree();
        if (job.kind == JOB_JOG) {   // a jog is how the direction is found out, so only the amount can be compared
            moved = fabsf(moved);
            counted = fabsf(counted);
        }
        if (fabsf(moved - counted) > TRACK_LIMIT_DEG) cut_off("track");   // stuck, wrong way, or a frozen sensor
    }
}

static void sensor_lost(uint64_t now) {
    sensor_ok = false;
    sensor_next_us = now + SENSOR_RETRY_US;
    angle_restart();
    NOTICE("sensor lost");
    if (job.kind != JOB_NONE) cut_off("sensor");
}

static void sensor_collect(uint64_t now) {
    int16_t raw[RECENT_READINGS][3];
    int n = adxl345_read(raw, RECENT_READINGS);
    if (n > 0) sensor_heard_us = now;
    if (n < 0 || now - sensor_heard_us > SENSOR_SILENT_US) {
        sensor_lost(now);
        return;
    }
    const tilt_calibration_t calibration = {
        .offset_x = settings.value[SET_OFFSET_X], .gain_x = settings.value[SET_GAIN_X],
        .offset_z = settings.value[SET_OFFSET_Z], .gain_z = settings.value[SET_GAIN_Z],
        .zero_deg = settings.value[SET_ZERO],
    };
    for (int i = 0; i < n; i++) {
        float deg = tilt_degrees(&calibration, raw[i][0], raw[i][2]);
        recent[recent_count++ % RECENT_READINGS] = deg;
        tilt_window_add(&state_window, deg, raw[i]);
        tilt_window_add(&asked_window, deg, raw[i]);
        watch_move();
    }
}

static void sensor_update(uint64_t now) {
    if (now < sensor_next_us) return;
    sensor_next_us = now + SENSOR_POLL_US;
    if (sensor_ok) {
        sensor_collect(now);
    } else {
        sensor_ok = adxl345_begin();
        sensor_heard_us = now;
        if (sensor_ok) NOTICE("sensor found");
        else sensor_next_us = now + SENSOR_RETRY_US;
    }
}

// ---------------------------------------------------------------- moves

static void move_by(float deg) {
    float per_degree = steps_per_degree();
    float accel = settings.value[SET_ACCEL] * 57.2957795f * per_degree;
    motor_move((int32_t)lroundf(deg * per_degree), settings.value[SET_DIRECTION] < 0, accel,
               settings.value[SET_SPEED] * per_degree);
}

static void job_start(job_kind_t kind, float target_deg, float by_deg) {
    job.kind = kind;
    job.stopping = false;
    job.start_deg = recent_mean(RECENT_READINGS);
    job.target_deg = target_deg;
    job.moves = 1;
    job.settled_us = time_us_64() + SETTLE_US;
    move_by(by_deg);
}

static void job_update(uint64_t now) {
    if (job.kind == JOB_NONE) return;
    if (motor_moving()) {
        job.settled_us = now + SETTLE_US;
        return;
    }
    if (job.stopping) {
        if (!hold) motor_power(false);
        job.kind = JOB_NONE;
        NOTICE("stopped steps=%ld", (long)motor_steps_done());
        return;
    }
    if (now < job.settled_us || !angle_ready()) return;
    float deg = recent_mean(RECENT_READINGS);
    if (job.kind == JOB_NOD) {
        float missing = job.target_deg - deg;
        if (fabsf(missing) > ARRIVED_DEG && job.moves < NOD_MOVES) {
            job.start_deg = deg;
            job.moves++;
            move_by(missing);
            return;
        }
        if (!hold) motor_power(false);
        NOTICE("nod %s deg=%.2f target=%.2f moves=%lu", fabsf(missing) > ARRIVED_DEG ? "missed" : "done",
               (double)deg, (double)job.target_deg, (unsigned long)job.moves);
    } else {
        if (!hold) motor_power(false);
        NOTICE("jog done steps=%ld from=%.2f deg=%.2f", (long)motor_steps_done(), (double)job.start_deg, (double)deg);
    }
    job.kind = JOB_NONE;
}

static void job_stop(void) {
    hold = false;
    if (job.kind == JOB_NONE) {
        motor_power(false);
        return;
    }
    job.stopping = true;
    motor_slow_down();
}

// ---------------------------------------------------------------- commands

static bool number(const char *text, float *out) {
    char *end;
    *out = strtof(text, &end);
    return end != text && *end == '\0' && isfinite(*out);
}

static bool whole_number(const char *text, uint32_t limit, uint32_t *out) {
    char *end;
    if (!isdigit((unsigned char)text[0])) return false;
    unsigned long value = strtoul(text, &end, 0);
    *out = (uint32_t)value;
    return *end == '\0' && value < limit;
}

static void print_window(const tilt_window_t *w) {
    printf(" n=%lu", (unsigned long)w->n);
    if (w->n == 0) return;
    printf(" deg=%.3f lo=%.2f hi=%.2f", w->deg / w->n, (double)w->lowest, (double)w->highest);
}

static void cmd_ping(char **arg) {
    (void)arg;
    REPLY("ok t=%llu", time_us_64());
}

static void cmd_id(char **arg) {
    (void)arg;
    char board[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    pico_get_unique_board_id_string(board, sizeof board);
    REPLY("ok name=detecam-head fw=%s proto=%d board=%s restart=%s", FIRMWARE_VERSION, PROTOCOL_VERSION, board,
          watchdog_enable_caused_reboot() ? "watchdog" : "power");
}

// The mean voltage at one input of the converter. The first readings after a change of input still hold some of the last
// one. The motor may be turning, so it takes less than a sensor reading (5 ms) does.
static float analog_volts(unsigned input) {
    uint32_t sum = 0;
    adc_select_input(input);
    for (unsigned i = 0; i < 16u; i++) (void)adc_read();
    for (unsigned i = 0; i < 256u; i++) sum += adc_read();
    return (float)sum * 3.3f / (256.0f * 4096.0f);
}

static float chip_temperature(void) {
    return 27.0f - (analog_volts(4) - 0.706f) / 0.001721f;   // RP2040 datasheet 4.9.5
}

static void cmd_stat(char **arg) {
    (void)arg;
    printf("%sok now=%llu ", tag, time_us_64());
    print_switch();
    printf(" motor=%s hold=%d", job.kind != JOB_NONE ? "busy" : motor_powered() ? "on" : "off", hold);
    printf(" sensor=0x%02x", sensor_ok ? adxl345_address() : 0);
    if (angle_ready()) printf(" deg=%.2f", (double)recent_mean(RECENT_READINGS));
    printf(" fault=%s lost=%lu temp=%.1f\n", fault, (unsigned long)host_losses, (double)chip_temperature());
}

// The two loose wires that make the Pico a meter on the bench. Looking for a connection, one of them pulls down and the
// other is pulled up by the 50 to 80 kohm in the chip: it reads near 0 V if they meet. It stays like that between two
// readings, so that a capacitor behind them charges and does not look like a connection for longer than a moment.
static void meter_leads(bool looking) {
    gpio_put(PIN_METER_LOW, 0);
    gpio_set_dir(PIN_METER_LOW, looking);
    gpio_set_pulls(PIN_METER, looking, false);
    if (looking) sleep_us(200);
}

static void cmd_touch(char **arg) {
    (void)arg;
    meter_leads(true);
    REPLY("ok pin=%.3f", (double)analog_volts(PIN_METER - 26u));
}

// The Pico as a voltmeter: the wire on PIN_METER, and its own supply.
static void cmd_volt(char **arg) {
    (void)arg;
    meter_leads(false);
    float pin = analog_volts(PIN_METER - 26u), supply = 3.0f * analog_volts(PIN_SUPPLY - 26u);
    REPLY("ok pin=%.3f supply=%.2f", (double)pin, (double)supply);
}

// Every change is reported once, with its time: here if the host asked for it, as "! switch" if it did not.
static void switch_and_reply(uint32_t state, uint32_t levels) {
    uint32_t before = switch_state;
    switch_apply(state, levels);
    // The readings that were waiting in the sensor belong to the state that just ended.
    if (sensor_ok) sensor_collect(time_us_64());
    printf("%sok ", tag);
    print_switch();
    printf(" before=%lu", (unsigned long)before);
    print_window(&state_window);
    printf("\n");
    tilt_window_reset(&state_window);
}

static void cmd_sw(char **arg) {
    uint32_t state;
    if (!whole_number(arg[0], SWITCH_STATES, &state)) REPLY("err value 0..16");
    else switch_and_reply(state, switch_levels(state));
}

static void cmd_swbits(char **arg) {
    uint32_t levels;
    if (!whole_number(arg[0], SWITCH_PIN_MASK + 1u, &levels) || (levels & ~SWITCH_PIN_MASK) != 0) {
        REPLY("err value 0x000..0x7fc");
        return;
    }
    switch_and_reply(SWITCH_STATES, levels);   // 17: not one of the states
}

static void cmd_ang(char **arg) {
    (void)arg;
    if (!sensor_ok) {
        REPLY("err sensor");
        return;
    }
    const tilt_window_t *w = &asked_window;
    printf("%sok", tag);
    print_window(w);
    if (w->n) printf(" x=%.2f y=%.2f z=%.2f", w->x / w->n, w->y / w->n, w->z / w->n);
    printf("\n");
    tilt_window_reset(&asked_window);
}

static bool may_move(void) {
    if (strcmp(fault, "none") != 0) REPLY("err fault %s", fault);
    else if (job.kind != JOB_NONE) REPLY("err busy");
    else if (!angle_ready()) REPLY("err sensor");   // never move without knowing the angle
    else return true;
    return false;
}

static void cmd_nod(char **arg) {
    float target;
    if (!number(arg[0], &target) || fabsf(target) > TARGET_LIMIT_DEG) {
        REPLY("err value -40..40");
        return;
    }
    if (!may_move()) return;
    float deg = recent_mean(RECENT_READINGS);
    REPLY("ok from=%.2f", (double)deg);
    job_start(JOB_NOD, target, target - deg);
}

static void cmd_jog(char **arg) {
    float by;
    if (!number(arg[0], &by) || fabsf(by) > JOG_LIMIT_DEG) {
        REPLY("err value -360..360");
        return;
    }
    if (!may_move()) return;
    REPLY("ok from=%.2f", (double)recent_mean(RECENT_READINGS));
    job_start(JOB_JOG, 0, by);
}

static void cmd_hold(char **arg) {
    uint32_t on;
    if (!whole_number(arg[0], 2, &on)) {
        REPLY("err value 0..1");
        return;
    }
    hold = on;
    if (!hold && job.kind == JOB_NONE) motor_power(false);
    REPLY("ok hold=%d", hold);
}

static void cmd_stop(char **arg) {
    (void)arg;
    job_stop();
    REPLY("ok");
}

static void cmd_clear(char **arg) {
    (void)arg;
    fault = "none";
    REPLY("ok");
}

static void cmd_get(char **arg) {
    (void)arg;
    printf("%sok", tag);
    for (int i = 0; i < SET_COUNT; i++) printf(" %s=%.6g", SETTING_INFO[i].name, (double)settings.value[i]);
    printf(" saved=%d\n", settings_saved);
}

static void cmd_set(char **arg) {
    float value;
    int id = settings_find(arg[0]);
    if (job.kind != JOB_NONE) {
        REPLY("err busy");
    } else if (id < 0) {
        REPLY("err name");
    } else if (!number(arg[1], &value) || !settings_put(&settings, id, value)) {
        REPLY("err value %g..%g", (double)SETTING_INFO[id].lowest, (double)SETTING_INFO[id].highest);
    } else {
        settings_saved = false;
        angle_restart();
        REPLY("ok %s=%.6g", SETTING_INFO[id].name, (double)value);
    }
}

static void cmd_save(char **arg) {
    (void)arg;
    if (job.kind != JOB_NONE || motor_powered()) {
        REPLY("err busy");
        return;
    }
    settings_saved = settings_save(&settings);
    REPLY("%s", settings_saved ? "ok" : "err flash");
}

static void cmd_defaults(char **arg) {
    (void)arg;
    if (job.kind != JOB_NONE) {
        REPLY("err busy");
        return;
    }
    settings_defaults(&settings);
    settings_saved = false;
    angle_restart();
    REPLY("ok");
}

static void cmd_boot(char **arg) {
    (void)arg;
    motor_power(false);
    switch_off();
    REPLY("ok");
    stdio_flush();
    sleep_ms(50);
    rom_reset_usb_boot(0, 0);
}

static const struct {
    const char *name;
    int args;
    void (*run)(char **arg);
} COMMANDS[] = {
    {"ping", 0, cmd_ping}, {"id", 0, cmd_id}, {"stat", 0, cmd_stat}, {"volt", 0, cmd_volt}, {"touch", 0, cmd_touch},
    {"sw", 1, cmd_sw}, {"swbits", 1, cmd_swbits},
    {"ang", 0, cmd_ang}, {"nod", 1, cmd_nod}, {"jog", 1, cmd_jog}, {"hold", 1, cmd_hold}, {"stop", 0, cmd_stop},
    {"clear", 0, cmd_clear}, {"get", 0, cmd_get}, {"set", 2, cmd_set}, {"save", 0, cmd_save},
    {"defaults", 0, cmd_defaults}, {"boot", 0, cmd_boot},
};

static void run_line(char *line) {
    char *word[4];
    int n = 0;
    tag[0] = '\0';
    char *w = strtok(line, " \t");
    if (w && w[0] == '#') {
        snprintf(tag, sizeof tag, "%.13s ", w);
        w = strtok(NULL, " \t");
    }
    for (; w && n < 4; w = strtok(NULL, " \t")) word[n++] = w;
    if (n == 0) return;
    for (unsigned i = 0; i < count_of(COMMANDS); i++) {
        if (strcmp(word[0], COMMANDS[i].name) != 0) continue;
        host_active = true;
        host_heard_us = time_us_64();
        if (n - 1 != COMMANDS[i].args) REPLY("err args %d", COMMANDS[i].args);
        else COMMANDS[i].run(word + 1);
        return;
    }
    REPLY("err command");
}

static void host_read(void) {
    static char line[80];
    static unsigned length;
    int c;
    while ((c = getchar_timeout_us(0)) >= 0) {
        if (c == '\n' || c == '\r') {
            // A line that did not fit is dropped as a whole: half a command must not run.
            line[length < sizeof line ? length : 0] = '\0';
            length = 0;
            run_line(line);
        } else if (length < sizeof line) {
            line[length++] = (char)c;
        }
    }
}

static void host_watch(uint64_t now) {
    if (!host_active) return;
    bool quiet = now > host_heard_us + (uint64_t)settings.value[SET_HOST_TIMEOUT] * 1000u;
    if (stdio_usb_connected() && !quiet) return;
    host_active = false;
    host_losses++;
    meter_leads(false);
    uint32_t before = switch_state;
    switch_off();
    job_stop();
    printf("! switch ");
    print_switch();
    printf(" before=%lu\n", (unsigned long)before);
    NOTICE("host lost");
}

int main(void) {
    motor_safe_pins();
    switch_safe_pins();
    gpio_init(PIN_LED);
    gpio_set_dir(PIN_LED, GPIO_OUT);
    adc_init();
    adc_set_temp_sensor_enabled(true);
    adc_gpio_init(PIN_METER);
    adc_gpio_init(PIN_SUPPLY);
    gpio_init(PIN_METER_LOW);
    meter_leads(false);
    settings_saved = settings_load(&settings);
    motor_begin();
    stdio_init_all();
    watchdog_enable(WATCHDOG_MS, true);

    while (true) {
        watchdog_update();
        host_read();
        uint64_t now = time_us_64();
        host_watch(now);
        sensor_update(now);
        job_update(time_us_64());
        led_update(now);
        best_effort_wfe_or_timeout(make_timeout_time_us(500));
    }
}
