#include "switch_table.h"

static const uint16_t LEVELS[SWITCH_STATES] = {
    0x08c,                                                   // all off
    0x0f4, 0x0e4, 0x0d4, 0x0c4, 0x0b4, 0x0a4, 0x094, 0x084,  // CH1..CH8
    0x708, 0x608, 0x508, 0x408, 0x308, 0x208, 0x108, 0x008,  // CH9..CH16
};

uint32_t switch_levels(uint32_t state) {
    return LEVELS[state < SWITCH_STATES ? state : SWITCH_ALL_OFF];
}
