// Values that belong to one built receiver. They are changed with "set" and kept in flash with "save".
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef enum {
    SET_OFFSET_X, SET_GAIN_X, SET_OFFSET_Z, SET_GAIN_Z, SET_ZERO,
    SET_GEAR, SET_DIRECTION, SET_SPEED, SET_ACCEL, SET_HOST_TIMEOUT,
    SET_COUNT
} setting_id_t;

typedef struct {
    const char *name;
    float initial, lowest, highest;
} setting_info_t;

typedef struct {
    uint32_t magic;
    uint32_t count;
    float value[SET_COUNT];
    uint32_t crc;
} settings_t;

extern const setting_info_t SETTING_INFO[SET_COUNT];

void settings_defaults(settings_t *s);
int settings_find(const char *name);                         // -1 if there is no such setting
bool settings_put(settings_t *s, int id, float value);       // false if out of range
void settings_seal(settings_t *s);                           // fills in the check value before saving
bool settings_valid(const settings_t *s);

// Flash (settings_flash.c). Saving stops all interrupts for up to a few hundred ms, so the motor must be off.
bool settings_load(settings_t *s);                           // false: nothing saved, defaults used
bool settings_save(settings_t *s);
