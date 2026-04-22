#include "temperature.h"
#include <OneWire.h>

static OneWire* ds_sensor = nullptr;

// Initialize the DS18B20 on a given GPIO
void ds18b20_init(uint8_t pin) {
    ds_sensor = new OneWire(pin);
}

// Read temperature in Celsius
float ds18b20_readTemperature() {
    if (!ds_sensor) return -127.0;  // not initialized

    byte data[9];

    // Search for a device
    if (!ds_sensor->reset()) return -127.0;  // no device present

    ds_sensor->write(0xCC); // Skip ROM
    ds_sensor->write(0x44); // Convert T

    delay(750); // Wait for conversion (max 12-bit resolution)

    if (!ds_sensor->reset()) return -127.0;
    ds_sensor->write(0xCC); // Skip ROM
    ds_sensor->write(0xBE); // Read Scratchpad

    // Read 9 bytes
    for (int i = 0; i < 9; i++) {
        data[i] = ds_sensor->read();
    }

    // CRC check (optional)
    byte crc = OneWire::crc8(data, 8);
    if (crc != data[8]) return -127.0;

    // Combine bytes and convert to Celsius
    int16_t rawTemp = (data[1] << 8) | data[0];
    return (float)rawTemp / 16.0;
}

