#### Step 1: Find your Raspberry Pi's IP Address
You will need to know the IP address of your Raspberry Pi on your network (for example, 192.168.1.100).

Step 2: Transfer the Folder to the Raspberry Pi
You can securely copy the entire Health_Monitor-KAFKA_CLOUD_BUFFER_DEV folder from your laptop to the Raspberry Pi using the scp command.

Open a terminal on your laptop and run: (Replace `pi@192.168.1.100` with your Pi's actual username and IP address)

```
scp -r /home/dinur/Documents/D1/Health_Monitor-KAFKA_CLOUD_BUFFER_DEV pi@192.168.1.100:~/

```

Step 3: Install Docker on the Raspberry Pi
SSH into your Raspberry Pi from your laptop:
```
ssh pi@192.168.1.100

```

Once inside the Raspberry Pi terminal, run this script to install Docker and Docker Compose:

```
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

```

(You may need to quickly disconnect (exit) and SSH back into the Pi so the permissions take effect).

Step 4: Boot the Containers!
Still inside the Raspberry Pi terminal, navigate into the folder you copied over and start Docker Compose:

```
cd ~/Health_Monitor-KAFKA_CLOUD_BUFFER_DEV
docker compose up --build -d
```
All of your microservices (Mosquitto, Processor, Buffer, Kafka Producer, ThingsBoard Bridge) will now automatically build and start running in the background!


step 5: Ensure Docker starts on Boot

On the Raspberry Pi, run these two commands once to make sure the Docker engine itself is allowed to start automatically:

```
sudo systemctl enable docker.service
sudo systemctl enable containerd.service

```


step 6: Apply and Test
After updating the file, run this command one last time on the Pi:
```
docker compose up -d

```
From now on, you can simply plug in the power cable, 
wait about 30-60 seconds for the Pi to boot, and the containers will start running 
in the background automatically. No SSH or laptop required for the demo!






WARNING

CRITICAL: Update your ESP32 Code!
Your arduino_sensor.ino file is currently hardcoded to send MQTT data to your laptop's IP address (10.185.222.213).

You MUST update this line in your Arduino IDE to match the Raspberry Pi's IP Address and re-upload the code to the ESP32:
```
#define MQTT_BROKER "YOUR_PI_IP_ADDRESS_HERE" // Change this!

```
