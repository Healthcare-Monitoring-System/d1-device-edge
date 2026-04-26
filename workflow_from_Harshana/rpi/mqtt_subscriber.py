import paho.mqtt.client as mqtt
from config import MQTT_BROKER, MQTT_PORT, MQTT_TOPIC

def create_client(on_message_callback):
    client = mqtt.Client()

    def on_connect(client, userdata, flags, rc):
        print("Connected to MQTT:", rc)
        client.subscribe(MQTT_TOPIC)

    client.on_connect = on_connect
    client.on_message = on_message_callback

    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    return client