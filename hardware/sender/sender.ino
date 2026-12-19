// ================================================
// SENTINEL - Sender ESP-12E (NodeMCU)  -  works anywhere
//
// Laptop  --HTTP GET /alert?type=1|2|3-->  Sender  --ESP-NOW-->  Receiver --D2--> Arduino (buzzer + LED)
//
// 1. Connects ONLY to your 2.4 GHz Wi-Fi hotspot and keeps retrying until it is on.
//    The laptop must join the same hotspot. The Receiver uses the hotspot's channel too.
// 2. (The SENTINEL-ALERT fallback below is no longer reached - kept for reference.)
//
// Laptop side: console -> Settings -> "Find NodeMCU" locates this board on any network.
// ================================================

#include <ESP8266WiFi.h>
#include <ESP8266WebServer.h>
#include <espnow.h>

extern "C" {
  #include <user_interface.h>
}

// ---------- Wi-Fi networks to try (add as many as you like) ----------
struct Net { const char* ssid; const char* pass; };
Net WIFI_LIST[] = {
  { "YOUR_WIFI_SSID", "YOUR_WIFI_PASSWORD" },   // phone hotspot ONLY (2.4 GHz) - laptop must join it too
};

// ---------- fallback network the Sender creates itself ----------
const char* AP_SSID    = "SENTINEL-ALERT";
const char* AP_PASS    = "YOUR_AP_PASSWORD";   // at least 8 characters
const int   AP_CHANNEL = 6;

// Receiver ESP-12E MAC address (printed by the receiver at boot)
uint8_t receiverMAC[] = {0x00, 0x00, 0x00, 0x00, 0x00, 0x00};   // replace with your Receiver MAC

typedef struct struct_message {
  char command;           // '1' fire, '2' ambulance, '3' police
} struct_message;

struct_message outgoingData;
ESP8266WebServer server(80);
int espnowChannel = 1;
bool ownNetwork = false;

void OnDataSent(uint8_t *mac_addr, uint8_t sendStatus) {
  Serial.print("ESP-NOW Send Status: ");
  Serial.println(sendStatus == 0 ? "SUCCESS" : "FAILED");
}

void handleAlert() {
  char type = '1';
  if (server.hasArg("type") && server.arg("type").length() > 0) type = server.arg("type")[0];
  if (type < '1' || type > '3') type = '1';
  Serial.print("Alert request from laptop, type ");
  Serial.println(type);
  outgoingData.command = type;
  esp_now_send(receiverMAC, (uint8_t *) &outgoingData, sizeof(outgoingData));
  server.send(200, "text/plain", "Alert sent to Receiver");
}

void handleRoot() {
  // the laptop's "Find NodeMCU" looks for this exact sentence - keep it
  server.send(200, "text/plain", "Sender ESP is alive and connected.");
}

void handleInfo() {
  String s = "network=" + (ownNetwork ? String(AP_SSID) : WiFi.SSID()) +
             " ip=" + (ownNetwork ? WiFi.softAPIP().toString() : WiFi.localIP().toString()) +
             " channel=" + String(espnowChannel);
  server.send(200, "text/plain", s);
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setSleepMode(WIFI_NONE_SLEEP);   // no Wi-Fi power saving: answers the laptop instantly on a hotspot
  WiFi.disconnect();

  // keep trying until the phone hotspot is on (no fallback network)
  while (WiFi.status() != WL_CONNECTED) {
    int n = WiFi.scanNetworks();
    const Net* pick = nullptr;
    for (Net &net : WIFI_LIST) {
      for (int i = 0; i < n && !pick; i++) if (WiFi.SSID(i) == net.ssid) pick = &net;
      if (pick) break;
    }
    if (!pick) { Serial.println("Hotspot not visible yet - turn it on (2.4 GHz)..."); delay(3000); continue; }
    Serial.print("Joining "); Serial.print(pick->ssid);
    WiFi.begin(pick->ssid, pick->pass);
    for (int t = 0; t < 20 && WiFi.status() != WL_CONNECTED; t++) { delay(500); Serial.print("."); }
    Serial.println();
  }

  if (WiFi.status() == WL_CONNECTED) {
    espnowChannel = WiFi.channel();
    Serial.print("Connected to "); Serial.println(WiFi.SSID());
    Serial.print("Sender IP Address: "); Serial.println(WiFi.localIP());
  } else {
    // no known Wi-Fi here -> make our own network
    WiFi.disconnect();
    WiFi.mode(WIFI_AP);
    WiFi.softAP(AP_SSID, AP_PASS, AP_CHANNEL);
    espnowChannel = AP_CHANNEL;
    ownNetwork = true;
    Serial.print("No known Wi-Fi. Created network '"); Serial.print(AP_SSID);
    Serial.print("' (password "); Serial.print(AP_PASS); Serial.println(")");
    Serial.print("Connect the laptop to it. Sender IP Address: "); Serial.println(WiFi.softAPIP());
  }
  Serial.print("Wi-Fi / ESP-NOW channel: "); Serial.println(espnowChannel);

  if (esp_now_init() != 0) {
    Serial.println("Error initializing ESP-NOW");
    return;
  }
  esp_now_set_self_role(ESP_NOW_ROLE_CONTROLLER);
  esp_now_add_peer(receiverMAC, ESP_NOW_ROLE_SLAVE, espnowChannel, NULL, 0);
  esp_now_register_send_cb(OnDataSent);

  server.on("/", handleRoot);
  server.on("/alert", handleAlert);
  server.on("/info", handleInfo);
  server.begin();
  Serial.println("Web server started. Waiting for /alert requests...");
}

void loop() {
  server.handleClient();
}
