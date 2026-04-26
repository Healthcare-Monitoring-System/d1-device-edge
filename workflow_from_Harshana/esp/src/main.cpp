#include <Arduino.h>
#include <Wire.h>
#include "max30102.h"
#include "temperature.h"
#include "mqtt_client.h"
#include "config.h"
#include "mpu6050.h"

// MQTT topic
#define MQTT_TOPIC "sensor/raw"

#define SDA_PIN 8
#define SCL_PIN 9

void setup() {
    Serial.begin(115200);
    delay(2000);
    Wire.begin(SDA_PIN, SCL_PIN);
    Wire.setClock(100000);

    Serial.println("Initializing sensors and MQTT...");

    // Initialize sensors
    max30102_init();      // MAX30102
    ds18b20_init(5);      // DS18B20 data pin
    mpu6050_init();       // MPU6050  

    // Initialize MQTT
    mqtt_init();

    Serial.println("Setup complete.");
}

void loop() {
    mqtt_loop();
    
    // Read MAX30102
    MaxData pulseData = max30102_read();

    // Read DS18B20
    float temperature = ds18b20_readTemperature();

    // Read MPU6050
    int16_t ax, ay, az, gx, gy, gz;
    mpu6050_read(&ax, &ay, &az, &gx, &gy, &gz);

    Serial.print("IR: ");
    Serial.print(pulseData.ir);
    Serial.print(" | Red: ");
    Serial.print(pulseData.red);
    Serial.print(" | Temp: ");
    Serial.println(temperature);
    Serial.print(" | Accel: (");
    Serial.print(ax); Serial.print(", ");Serial.print(ay); Serial.print(", "); Serial.print(az);
    Serial.print(") | Gyro: (");
    Serial.print(gx); Serial.print(", ");Serial.print(gy); Serial.print(", "); Serial.print(gz);
    Serial.println(")");    

    // Create JSON payload
    String payload = "{";
    payload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
    payload += "\"ir\":" + String(pulseData.ir) + ",";
    payload += "\"red\":" + String(pulseData.red) + ",";
    payload += "\"temperature\":" + String(temperature) + ",";
    payload += "\"accel\":{\"x\":" + String(ax) + ",\"y\":" + String(ay) + ",\"z\":" + String(az) + "},";
    payload += "\"gyro\":{\"x\":" + String(gx) + ",\"y\":" + String(gy) + ",\"z\":" + String(gz) + "}";
    payload += "}";

    Serial.print("JSON: ");
    Serial.println(payload);

    // Publish over MQTT
    mqtt_publish(MQTT_TOPIC, payload);

    // Maintain MQTT connection
    mqtt_loop();

    delay(1000);
}
