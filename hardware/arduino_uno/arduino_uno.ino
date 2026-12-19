// ================================================
// Real-Time Anomaly Detection Alert System
// Arduino Uno - Buzzer + LED Alert Controller
// Receives signal from ESP-12E #2 via Digital Pin 2
// Backup: also listens on Serial for '1' (USB testing)
// Buzzer driven with tone() so passive and active buzzers both beep
// ================================================

// Pin Definitions
const int BUZZER_PIN   = 8;   // Active buzzer connected to Pin 8
const int LED_PIN      = 13;  // Red LED connected to Pin 13
const int ESP_SIGNAL   = 2;   // Signal from ESP-12E #2 GPIO -> Pin 2

// Alert Duration
const int ALERT_DURATION = 2000; // 2 seconds

// State tracking
int lastEspState = LOW;

void setup() {
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
  pinMode(ESP_SIGNAL, INPUT);   // Receives HIGH from ESP-12E #2

  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(LED_PIN, LOW);

  Serial.begin(9600);
  Serial.println("Arduino Alert System Ready.");
  Serial.println("Waiting for signal...");
}

void loop() {
  // ---- Method 1: Signal from ESP-12E #2 via Pin 2 (rising edge only) ----
  int espState = digitalRead(ESP_SIGNAL);
  if (espState == HIGH && lastEspState == LOW) {
    Serial.println("ESP signal received! Triggering alert...");
    triggerAlert();
  }
  lastEspState = espState;

  // ---- Method 2: Backup - Serial USB from laptop ----
  if (Serial.available() > 0) {
    char received = Serial.read();
    if (received == '1') {
      Serial.println("Serial '1' received! Triggering alert...");
      triggerAlert();
    }
  }
}

// Beep pattern with a 2 kHz tone: works for PASSIVE buzzers (need a tone) and ACTIVE ones.
// 4 x (250 ms beep + 250 ms pause) = 2 s, LED flashes in step.
void triggerAlert() {
  Serial.println("ALERT ACTIVE - Buzzer ON (tone), LED ON");
  for (int i = 0; i < 4; i++) {
    digitalWrite(LED_PIN, HIGH);
    tone(BUZZER_PIN, 2000);
    delay(ALERT_DURATION / 8);
    noTone(BUZZER_PIN);
    digitalWrite(BUZZER_PIN, LOW);
    digitalWrite(LED_PIN, LOW);
    delay(ALERT_DURATION / 8);
  }
  Serial.println("Alert ended. Waiting for next signal...");
}
