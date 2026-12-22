// Settings live in the last sector of the Pico's 2 MB flash, far above the program.
#include <string.h>
#include "hardware/flash.h"
#include "hardware/sync.h"
#include "pico/stdlib.h"
#include "settings.h"

#define SETTINGS_OFFSET (PICO_FLASH_SIZE_BYTES - FLASH_SECTOR_SIZE)

static const settings_t *saved(void) { return (const settings_t *)(XIP_BASE + SETTINGS_OFFSET); }

bool settings_load(settings_t *s) {
    memcpy(s, saved(), sizeof *s);
    if (settings_valid(s)) return true;
    settings_defaults(s);
    return false;
}

bool settings_save(settings_t *s) {
    static uint8_t page[FLASH_PAGE_SIZE];
    _Static_assert(sizeof(settings_t) <= FLASH_PAGE_SIZE, "settings must fit in one flash page");
    settings_seal(s);
    memset(page, 0xff, sizeof page);
    memcpy(page, s, sizeof *s);
    uint32_t irq = save_and_disable_interrupts();   // nothing may run from flash while it is being written
    flash_range_erase(SETTINGS_OFFSET, FLASH_SECTOR_SIZE);
    flash_range_program(SETTINGS_OFFSET, page, sizeof page);
    restore_interrupts(irq);
    return memcmp(saved(), s, sizeof *s) == 0;
}
