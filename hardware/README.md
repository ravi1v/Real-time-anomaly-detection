# SENTINEL hardware - buzzer + LED alert (phone hotspot only)

```
Laptop (server.py) --HTTP /alert?type=1|2|3--> Sender ESP-12E --ESP-NOW--> Receiver ESP-12E --D2--> Arduino Uno pin 2
                    all on the phone hotspot "<YOUR_WIFI_SSID>"                                 buzzer pin 8, LED pin 13
```

| Folder | Board | Flash with (Arduino IDE / arduino-cli) |
|---|---|---|
| `sender/sender.ino` | Sender ESP-12E (MAC `<SENDER_MAC>`) | board "NodeMCU 1.0 (ESP-12E Module)" |
| `receiver/receiver.ino` | Receiver ESP-12E (MAC `<RECEIVER_MAC>`) | same |
| `arduino_uno/arduino_uno.ino` | Arduino Uno | board "Arduino Uno" (unchanged) |

## How it connects
- Both NodeMCUs connect **only** to your configured phone hotspot **"<YOUR_WIFI_SSID>" / `<YOUR_WIFI_PASSWORD>`** (must be **2.4 GHz**).
  Home Wi-Fi is ignored. If the hotspot is off they keep waiting and join as soon as it is on.
- The Receiver scans for `<YOUR_WIFI_SSID>` and uses its channel for ESP-NOW (no fixed channel).
- The Sender has Wi-Fi power-saving off, so it answers the laptop instantly on a hotspot.
- The Receiver re-checks the hotspot's channel every 30 s and follows it (phones can switch channel
  when the hotspot restarts - before this fix the buzzer went silent until the Receiver was reset).
- The Arduino drives the buzzer with a 2 kHz tone pattern (4 beeps in 2 s): works with passive and
  active buzzers.

## Every time (home or public place)
1. Phone hotspot **ON** (2.4 GHz, mobile data on for Telegram / e-mail).
2. Power the boards (any order).
3. Laptop joins **"<YOUR_WIFI_SSID>"**.
4. `python server.py` → console → **Settings → Find NodeMCU** → **Test buzzer**.

Serial Monitor (115200 baud) shows "Connected to <SSID> / Sender IP / channel" (Sender) and
"Found '<SSID>' on channel N / Receiver ready" (Receiver).

Tested 21-10-2026: laptop, Sender (`<sender-ip>`) and Receiver all on the same 2.4 GHz hotspot;
Find NodeMCU 6 s; Test buzzer x3 -> Receiver "Packet received" -> Arduino "Buzzer ON, LED ON" (0.1-0.6 s).

21-10-2026 (after fixes): 6 alerts over 70 s across two channel re-checks -> 6/6 beeps.
