#pragma once
#ifndef NASEEM_VERIFIED_WIRING
#define NASEEM_VERIFIED_WIRING 0
#endif
#ifndef NASEEM_ENABLE_PMS7003
#define NASEEM_ENABLE_PMS7003 0
#endif
#ifndef NASEEM_ENABLE_BME280
#define NASEEM_ENABLE_BME280 0
#endif
#ifndef NASEEM_ENABLE_SGP30
#define NASEEM_ENABLE_SGP30 0
#endif
#ifndef NASEEM_SENSOR_COMPILE_FIXTURE
#define NASEEM_SENSOR_COMPILE_FIXTURE 0
#endif
#ifndef NASEEM_PARTIAL_TEST
#define NASEEM_PARTIAL_TEST 0
#endif
#ifndef NASEEM_ENABLE_MQ7
#define NASEEM_ENABLE_MQ7 0
#endif
#if NASEEM_ENABLE_MQ7
#error "MQ-7 acquisition/heater control is unimplemented; keep NASEEM_ENABLE_MQ7=0"
#endif
#if NASEEM_SENSOR_COMPILE_FIXTURE && NASEEM_VERIFIED_WIRING
#error "Compile fixture values are not verified wiring"
#endif
#if NASEEM_SENSOR_COMPILE_FIXTURE && !NASEEM_PARTIAL_TEST
#error "Sensor compile fixtures require the guarded partial-test configuration"
#endif
#if (NASEEM_ENABLE_PMS7003 || NASEEM_ENABLE_BME280 || NASEEM_ENABLE_SGP30) && !NASEEM_VERIFIED_WIRING && !NASEEM_SENSOR_COMPILE_FIXTURE
#error "Sensor enable requires verified wiring or a guarded compile-only fixture"
#endif
#if (NASEEM_VERIFIED_WIRING != 0 && NASEEM_VERIFIED_WIRING != 1) || \
    (NASEEM_ENABLE_PMS7003 != 0 && NASEEM_ENABLE_PMS7003 != 1) || \
    (NASEEM_ENABLE_BME280 != 0 && NASEEM_ENABLE_BME280 != 1) || \
    (NASEEM_ENABLE_SGP30 != 0 && NASEEM_ENABLE_SGP30 != 1) || \
    (NASEEM_SENSOR_COMPILE_FIXTURE != 0 && NASEEM_SENSOR_COMPILE_FIXTURE != 1) || \
    (NASEEM_PARTIAL_TEST != 0 && NASEEM_PARTIAL_TEST != 1) || \
    (NASEEM_ENABLE_MQ7 != 0 && NASEEM_ENABLE_MQ7 != 1)
#error "Naseem configuration flags must be 0 or 1"
#endif

// Partial tests must not silently inherit the legacy proposed pin defaults.
#if NASEEM_PARTIAL_TEST
#if !NASEEM_ENABLE_SGP30 || NASEEM_ENABLE_BME280 || NASEEM_ENABLE_MQ7 || \
    (defined(NASEEM_ENABLE_ILI9341) && NASEEM_ENABLE_ILI9341)
#error "Partial tests require SGP30, optional PMS7003, and no BME280/display/MQ7"
#endif
#if !defined(NASEEM_I2C_SDA_PIN) || !defined(NASEEM_I2C_SCL_PIN)
#error "Partial tests require explicit I2C pins; confirm real wiring before a physical profile"
#endif
#if NASEEM_ENABLE_PMS7003 && (!defined(NASEEM_PMS_RX_PIN) || !defined(NASEEM_PMS_TX_PIN))
#error "Partial PMS7003 tests require explicit UART pins"
#endif
#if defined(ARDUINO) && (!defined(CONFIG_IDF_TARGET_ESP32) || !CONFIG_IDF_TARGET_ESP32)
#error "Partial-test pin guard supports classic ESP32 only; review other targets first"
#endif
#endif

// Proposed pin mapping only; verify the actual board and module wiring first.
#ifndef NASEEM_PMS_RX_PIN
#define NASEEM_PMS_RX_PIN 16
#endif
#ifndef NASEEM_PMS_TX_PIN
#define NASEEM_PMS_TX_PIN 17
#endif
#ifndef NASEEM_I2C_SDA_PIN
#define NASEEM_I2C_SDA_PIN 21
#endif
#ifndef NASEEM_I2C_SCL_PIN
#define NASEEM_I2C_SCL_PIN 22
#endif

#if NASEEM_PARTIAL_TEST
namespace naseem { namespace partial_config {
// Conservative classic-ESP32 subset, not verification of any delivered board.
constexpr bool outputPin(int pin) {
  return pin == 4 || pin == 18 || pin == 19 || pin == 21 || pin == 22 ||
         pin == 23 || pin == 25 || pin == 26 || pin == 27 ||
         pin == 32 || pin == 33;
}
static_assert(outputPin(NASEEM_I2C_SDA_PIN) && outputPin(NASEEM_I2C_SCL_PIN),
              "Partial-test I2C pins outside the supported output subset");
static_assert(NASEEM_I2C_SDA_PIN != NASEEM_I2C_SCL_PIN,
              "I2C SDA and SCL require different pins");
#if NASEEM_ENABLE_PMS7003
static_assert(outputPin(NASEEM_PMS_RX_PIN) && outputPin(NASEEM_PMS_TX_PIN),
              "Partial-test UART pins outside the supported conservative subset");
static_assert(NASEEM_PMS_RX_PIN != NASEEM_PMS_TX_PIN &&
              NASEEM_PMS_RX_PIN != NASEEM_I2C_SDA_PIN &&
              NASEEM_PMS_RX_PIN != NASEEM_I2C_SCL_PIN &&
              NASEEM_PMS_TX_PIN != NASEEM_I2C_SDA_PIN &&
              NASEEM_PMS_TX_PIN != NASEEM_I2C_SCL_PIN,
              "Partial-test UART and I2C signals must not share pins");
#endif
} } // namespace naseem::partial_config
#endif
