#pragma once
#include <Arduino.h>

struct MaxData {
    uint32_t red;
    uint32_t ir;
};

// Initialize sensor
void max30102_init();

// Read one set of RED + IR values
MaxData max30102_read();