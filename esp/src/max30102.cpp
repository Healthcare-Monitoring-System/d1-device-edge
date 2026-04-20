#include "max30102.h"
#include <Wire.h>

#define SDA_PIN 8
#define SCL_PIN 9
#define MAX30102_ADDR 0x57

// Registers
#define REG_INTR_STATUS_1 0x00
#define REG_FIFO_DATA     0x07
#define REG_MODE_CONFIG   0x09
#define REG_SPO2_CONFIG   0x0A
#define REG_LED1_PA       0x0C
#define REG_LED2_PA       0x0D

TwoWire *i2c = &Wire;

// Rolling buffer
#define BUFFER_SIZE 100
uint32_t ir_buffer[BUFFER_SIZE] = {0};
uint32_t red_buffer[BUFFER_SIZE] = {0};
int buffer_index = 0;

// Write to a register
void writeRegister(uint8_t reg, uint8_t value) {
    i2c->beginTransmission(MAX30102_ADDR);
    i2c->write(reg);
    i2c->write(value);
    i2c->endTransmission();
}

// Read from a register
uint8_t readRegister(uint8_t reg) {
    i2c->beginTransmission(MAX30102_ADDR);
    i2c->write(reg);
    i2c->endTransmission(false);
    i2c->requestFrom(MAX30102_ADDR, 1);
    return i2c->read();
}

// Initialize MAX30102
void max30102_init() {
    i2c->begin(SDA_PIN, SCL_PIN);
    i2c->setClock(100000);

    // Reset sensor
    writeRegister(REG_MODE_CONFIG, 0x40);
    delay(100);

    // SpO2 mode (Red + IR)
    writeRegister(REG_MODE_CONFIG, 0x03);

    // SPO2 config: sample rate + ADC range
    writeRegister(REG_SPO2_CONFIG, 0x27);

    // LED brightness
    writeRegister(REG_LED1_PA, 0x24); // RED
    writeRegister(REG_LED2_PA, 0x24); // IR
}

// Read one sample and store in rolling buffer
MaxData max30102_read() {
    MaxData data = {0, 0};

    i2c->beginTransmission(MAX30102_ADDR);
    i2c->write(REG_FIFO_DATA);
    i2c->endTransmission(false);
    i2c->requestFrom(MAX30102_ADDR, 6);

    if (i2c->available() == 6) {
        uint32_t red = ((uint32_t)i2c->read() << 16) |
                       ((uint32_t)i2c->read() << 8) |
                       i2c->read();
        uint32_t ir  = ((uint32_t)i2c->read() << 16) |
                       ((uint32_t)i2c->read() << 8) |
                       i2c->read();

        red &= 0x3FFFF;
        ir  &= 0x3FFFF;

        // Save to buffer
        ir_buffer[buffer_index] = ir;
        red_buffer[buffer_index] = red;
        buffer_index = (buffer_index + 1) % BUFFER_SIZE;

        data.red = red;
        data.ir  = ir;
    }

    return data;
}

// Functions to get the full buffer for Python processing
void get_ir_buffer(uint32_t *buffer_out) {
    for (int i = 0; i < BUFFER_SIZE; i++)
        buffer_out[i] = ir_buffer[i];
}

void get_red_buffer(uint32_t *buffer_out) {
    for (int i = 0; i < BUFFER_SIZE; i++)
        buffer_out[i] = red_buffer[i];
}