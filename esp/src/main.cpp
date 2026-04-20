#include <Arduino.h>
#include "max30102.h"
#include "temperature.h"
#include "mqtt_client.h"
#include "config.h"

// MQTT topic
#define MQTT_TOPIC "sensor/raw"

void setup() {
    Serial.begin(115200);
    delay(2000);

    Serial.println("Initializing sensors and MQTT...");

    // Initialize sensors
    max30102_init();      // MAX30102
    ds18b20_init(5);      // DS18B20 data pin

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

    Serial.print("IR: ");
    Serial.print(pulseData.ir);
    Serial.print(" | Red: ");
    Serial.print(pulseData.red);
    Serial.print(" | Temp: ");
    Serial.println(temperature);

    // Create JSON payload
    String payload = "{";
    payload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
    payload += "\"ir\":" + String(pulseData.ir) + ",";
    payload += "\"red\":" + String(pulseData.red) + ",";
    payload += "\"temperature\":" + String(temperature);
    payload += "}";

    Serial.print("JSON: ");
    Serial.println(payload);

    // Publish over MQTT
    mqtt_publish(MQTT_TOPIC, payload);

    // Maintain MQTT connection
    mqtt_loop();

    delay(1000);
}
