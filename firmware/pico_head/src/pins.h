// Pico H pins of the receiver head (hardware/배선표.md, section 2).
#pragma once

#define PIN_SWITCH_FIRST 2u                               // GP2..GP10 = SP16T CTRL1..CTRL9
#define SWITCH_PIN_MASK (0x1ffu << PIN_SWITCH_FIRST)      // 0x7fc
#define PIN_MOTOR_EN 11u                                  // low = driver on
#define PIN_MOTOR_STEP 12u
#define PIN_MOTOR_DIR 13u
#define PIN_SENSOR_SDA 14u                                // I2C1, not the SDK's default bus (GP4/GP5 drive the switch)
#define PIN_SENSOR_SCL 15u
#define PIN_SENSOR_CS 16u                                 // held high; wired only if the sensor board needs it
#define PIN_LED 25u
#define PIN_METER 26u                                     // pin 31: a loose wire, the lead of a voltmeter ("volt") ...
#define PIN_METER_LOW 27u                                 // pin 32: ... and the other lead when it looks for a connection ("touch")
#define PIN_SUPPLY 29u                                    // a third of VSYS, wired on the Pico board itself
