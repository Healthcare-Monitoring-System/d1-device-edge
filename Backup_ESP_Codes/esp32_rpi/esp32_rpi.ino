#include <Arduino.h>
#include <MPU6050.h>
#include <OneWire.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <Wire.h>

// ============================================================
//  CONFIGURATION
// ============================================================
#define WIFI_SSID "Galaxy A25 5G"
#define WIFI_PASS "00000000"
#define MQTT_BROKER "10.116.111.145"
#define MQTT_PORT 1883
#define DEVICE_ID "device_1"
#define MQTT_TOPIC "sensor/raw"

// I2C pins for ESP32-S3
#define SDA_PIN 8
#define SCL_PIN 9

// DS18B20 one-wire data pin
#define DS18B20_PIN 5

// ============================================================
//  TIMING
//  Target loop cadence: 25 ms  →  ~40 Hz sensor sample rate.
//  MQTT publish cadence: every 25 ms (~40 packets/s to broker).
//  Serial print cadence: every 1000 ms (readable).
// ============================================================
#define LOOP_INTERVAL_MS 25 // sensor sample + publish period
#define SERIAL_INTERVAL_MS 1000

// ============================================================
//  MAX30102 – register map
// ============================================================
#define MAX30102_ADDR 0x57

#define REG_INTR_STATUS_1 0x00
#define REG_INTR_STATUS_2 0x01
#define REG_INTR_ENABLE_1 0x02
#define REG_INTR_ENABLE_2 0x03
#define REG_FIFO_WR_PTR 0x04
#define REG_OVF_COUNTER 0x05
#define REG_FIFO_RD_PTR 0x06
#define REG_FIFO_DATA 0x07
#define REG_FIFO_CONFIG 0x08
#define REG_MODE_CONFIG 0x09
#define REG_SPO2_CONFIG 0x0A
#define REG_LED1_PA 0x0C // Red LED current
#define REG_LED2_PA 0x0D // IR  LED current
#define REG_TEMP_INTR 0x1F
#define REG_PART_ID 0xFF

struct MaxData {
  uint32_t red;
  uint32_t ir;
  bool valid; // true if FIFO actually had a sample
};

// ============================================================
//  GLOBALS
// ============================================================
WiFiClient espClient;
PubSubClient mqttClient(espClient);
bool wifi_ok = false;
bool mqtt_ok = false;

OneWire *oneWire = nullptr;
MPU6050 mpu;

// ============================================================
//  MAX30102 – LOW-LEVEL HELPERS
// ============================================================
static void maxWrite(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MAX30102_ADDR);
  Wire.write(reg);
  Wire.write(val);
  Wire.endTransmission();
}

static uint8_t maxRead8(uint8_t reg) {
  Wire.beginTransmission(MAX30102_ADDR);
  Wire.write(reg);
  Wire.endTransmission(false);
  Wire.requestFrom((uint8_t)MAX30102_ADDR, (uint8_t)1);
  return Wire.available() ? Wire.read() : 0;
}

// ============================================================
//  MAX30102 – INIT
//  SpO2 mode (Red + IR), 100 sps, 411 µs pulse width, 4096 nA full-scale.
//  Higher LED current (0x7F ≈ 25 mA) gives a much stronger signal.
// ============================================================
void max30102_init() {
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(400000); // 400 kHz – faster reads

  // Soft-reset
  maxWrite(REG_MODE_CONFIG, 0x40);
  delay(100);

  // Verify chip ID
  uint8_t partID = maxRead8(REG_PART_ID);
  Serial0.printf("MAX30102 Part ID: 0x%02X (expect 0x15)\n", partID);

  // FIFO: SMP_AVE = 4 (average 4 samples), FIFO_ROLLOVER_EN = 1,
  //        FIFO_A_FULL = 0x0F  →  interrupt when 17 unread samples
  maxWrite(REG_FIFO_CONFIG, 0x50);

  // SpO2 mode
  maxWrite(REG_MODE_CONFIG, 0x03);

  // SpO2 config: ADC_RGE = 4096 nA (11), SR = 100 sps (001), PW = 411 µs (11)
  //  Bits: [6:5]=ADC range, [4:2]=SR, [1:0]=PW
  //  0b01100111 = 0x67
  maxWrite(REG_SPO2_CONFIG, 0x67);

  // LED current: 0x7F ≈ 25 mA – strong enough for most fingertips
  maxWrite(REG_LED1_PA, 0x7F); // Red
  maxWrite(REG_LED2_PA, 0x7F); // IR

  // Clear FIFO pointers
  maxWrite(REG_FIFO_WR_PTR, 0x00);
  maxWrite(REG_OVF_COUNTER, 0x00);
  maxWrite(REG_FIFO_RD_PTR, 0x00);

  delay(50);
  Serial0.println("MAX30102 initialised.");
}

