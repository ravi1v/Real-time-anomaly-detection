// ================================================
// SENTINEL - Receiver ESP-12E (NodeMCU)  -  finds the channel by itself
//
// Sender --ESP-NOW--> Receiver --D2 HIGH for 2 s--> Arduino Uno pin 2 (buzzer + LED)
//
// ESP-NOW only works when both boards are on the same Wi-Fi channel. The Sender joins the
// phone hotspot; this receiver scans for the same SSID and switches to its channel.
// If the hotspot is not on yet it keeps rescanning, so the power-on order does not matter.
// Every 30 s it re-checks the hotspot's channel and follows it if the phone switched channel.
// ================================================

#include <ESP8266WiFi.h>
#include <espnow.h>

extern "C" {
  #include <user_interface.h>
}

#define SIGNAL_PIN D2

// same names AND same order as WIFI_LIST in the Sender, then the Sender's own network
const char* NETWORKS[] = { "YOUR_WIFI_SSID" };   // phone hotspot ONLY - same as the Sender
const int NETWORK_COUNT = sizeof(NETWORKS) / sizeof(NETWORKS[0]);

typedef struct struct_message {
  char command;           // '1' fire, '2' ambulance, '3' police
} struct_message;

struct_message incomingData;
volatile bool alertPending = false;
unsigned long signalOffAt = 0;
int currentChannel = 0;

void OnDataRecv(uint8_t *mac, uint8_t *data, uint8_t len) {
  memcpy(&incomingData, data, sizeof(incomingData));
  Serial.print("Packet received | Command: ");
  Serial.println(incomingData.command);
  if (incomingData.command >= '1' && incomingData.command <= '3') {
    alertPending = true;   // handled in loop() - no delay() inside the Wi-Fi callback
  }
}

int findChannel() {
  // same priority order as the Sender: the first name in NETWORKS that is visible wins
  int n = WiFi.scanNetworks();
  for (int k = 0; k < NETWORK_COUNT; k++) {
    for (int i = 0; i < n; i++) {
      if (WiFi.SSID(i) == NETWORKS[k]) {
        Serial.print("Found '"); Serial.print(WiFi.SSID(i));
        Serial.print("' on channel "); Serial.println(WiFi.channel(i));
        return WiFi.channel(i);
      }
    }
  }
  return 0;
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  pinMode(SIGNAL_PIN, OUTPUT);
  digitalWrite(SIGNAL_PIN, LOW);

  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();          // never auto-join a network (that could change the channel)

  Serial.println();
  Serial.print("Receiver MAC Address: ");
  Serial.println(WiFi.macAddress());

  while ((currentChannel = findChannel()) == 0) {
    Serial.println("Hotspot not visible yet - rescanning in 5 s...");
    delay(5000);
  }
  wifi_set_channel(currentChannel);

  if (esp_now_init() != 0) {
    Serial.println("Error initializing ESP-NOW");
    return;
  }
  esp_now_set_self_role(ESP_NOW_ROLE_SLAVE);
  esp_now_register_recv_cb(OnDataRecv);
  Serial.print("Receiver ready on channel ");
  Serial.println(currentChannel);
}

unsigned long lastChannelCheck = 0;

void loop() {
  // phone hotspots can switch channel (hotspot restarted, phone moved): re-check every 30 s
  // and follow it, otherwise ESP-NOW packets from the Sender would silently miss us
  if (millis() - lastChannelCheck > 30000 && !signalOffAt) {
    lastChannelCheck = millis();
    int ch = findChannel();
    if (ch && ch != currentChannel) {
      currentChannel = ch;
      wifi_set_channel(ch);
      Serial.print("Hotspot moved -> now listening on channel ");
      Serial.println(ch);
    }
    wifi_set_channel(currentChannel);     // scanning hops channels; come back to ours
  }

  if (alertPending) {
    alertPending = false;
    Serial.println("ALERT -> D2 HIGH for 2 s");
    digitalWrite(SIGNAL_PIN, HIGH);
    signalOffAt = millis() + 2000;
  }
  if (signalOffAt && millis() > signalOffAt) {
    digitalWrite(SIGNAL_PIN, LOW);
    signalOffAt = 0;
    Serial.println("D2 LOW. Ready for next signal.");
  }
}
