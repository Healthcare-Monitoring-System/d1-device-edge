#pragma once
#include <Arduino.h>

void ds18b20_init(uint8_t pin);
float ds18b20_readTemperature();