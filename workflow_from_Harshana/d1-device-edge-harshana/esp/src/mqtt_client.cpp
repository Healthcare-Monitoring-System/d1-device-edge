#include "mqtt_client.h"
#include "config.h"

WiFiClient espClient;
PubSubClient client(espClient);

bool wifi_connected = false;
bool mqtt_connected = false;

void connect_wifi_nonblocking() {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Connecting to Wi-Fi...");
        Serial.println(WiFi.status());
        return; // try again in loop
    }
    if (!wifi_connected) {
        wifi_connected = true;
        Serial.println("Wi-Fi connected!");
    }
}

void connect_mqtt_nonblocking() {
    if (!client.connected() && wifi_connected) {
        Serial.println("Connecting to MQTT...");
        if (client.connect(DEVICE_ID)) {
            mqtt_connected = true;
            Serial.println("MQTT connected!");
        } else {
            Serial.println("MQTT connection failed, retrying...");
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
    if (mqtt_connected) client.loop();
}

void mqtt_publish(const char* topic, const String& payload) {
    if (mqtt_connected) client.publish(topic, payload.c_str());
}