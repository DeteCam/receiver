// ADXL345 accelerometer on I2C1, 200 readings per second through its FIFO.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define ADXL345_RATE_HZ 200u

bool adxl345_begin(void);                                    // true if a sensor with the right DEVID answered
uint8_t adxl345_address(void);                               // 0x53 or 0x1D, 0 if none
// Takes the waiting readings, oldest first. Returns how many, or -1 if the sensor stopped answering.
int adxl345_read(int16_t (*xyz)[3], int max);
