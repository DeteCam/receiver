// Control levels of the SP16T module (hardware/배선표.md, section 4.2).
#pragma once
#include <stdint.h>

#define SWITCH_STATES 17u   // 0 = all off, 1..16 = CH1..CH16
#define SWITCH_ALL_OFF 0u

// Levels for GP2..GP10 (CTRL1..CTRL9), each at the bit of its GPIO number, as in the wiring table.
// An unknown state gives all off.
uint32_t switch_levels(uint32_t state);