// ============================================================
//  MAX30102 – READ ONE FIFO SAMPLE
//  Returns valid=false if FIFO is empty.
// ============================================================
MaxData max30102_read() {
  MaxData out = {0, 0, false};

  uint8_t wr_ptr = maxRead8(REG_FIFO_WR_PTR);
  uint8_t rd_ptr = maxRead8(REG_FIFO_RD_PTR);

  // Number of unread samples in FIFO
  int num_samples = (int)(wr_ptr - rd_ptr) & 0x1F;

  // Drain all pending samples; keep only the latest
  for (int s = 0; s < num_samples; s++) {
    Wire.beginTransmission(MAX30102_ADDR);
    Wire.write(REG_FIFO_DATA);
    Wire.endTransmission(false);
    Wire.requestFrom((uint8_t)MAX30102_ADDR, (uint8_t)6);

    if (Wire.available() >= 6) {
      uint32_t red = ((uint32_t)Wire.read() << 16) |
                     ((uint32_t)Wire.read() << 8) | (uint32_t)Wire.read();
      uint32_t ir = ((uint32_t)Wire.read() << 16) |
                    ((uint32_t)Wire.read() << 8) | (uint32_t)Wire.read();
      out.red = red & 0x3FFFF;
      out.ir = ir & 0x3FFFF;
      out.valid = true;
    }
  }

  return out;
}

// ============================================================
//  MPU6050 – INIT & READ
// ============================================================
void mpu6050_init() {
  mpu.initialize();
  // ±2 g  full scale (most sensitive) → 16384 LSB/g
  mpu.setFullScaleAccelRange(MPU6050_ACCEL_FS_2);
  // ±250 °/s full scale (most sensitive)
  mpu.setFullScaleGyroRange(MPU6050_GYRO_FS_250);
  Serial0.printf("MPU6050 connection: %s\n",
                 mpu.testConnection() ? "OK" : "FAILED");
}

void mpu6050_read(int16_t &ax, int16_t &ay, int16_t &az, int16_t &gx,
                  int16_t &gy, int16_t &gz) {
  mpu.getMotion6(&ax, &ay, &az, &gx, &gy, &gz);
}

// ============================================================
//  DS18B20 – NON-BLOCKING READ
// ============================================================
static long lastTempRequest = 0;
static float lastTemperature = 0.0f;
static bool tempRequested = false;

void ds18b20_init(uint8_t pin) {
  oneWire = new OneWire(pin);
  Serial0.println("DS18B20 initialised.");
}

float ds18b20_readTemperature() {
  if (!oneWire)
    return lastTemperature;

  if (!tempRequested) {
    if (!oneWire->reset())
      return lastTemperature;
    oneWire->write(0xCC); // Skip ROM
    oneWire->write(0x44); // Start conversion
    tempRequested = true;
    lastTempRequest = millis();
    return lastTemperature;
  }

  if (millis() - lastTempRequest >= 750) {
    byte data[9];
    if (!oneWire->reset()) {
      tempRequested = false;
      return lastTemperature;
    }
    oneWire->write(0xCC); // Skip ROM
    oneWire->write(0xBE); // Read Scratchpad
    for (int i = 0; i < 9; i++)
      data[i] = oneWire->read();

    if (OneWire::crc8(data, 8) == data[8]) {
      int16_t rawTemp = ((int16_t)data[1] << 8) | data[0];
      lastTemperature = rawTemp / 16.0f;
    }
    tempRequested = false;
  }

  return lastTemperature;
}

