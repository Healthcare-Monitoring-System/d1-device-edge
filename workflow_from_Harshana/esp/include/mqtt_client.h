#pragma once
#include <WiFi.h>
#include <PubSubClient.h>

void mqtt_init();
void mqtt_loop();
void mqtt_publish(const char* topic, const String& payload);