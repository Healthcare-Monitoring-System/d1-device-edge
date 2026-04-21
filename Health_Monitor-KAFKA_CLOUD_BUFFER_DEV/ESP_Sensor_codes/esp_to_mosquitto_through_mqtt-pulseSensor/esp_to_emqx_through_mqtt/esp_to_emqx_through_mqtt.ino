// #include <WiFi.h>

// // --- Update these to match your hotspot exactly ---
// const char* ssid = "GalaxyA13";
// const char* password = "BHQ1Q13M";

// void setup() {
//   Serial.begin(115200);
//   delay(2000); // Give serial time to start
  
//   Serial.println("\n--- WiFi Connection Test ---");
//   Serial.print("Connecting to: ");
//   Serial.println(ssid);

//   // Start the connection
//   WiFi.begin(ssid, password);

//   // Monitor the status
//   int attempt = 0;
//   while (WiFi.status() != WL_CONNECTED) {
//     delay(500);
//     Serial.print(".");
//     attempt++;
    
//     if (attempt > 30) { // If it takes more than 15 seconds
//       Serial.println("\n[ERROR] Still not connected.");
//       Serial.print("WiFi Status: ");
//       Serial.println(WiFi.status()); 
//       break; 
//     }
//   }

//   if (WiFi.status() == WL_CONNECTED) {
//     Serial.println("\n[SUCCESS] WiFi Connected!");
//     Serial.print("ESP32 IP Address: ");
//     Serial.println(WiFi.localIP());
//     Serial.print("Signal Strength (RSSI): ");
//     Serial.print(WiFi.RSSI());
//     Serial.println(" dBm");
//   }
// }

// void loop() {
//   // Do nothing, just stay connected
//   if (WiFi.status() == WL_CONNECTED) {
//     Serial.println("\n[SUCCESS] WiFi Connected!");
//     delay(5000);

// }
// }

//below code is correct


#include <WiFi.h>
#include <PubSubClient.h>

// --- Network Settings ---
const char* ssid = "GalaxyA13";
const char* password = "BHQ1Q13M";
const char* mqtt_server = "10.71.174.213"; // Ensure this matches hostname -I on Zorin

// --- Hardware Settings ---
const int PULSE_PIN = 9; 
const char* topic_raw = "rawdata/pulse";

WiFiClient espClient;
PubSubClient client(espClient);

void setup() {
  Serial.begin(115200);
  delay(2000); 
  
  pinMode(LED_BUILTIN, OUTPUT);

  // Use the simple, working connection logic from your first script
  Serial.println("\n--- Starting Connection ---");
  Serial.print("Connecting to: ");
  Serial.println(ssid);

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  // Monitor the status
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  // Once connected, disable sleep for MQTT stability
  WiFi.setSleep(false);

  Serial.println("\n[SUCCESS] WiFi Connected!");
  Serial.print("ESP32 IP Address: ");
  Serial.println(WiFi.localIP());
  
  client.setServer(mqtt_server, 1883);
}

void reconnect() {
  // Loop until we're reconnected to the Mosquitto broker
  while (!client.connected()) {
    Serial.print("Attempting MQTT connection...");
    
    // Create a unique client ID
    String clientId = "ESP32_Pulse_";
    clientId += String(random(0xffff), HEX);

    if (client.connect(clientId.c_str())) {
      Serial.println("connected!");
    } else {
      Serial.print("failed, rc=");
      Serial.print(client.state());
      Serial.println(" retrying in 2 seconds...");
      delay(2000);
    }
  }
}

void loop() {
  // Ensure MQTT stays connected
  if (!client.connected()) {
    reconnect();
  }
  client.loop();

  // Read the pulse sensor
  int pulseValue = analogRead(PULSE_PIN);
  
  // Convert integer reading to a string message
  char msg[10];
  snprintf(msg, 10, "%d", pulseValue);
  
  // Publish to the broker
  client.publish(topic_raw, msg);
  
  // Blink LED for heartbeat feedback
  digitalWrite(LED_BUILTIN, HIGH);
  delay(50); 
  digitalWrite(LED_BUILTIN, LOW);
  
  delay(250); // Approximately 4 readings per second
}