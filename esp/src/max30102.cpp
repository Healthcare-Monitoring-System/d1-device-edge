#include "max30102.h"
#include <Wire.h>

#define MAX30102_ADDR 0x57

// Registers
#define REG_INTR_STATUS_1 0x00
#define REG_FIFO_DATA     0x07
#define REG_MODE_CONFIG   0x09
#define REG_SPO2_CONFIG   0x0A
#define REG_LED1_PA       0x0C
#define REG_LED2_PA       0x0D

TwoWire *i2c = &Wire;


void writeRegister(uint8_t reg, uint8_t value) {
    Wire.beginTransmission(MAX30102_ADDR);
    Wire.write(reg);
    Wire.write(value);
    Wire.endTransmission();
}


uint8_t readRegister(uint8_t reg) {
    Wire.beginTransmission(MAX30102_ADDR);
    Wire.write(reg);
    Wire.endTransmission(false);
    Wire.requestFrom(MAX30102_ADDR, 1);
    return Wire.read();
}


void max30102_init() {

    Wire.begin(8, 9);      // SDA, SCL
    Wire.setClock(100000);

    // Reset sensor
    writeRegister(REG_MODE_CONFIG, 0x40);
    delay(100);

    // SpO2 mode (Red + IR)
    writeRegister(REG_MODE_CONFIG, 0x03);

    // SpO2 config
    writeRegister(REG_SPO2_CONFIG, 0x27);

    // LED brightness
    writeRegister(REG_LED1_PA, 0x24);
    writeRegister(REG_LED2_PA, 0x24);
}


MaxData max30102_read() {
    MaxData data = {0, 0};

    uint32_t red = 0;
    uint32_t ir = 0;

    Wire.beginTransmission(MAX30102_ADDR);
    Wire.write(REG_FIFO_DATA);
    Wire.endTransmission(false);

    Wire.requestFrom(MAX30102_ADDR, (uint8_t)6);

    if (Wire.available() == 6) {

        red = ((uint32_t)Wire.read() << 16) |
              ((uint32_t)Wire.read() << 8) |
              Wire.read();

        ir  = ((uint32_t)Wire.read() << 16) |
              ((uint32_t)Wire.read() << 8) |
              Wire.read();

        red &= 0x3FFFF;
        ir  &= 0x3FFFF;

        data.red = red;
        data.ir  = ir;
    }

    return data;
}