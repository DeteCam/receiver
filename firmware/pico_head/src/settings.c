#include "settings.h"
#include <math.h>
#include <stddef.h>
#include <string.h>

#define SETTINGS_MAGIC 0x44434831u   // "DCH1"

const setting_info_t SETTING_INFO[SET_COUNT] = {
    // ADXL345 at 3.3 V: datasheet shift from the 2.5 V values. Each board is measured (hardware/보정_절차.md, section 8).
    [SET_OFFSET_X] = {"ox", 6.6f, -80.0f, 80.0f},            // LSB
    [SET_GAIN_X] = {"gx", 265.0f, 220.0f, 310.0f},           // LSB/g
    [SET_OFFSET_Z] = {"oz", -5.1f, -80.0f, 80.0f},
    [SET_GAIN_Z] = {"gz", 256.0f, 220.0f, 310.0f},
    [SET_ZERO] = {"zero", 0.0f, -10.0f, 10.0f},              // degrees read when the head box is level
    [SET_GEAR] = {"gear", 51.0f, 5.0f, 200.0f},              // estimate, measured with the bench program
    [SET_DIRECTION] = {"dir", 1.0f, -1.0f, 1.0f},            // -1 if the motor turns the other way
    [SET_SPEED] = {"speed", 20.0f, 1.0f, 60.0f},             // degrees/s at the head
    [SET_ACCEL] = {"accel", 2.0f, 0.1f, 2.0f},               // rad/s^2 at the head, FR-8 allows 2 at most
    [SET_HOST_TIMEOUT] = {"hostms", 2000.0f, 500.0f, 10000.0f},
};

static uint32_t crc32(const void *data, size_t size) {
    const uint8_t *p = data;
    uint32_t crc = 0xffffffffu;
    while (size--) {
        crc ^= *p++;
        for (int i = 0; i < 8; i++) crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

void settings_defaults(settings_t *s) {
    memset(s, 0, sizeof *s);
    for (int i = 0; i < SET_COUNT; i++) s->value[i] = SETTING_INFO[i].initial;
}

int settings_find(const char *name) {
    for (int i = 0; i < SET_COUNT; i++)
        if (strcmp(name, SETTING_INFO[i].name) == 0) return i;
    return -1;
}

static bool in_range(int id, float value) {
    // Written so that NaN fails too.
    if (!(value >= SETTING_INFO[id].lowest && value <= SETTING_INFO[id].highest)) return false;
    return id != SET_DIRECTION || fabsf(value) == 1.0f;
}

bool settings_put(settings_t *s, int id, float value) {
    if (id < 0 || id >= SET_COUNT || !in_range(id, value)) return false;
    s->value[id] = value;
    return true;
}

void settings_seal(settings_t *s) {
    s->magic = SETTINGS_MAGIC;
    s->count = SET_COUNT;
    s->crc = crc32(s, offsetof(settings_t, crc));
}

bool settings_valid(const settings_t *s) {
    if (s->magic != SETTINGS_MAGIC || s->count != SET_COUNT) return false;
    if (s->crc != crc32(s, offsetof(settings_t, crc))) return false;
    for (int i = 0; i < SET_COUNT; i++)
        if (!in_range(i, s->value[i])) return false;
    return true;
}
