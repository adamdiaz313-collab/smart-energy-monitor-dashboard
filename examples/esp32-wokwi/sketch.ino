#include <HTTPClient.h>
#include <WiFi.h>
#include <time.h>

// Wokwi's virtual open WiFi network.
const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

// Replace this with an ID returned by GET /api/circuits.
const char* CIRCUIT_ID = "REPLACE_WITH_CIRCUIT_ID";

// With the Wokwi Private IoT Gateway enabled, this hostname reaches
// services running on your computer. For the Public Gateway, deploy the
// FastAPI backend to a public HTTPS URL and replace this value.
const char* API_URL =
    "http://host.wokwi.internal:8001/api/readings";

const int VOLTAGE_PIN = 34;
const int CURRENT_PIN = 35;
const int POWER_FACTOR_PIN = 32;
const unsigned long SEND_INTERVAL_MS = 5000;

unsigned long lastSendMs = 0;

float mapFloat(
    int value,
    int inputMin,
    int inputMax,
    float outputMin,
    float outputMax
) {
  return outputMin +
         (outputMax - outputMin) *
             (value - inputMin) / (float)(inputMax - inputMin);
}

String utcTimestamp() {
  struct tm timeInfo;
  if (!getLocalTime(&timeInfo)) {
    return "";
  }

  char buffer[25];
  strftime(buffer, sizeof(buffer), "%Y-%m-%dT%H:%M:%SZ", &timeInfo);
  return String(buffer);
}

void connectWiFi() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD, 6);
  Serial.print("Connecting to Wokwi WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(150);
    Serial.print(".");
  }
  Serial.println(" connected");
}

void sendReading() {
  float voltage =
      mapFloat(analogRead(VOLTAGE_PIN), 0, 4095, 105.0, 130.0);
  float current =
      mapFloat(analogRead(CURRENT_PIN), 0, 4095, 0.0, 25.0);
  float powerFactor =
      mapFloat(analogRead(POWER_FACTOR_PIN), 0, 4095, 0.65, 1.0);

  String timestamp = utcTimestamp();
  String json = "{";
  json += "\"circuit_id\":\"" + String(CIRCUIT_ID) + "\",";
  if (timestamp.length() > 0) {
    json += "\"timestamp\":\"" + timestamp + "\",";
  }
  json += "\"voltage\":" + String(voltage, 2) + ",";
  json += "\"current\":" + String(current, 2) + ",";
  json += "\"power_factor\":" + String(powerFactor, 3);
  json += "}";

  HTTPClient http;
  http.begin(API_URL);
  http.addHeader("Content-Type", "application/json");
  int statusCode = http.POST(json);

  Serial.printf(
      "POST %d | %.2f V | %.2f A | PF %.3f\n",
      statusCode,
      voltage,
      current,
      powerFactor
  );
  if (statusCode > 0) {
    Serial.println(http.getString());
  }
  http.end();
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  connectWiFi();

  // Synchronize UTC time so sensor readings can include ISO timestamps.
  configTime(0, 0, "pool.ntp.org");
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    connectWiFi();
  }

  if (millis() - lastSendMs >= SEND_INTERVAL_MS) {
    lastSendMs = millis();
    sendReading();
  }
}
