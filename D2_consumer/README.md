### 1. Install library


```
pip install kafka-python
```

#### 2.The required CERT files are in the `/cert` folder for SSL encryption.

#### 3. Then just run

```
python consumer_cloud.py
```

#### Note: consumer_local file is used for same network communications only. For that ca-cert.pem file is added here.

To run in local network mode,

Run
```
python consumer_local.py
```
