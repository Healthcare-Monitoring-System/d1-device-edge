#include <Arduino.h>
#include <Wire.h>
#include <MPU6050.h>

MPU6050 mpu;

void mpu6050_init() {
    mpu.initialize();
}

void mpu6050_read(int16_t *ax, int16_t *ay, int16_t *az, int16_t *gx, int16_t *gy, int16_t *gz) {
    mpu.getMotion6(ax, ay, az, gx, gy, gz);
}