// ============================================================
//  Wi-Fi & MQTT – NON-BLOCKING
// ============================================================
static unsigned long lastMqttRetry = 0;

void wifi_loop() {
  if (WiFi.status() == WL_CONNECTED) {
    if (!wifi_ok) {
      wifi_ok = true;
      Serial0.print("Wi-Fi connected, IP: ");
      Serial0.println(WiFi.localIP());
    }
  } else {
    wifi_ok = false;
    mqtt_ok = false;
  }
}

void mqtt_loop_connect() {
  if (!wifi_ok)
    return;
  if (mqttClient.connected()) {
    mqtt_ok = true;
    mqttClient.loop();
    return;
  }
  mqtt_ok = false;
  if (millis() - lastMqttRetry < 3000)
    return; // retry every 3 s
  lastMqttRetry = millis();
  Serial0.println("MQTT connecting…");
  if (mqttClient.connect(DEVICE_ID)) {
    mqtt_ok = true;
    Serial0.println("MQTT connected.");
  }
}

void mqtt_publish(const char *topic, const String &payload) {
  if (mqtt_ok)
    mqttClient.publish(topic, payload.c_str());
}

void mqtt_init() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
  mqttClient.setBufferSize(512);
}

// ============================================================
//  SETUP
// ============================================================
void setup() {
  Serial0.begin(115200);
  delay(2000);
  Serial0.println("=== ESP32-S3 Health Monitor ===");

  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(400000);

  max30102_init();
  ds18b20_init(DS18B20_PIN);
  mpu6050_init();
  mqtt_init();

  Serial0.println("Setup complete – entering loop.");
}

// ============================================================
//  MAIN LOOP
// ============================================================
void loop() {
  static unsigned long lastLoop = 0;
  static unsigned long lastSerial = 0;

  unsigned long now = millis();

  // Maintain connections every iteration
  wifi_loop();
  mqtt_loop_connect();

  // Rate-limit sensor reads + publish to LOOP_INTERVAL_MS
  if (now - lastLoop < LOOP_INTERVAL_MS)
    return;
  lastLoop = now;

  // --- Read sensors ---
  MaxData pulse = max30102_read();

  // If FIFO was empty, hold the last known values so the preprocessor
  // does NOT see ir=0 and mistakenly reset BPM/SpO2 mid-reading.
  static uint32_t ir_val = 0;
  static uint32_t red_val = 0;
  if (pulse.valid) {
    ir_val = pulse.ir;
    red_val = pulse.red;
  }

  float temperature = ds18b20_readTemperature();

  int16_t ax, ay, az, gx, gy, gz;
  mpu6050_read(ax, ay, az, gx, gy, gz);

  // --- Build JSON ---
  // Use fixed-width integers so the broker side can parse cleanly
  char buf[256];
  snprintf(buf, sizeof(buf),
           "{"
           "\"device_id\":\"%s\","
           "\"ir\":%lu,"
           "\"red\":%lu,"
           "\"temperature\":%.2f,"
           "\"accel\":{\"x\":%d,\"y\":%d,\"z\":%d},"
           "\"gyro\":{\"x\":%d,\"y\":%d,\"z\":%d}"
           "}",
           DEVICE_ID, (unsigned long)ir_val, (unsigned long)red_val,
           temperature, (int)ax, (int)ay, (int)az, (int)gx, (int)gy, (int)gz);

  // --- Publish ---
  mqtt_publish(MQTT_TOPIC, String(buf));

  // --- Serial (1 Hz) ---
  if (now - lastSerial >= SERIAL_INTERVAL_MS) {
    lastSerial = now;
    Serial0.printf("IR: %lu | Red: %lu | Temp: %.2f°C\n", (unsigned long)ir_val,
                   (unsigned long)red_val, temperature);
    Serial0.printf("Accel: (%d,%d,%d) Gyro: (%d,%d,%d)\n", ax, ay, az, gx, gy,
                   gz);
    Serial0.println(buf);
  }
}