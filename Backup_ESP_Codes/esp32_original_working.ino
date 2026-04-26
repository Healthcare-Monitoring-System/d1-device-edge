#include <Arduino.h>
#include <MPU6050.h>
#include <OneWire.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <Wire.h>

// --- CONFIGURATION ---
#define WIFI_SSID "GalaxyA13"        // phone hotspot SSID
#define WIFI_PASS "BHQ1Q13M"         // phone hotspot password
#define MQTT_BROKER "10.185.222.213" // laptop IP or Rasberry Pi
#define MQTT_PORT 1883
#define DEVICE_ID "device_1"
#define MQTT_TOPIC "sensor/raw"

// I2C Pins for ESP32-S3
#define SDA_PIN 8
#define SCL_PIN 9

// --- MAX30102 ---
#define MAX30102_ADDR 0x57

// MAX30102 Registers
#define REG_INTR_STATUS_1 0x00
#define REG_FIFO_DATA 0x07
#define REG_MODE_CONFIG 0x09
#define REG_SPO2_CONFIG 0x0A
#define REG_LED1_PA 0x0C
#define REG_LED2_PA 0x0D

struct MaxData {
  uint32_t red;
  uint32_t ir;
};

// --- GLOBALS ---
WiFiClient espClient;
PubSubClient client(espClient);
bool wifi_connected = false;
bool mqtt_connected = false;

OneWire *ds_sensor = nullptr;
MPU6050 mpu;

// --- MAX30102 FUNCTIONS ---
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
  Wire.requestFrom((uint16_t)MAX30102_ADDR, (size_t)1);
  return Wire.read();
}

void max30102_init() {
  // Config I2C (Already initiated in setup, but reinforcing as per original
  // code)
  Wire.begin(SDA_PIN, SCL_PIN);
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

  Wire.requestFrom((uint16_t)MAX30102_ADDR, (size_t)6);

  if (Wire.available() >= 6) {
    red = ((uint32_t)Wire.read() << 16) | ((uint32_t)Wire.read() << 8) |
          Wire.read();

    ir = ((uint32_t)Wire.read() << 16) | ((uint32_t)Wire.read() << 8) |
         Wire.read();

    // 18-bit precision mask
    red &= 0x3FFFF;
    ir &= 0x3FFFF;

    data.red = red;
    data.ir = ir;
  }

  return data;
}

// --- MPU6050 FUNCTIONS ---
void mpu6050_init() { mpu.initialize(); }

void mpu6050_read(int16_t *ax, int16_t *ay, int16_t *az, int16_t *gx,
                  int16_t *gy, int16_t *gz) {
  mpu.getMotion6(ax, ay, az, gx, gy, gz);
}

// --- TEMPERATURE FUNCTIONS ---
// Initialize the DS18B20 on a given GPIO
void ds18b20_init(uint8_t pin) { ds_sensor = new OneWire(pin); }

// Read temperature in Celsius
float ds18b20_readTemperature() {
  if (!ds_sensor)
    return -127.0; // not initialized

  byte data[9];

  // Search for a device
  if (!ds_sensor->reset())
    return -127.0; // no device present

  ds_sensor->write(0xCC); // Skip ROM
  ds_sensor->write(0x44); // Convert T

  delay(750); // Wait for conversion (max 12-bit resolution)

  if (!ds_sensor->reset())
    return -127.0;
  ds_sensor->write(0xCC); // Skip ROM
  ds_sensor->write(0xBE); // Read Scratchpad

  // Read 9 bytes
  for (int i = 0; i < 9; i++) {
    data[i] = ds_sensor->read();
  }

  // CRC check (optional)
  byte crc = OneWire::crc8(data, 8);
  if (crc != data[8])
    return -127.0;

  // Combine bytes and convert to Celsius
  int16_t rawTemp = (data[1] << 8) | data[0];
  return (float)rawTemp / 16.0;
}

// --- MQTT FUNCTIONS ---
void connect_wifi_nonblocking() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial0.println("Connecting to Wi-Fi...");
    // Print the status to troubleshoot
    // Serial0.println(WiFi.status());
    return; // try again in loop
  }
  if (!wifi_connected) {
    wifi_connected = true;
    Serial0.println("Wi-Fi connected!");
  }
}

void connect_mqtt_nonblocking() {
  if (!client.connected() && wifi_connected) {
    Serial0.println("Connecting to MQTT...");
    if (client.connect(DEVICE_ID)) {
      mqtt_connected = true;
      Serial0.println("MQTT connected!");
    } else {
      Serial0.println("MQTT connection failed, retrying...");
    }
  }
}

void mqtt_init() {
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  client.setServer(MQTT_BROKER, MQTT_PORT);
}

void mqtt_loop() {
  connect_wifi_nonblocking();
  connect_mqtt_nonblocking();
  if (mqtt_connected)
    client.loop();
}

void mqtt_publish(const char *topic, const String &payload) {
  if (mqtt_connected)
    client.publish(topic, payload.c_str());
}

// --- SETUP & MAIN LOOP ---
void setup() {
  Serial0.begin(115200);
  delay(2000);
  Serial0.println("=== SERIAL MONITOR IS WORKING ===");

  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(100000);

  Serial0.println("Initializing sensors and MQTT...");

  // Initialize sensors
  max30102_init(); // MAX30102
  ds18b20_init(5); // DS18B20 data pin
  mpu6050_init();  // MPU6050

  // Initialize MQTT
  mqtt_init();

  Serial0.println("Setup complete.");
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

  Serial0.print("IR: ");
  Serial0.print(pulseData.ir);
  Serial0.print(" | Red: ");
  Serial0.print(pulseData.red);
  Serial0.print(" | Temp: ");
  Serial0.println(temperature);
  Serial0.print(" | Accel: (");
  Serial0.print(ax);
  Serial0.print(", ");
  Serial0.print(ay);
  Serial0.print(", ");
  Serial0.print(az);
  Serial0.print(") | Gyro: (");
  Serial0.print(gx);
  Serial0.print(", ");
  Serial0.print(gy);
  Serial0.print(", ");
  Serial0.print(gz);
  Serial0.println(")");

  // Create JSON payload
  String payload = "{";
  payload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
  payload += "\"ir\":" + String(pulseData.ir) + ",";
  payload += "\"red\":" + String(pulseData.red) + ",";
  payload += "\"temperature\":" + String(temperature) + ",";
  payload += "\"accel\":{\"x\":" + String(ax) + ",\"y\":" + String(ay) +
             ",\"z\":" + String(az) + "},";
  payload += "\"gyro\":{\"x\":" + String(gx) + ",\"y\":" + String(gy) +
             ",\"z\":" + String(gz) + "}";
  payload += "}";

  Serial0.print("JSON: ");
  Serial0.println(payload);

  // Publish over MQTT
  mqtt_publish(MQTT_TOPIC, payload);

  // Maintain MQTT connection
  mqtt_loop();

  delay(1000);
}
