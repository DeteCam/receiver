#include "adxl345.h"
#include "hardware/gpio.h"
#include "hardware/i2c.h"
#include "pico/stdlib.h"
#include "pins.h"

#define BUS i2c1
#define BUS_HZ 400000u
#define BUS_TIMEOUT_US 2000u

enum { REG_DEVID = 0x00, REG_BW_RATE = 0x2c, REG_POWER_CTL = 0x2d, REG_DATA_FORMAT = 0x31, REG_DATA = 0x32,
       REG_FIFO_CTL = 0x38, REG_FIFO_STATUS = 0x39 };

static uint8_t address;

static bool write_register(uint8_t reg, uint8_t value) {
    uint8_t msg[2] = {reg, value};
    return i2c_write_timeout_us(BUS, address, msg, 2, false, BUS_TIMEOUT_US) == 2;
}

static bool read_registers(uint8_t reg, uint8_t *out, size_t n) {
    return i2c_write_timeout_us(BUS, address, &reg, 1, true, BUS_TIMEOUT_US) == 1 &&
           i2c_read_timeout_us(BUS, address, out, n, false, BUS_TIMEOUT_US) == (int)n;
}

// If the Pico restarted in the middle of a read, the sensor may still hold SDA low. Nine clocks let it finish.
static void release_bus(void) {
    gpio_init(PIN_SENSOR_SCL);
    gpio_init(PIN_SENSOR_SDA);
    gpio_pull_up(PIN_SENSOR_SCL);
    gpio_pull_up(PIN_SENSOR_SDA);
    sleep_us(10);
    for (int i = 0; i < 9 && !gpio_get(PIN_SENSOR_SDA); i++) {
        gpio_set_dir(PIN_SENSOR_SCL, GPIO_OUT);   // driven low: the output value is 0
        sleep_us(5);
        gpio_set_dir(PIN_SENSOR_SCL, GPIO_IN);
        sleep_us(5);
    }
}

bool adxl345_begin(void) {
    gpio_init(PIN_SENSOR_CS);
    gpio_put(PIN_SENSOR_CS, 1);
    gpio_set_dir(PIN_SENSOR_CS, GPIO_OUT);
    release_bus();
    i2c_init(BUS, BUS_HZ);
    gpio_set_function(PIN_SENSOR_SDA, GPIO_FUNC_I2C);
    gpio_set_function(PIN_SENSOR_SCL, GPIO_FUNC_I2C);

    static const uint8_t ADDRESSES[] = {0x53, 0x1d};
    for (unsigned i = 0; i < count_of(ADDRESSES); i++) {
        uint8_t id = 0;
        address = ADDRESSES[i];
        if (!read_registers(REG_DEVID, &id, 1) || id != 0xe5) continue;
        if (write_register(REG_POWER_CTL, 0x00) &&       // standby while it is set up
            write_register(REG_BW_RATE, 0x0b) &&         // 200 Hz
            write_register(REG_DATA_FORMAT, 0x08) &&     // full resolution, +-2 g
            write_register(REG_FIFO_CTL, 0x80) &&        // keep the newest 32 readings
            write_register(REG_POWER_CTL, 0x08))         // measure
            return true;
    }
    address = 0;
    return false;
}

uint8_t adxl345_address(void) { return address; }

int adxl345_read(int16_t (*xyz)[3], int max) {
    uint8_t entries;
    if (address == 0 || !read_registers(REG_FIFO_STATUS, &entries, 1)) return -1;
    int n = entries & 0x3f;
    if (n > max) n = max;
    for (int i = 0; i < n; i++) {
        uint8_t b[6];
        if (!read_registers(REG_DATA, b, sizeof b)) return -1;
        for (int axis = 0; axis < 3; axis++) xyz[i][axis] = (int16_t)(b[2 * axis] | b[2 * axis + 1] << 8);
    }
    return n;
}
