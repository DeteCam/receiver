cmake_minimum_required(VERSION 3.13)
set(PICO_BOARD pico)
include(pico_sdk_import.cmake)
project(detecam_head C CXX ASM)
set(CMAKE_C_STANDARD 11)
pico_sdk_init()
if (NOT TARGET pico_stdio_usb)
    message(FATAL_ERROR "The Pico SDK has no USB support: run 'git submodule update --init' in ${PICO_SDK_PATH}")
endif ()

add_executable(detecam_head
    src/main.c
    src/adxl345.c
    src/motor.c
    src/settings.c
    src/settings_flash.c
    src/step_profile.c
    src/switch_table.c
    src/tilt.c
)
target_compile_options(detecam_head PRIVATE -Wall -Wextra -Wdouble-promotion)
target_compile_definitions(detecam_head PRIVATE
    USBD_PRODUCT="DeteCam head"
    PICO_STDIO_DEFAULT_CRLF=0
    # A host that stops reading must not stall the loop that watches the motor.
    PICO_STDIO_USB_STDOUT_TIMEOUT_US=20000
)
target_link_libraries(detecam_head
    pico_stdlib pico_unique_id hardware_adc hardware_flash hardware_i2c hardware_sync hardware_timer hardware_watchdog
)
# USB only. The SDK's USB serial also keeps the "restart into BOOTSEL" request that picotool uses, because the
# BOOTSEL button cannot be reached once the board is in the head box.
pico_enable_stdio_usb(detecam_head 1)
pico_enable_stdio_uart(detecam_head 0)
pico_set_program_name(detecam_head "DeteCam head controller")
pico_set_program_version(detecam_head "0.1.0")
pico_add_extra_outputs(detecam_head)
