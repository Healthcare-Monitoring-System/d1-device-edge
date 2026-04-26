#!/bin/bash
# run from edge_pipeline/kafka-secure/
mkdir -p certs
cd certs

# 1. Create CA
openssl req -new -x509 -keyout ca-key.pem -out ca-cert.pem -days 365 -nodes \
  -subj "/CN=kafka-ca"

# 2. Create broker keystore
keytool -genkey -noprompt -alias kafka \
  -dname "CN=10.71.174.213" \
  -keystore kafka.keystore.jks \
  -keyalg RSA -keysize 2048 \
  -storepass keystorepass -keypass keystorepass

# 3. Sign broker cert with CA
keytool -keystore kafka.keystore.jks -alias kafka -certreq -file broker-cert-req.csr \
  -storepass keystorepass

openssl x509 -req -CA ca-cert.pem -CAkey ca-key.pem \
  -in broker-cert-req.csr -out broker-cert-signed.pem \
  -days 365 -CAcreateserial

# 4. Import CA + signed cert into keystore
keytool -keystore kafka.keystore.jks -alias CARoot -import -file ca-cert.pem \
  -storepass keystorepass -noprompt
keytool -keystore kafka.keystore.jks -alias kafka -import -file broker-cert-signed.pem \
  -storepass keystorepass -noprompt

# 5. Create truststore and import CA
keytool -keystore kafka.truststore.jks -alias CARoot -import -file ca-cert.pem \
  -storepass truststorepass -noprompt

# 6. Create credential files (Confluent reads these)
echo "keystorepass"  > keystore_creds
echo "keystorepass"  > key_creds
echo "truststorepass" > truststore_creds

echo "Done! Share ca-cert.pem with your friend."