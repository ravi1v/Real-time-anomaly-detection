"""
alert_system.py
Adds: fire detection, event-specific alerts, emergency numbers,
snapshot attached to email, per-event cooldown, and event type sent to hardware.

Put this file in the same folder as your detection script and import it.
"""

import cv2
import time
import smtplib
import requests
import numpy as np
from datetime import datetime
from email.message import EmailMessage

# ------------------------------------------------------------------
# 1. SETTINGS - edit these
# ------------------------------------------------------------------
from config import load_settings
_settings = load_settings()          # credentials now live in settings.json (not in code)
SENDER_EMAIL      = _settings["sender_email"]
SENDER_PASSWORD   = _settings["sender_password"]
RECEIVER_EMAILS   = _settings["recipients"]
SENDER_NODEMCU_IP = _settings["esp_ip"]
CAMERA_LOCATION   = _settings["camera_location"]

CONFIDENCE_THRESHOLD = 0.80   # BiGRU confidence needed to raise an alert
COOLDOWN_SECONDS     = 60     # don't repeat the same alert type within this time

# ------------------------------------------------------------------
# 2. EMERGENCY NUMBERS (India)
# ------------------------------------------------------------------
NUM = {
    "national":  "112 (National Emergency - Police/Fire/Ambulance)",
    "police":    "100 (Police)",
    "fire":      "101 (Fire Brigade)",
    "ambulance": "108 (Ambulance)",
}

# ------------------------------------------------------------------
# 3. EVENT DETAILS - what each detected class means
#    Keys must match the class names your BiGRU model outputs.
#    'code' is the number sent to the NodeMCU.
# ------------------------------------------------------------------
EVENT_INFO = {
    "Fire": {
        "code": 1, "severity": "CRITICAL",
        "purpose": "Fire / flames detected in the live camera footage.",
        "action":  "Evacuate the area immediately. Do not use lifts. Call the fire brigade.",
        "contacts": ["fire", "ambulance", "national"],
    },
    "Arson": {
        "code": 1, "severity": "CRITICAL",
        "purpose": "Arson - someone appears to be deliberately setting a fire.",
        "action":  "Evacuate the area and inform the fire brigade and police.",
        "contacts": ["fire", "police", "national"],
    },
    "Explosion": {
        "code": 1, "severity": "CRITICAL",
        "purpose": "Explosion detected in the camera footage.",
        "action":  "Move people away from the area. Call fire and ambulance services.",
        "contacts": ["fire", "ambulance", "police", "national"],
    },
    "RoadAccidents": {
        "code": 2, "severity": "CRITICAL",
        "purpose": "Road accident detected - possible injured persons.",
        "action":  "Call an ambulance. Do not move injured persons unless there is danger.",
        "contacts": ["ambulance", "police", "national"],
    },
    "Shooting": {
        "code": 3, "severity": "CRITICAL",
        "purpose": "Shooting / firearm incident detected.",
        "action":  "Take cover and stay away from the area. Call police immediately.",
        "contacts": ["police", "ambulance", "national"],
    },
    "Fighting":    {"code": 3, "severity": "HIGH",   "purpose": "Physical fight detected.",
                    "action": "Alert security staff and police.", "contacts": ["police", "national"]},
    "Assault":     {"code": 3, "severity": "HIGH",   "purpose": "Assault on a person detected.",
                    "action": "Alert police; injured person may need an ambulance.",
                    "contacts": ["police", "ambulance", "national"]},
    "Abuse":       {"code": 3, "severity": "HIGH",   "purpose": "Abuse of a person detected.",
                    "action": "Alert police and security.", "contacts": ["police", "national"]},
    "Robbery":     {"code": 3, "severity": "HIGH",   "purpose": "Robbery in progress detected.",
                    "action": "Do not confront. Inform police.", "contacts": ["police", "national"]},
    "Burglary":    {"code": 3, "severity": "HIGH",   "purpose": "Burglary / break-in detected.",
                    "action": "Inform police and security.", "contacts": ["police", "national"]},
    "Stealing":    {"code": 3, "severity": "MEDIUM", "purpose": "Theft detected.",
                    "action": "Inform security staff.", "contacts": ["police"]},
    "Shoplifting": {"code": 3, "severity": "MEDIUM", "purpose": "Shoplifting detected.",
                    "action": "Inform security staff.", "contacts": ["police"]},
    "Vandalism":   {"code": 3, "severity": "MEDIUM", "purpose": "Vandalism / property damage detected.",
                    "action": "Inform security staff.", "contacts": ["police"]},
    "Arrest":      {"code": 3, "severity": "LOW",    "purpose": "Arrest-like activity detected.",
                    "action": "Verify the situation on camera.", "contacts": ["police"]},
    # ---- emergencies recognised by the CLIP scene recogniser (emergency_clip.py) ----
    "Fight": {
        "code": 3, "severity": "HIGH",
        "purpose": "Physical fight / assault in progress.",
        "action":  "Send security to separate the people involved and call the police; check for injuries.",
        "contacts": ["police", "ambulance", "national"],
    },
    # NodeMCU codes stay 1 = fire-type, 2 = ambulance-type, 3 = police / other
    "Weapon": {
        "code": 3, "severity": "CRITICAL",
        "purpose": "Person with a weapon (gun / knife) - possible armed robbery or attack.",
        "action":  "Do not confront. Keep people away and call the police immediately.",
        "contacts": ["police", "ambulance", "national"],
    },
    "MedicalEmergency": {
        "code": 2, "severity": "CRITICAL",
        "purpose": "Person collapsed / fallen / unconscious - possible medical emergency.",
        "action":  "Send someone to help now. Check breathing, start CPR if trained, call an ambulance.",
        "contacts": ["ambulance", "national"],
    },
    "Stampede": {
        "code": 3, "severity": "CRITICAL",
        "purpose": "Crowd panic / stampede - risk of crush injuries.",
        "action":  "Open exits, stop people entering, announce calmly. Call police and ambulance.",
        "contacts": ["police", "ambulance", "national"],
    },
    "Flood": {
        "code": 3, "severity": "HIGH",
        "purpose": "Water flooding into the area.",
        "action":  "Move people to higher ground, switch off electricity if safe, call emergency services.",
        "contacts": ["fire", "national"],
    },
    "Collapse": {
        "code": 1, "severity": "CRITICAL",
        "purpose": "Building / structure collapse - people may be trapped.",
        "action":  "Keep people away from the structure. Call fire brigade and ambulance.",
        "contacts": ["fire", "ambulance", "national"],
    },
    # output of the 4-class BiGRU for every crime that is not fire / road accident
    "Anomaly": {
        "code": 3, "severity": "HIGH",
        "purpose": "Suspicious / abnormal activity detected "
                   "(e.g. fighting, assault, robbery, vandalism).",
        "action":  "Review the live footage immediately and inform security or police if required.",
        "contacts": ["police", "ambulance", "national"],
    },
}

DEFAULT_EVENT = {"code": 3, "severity": "HIGH", "purpose": "Unusual activity detected.",
                 "action": "Verify the footage and respond.", "contacts": ["national"]}

# ------------------------------------------------------------------
# 4. FIRE DETECTOR (colour + flicker, runs on every frame)
#    Step 1 - Colour : fire pixels are bright, saturated, red-orange-yellow.
#    Step 2 - Flicker: real flames change shape every frame; an orange
#                      shirt, red car or lamp stays still. We measure what
#                      fraction of the fire-coloured area changes between
#                      frames and ignore regions that don't flicker.
#    Step 3 - Time   : both must hold for several consecutive frames.
# ------------------------------------------------------------------
class FireDetector:
    def __init__(self, pixel_ratio=0.015, frames_needed=10, flicker_min=0.15):
        self.pixel_ratio   = pixel_ratio     # fraction of frame that must look like fire
        self.frames_needed = frames_needed   # consecutive frames required
        self.flicker_min   = flicker_min     # min average fraction of fire area changing per frame
        self.count = 0
        self.prev_mask = None
        self.flicker_history = []
        self.last_mask = None
        self.last_flicker = 0.0

    def check(self, frame):
        small = cv2.resize(frame, (320, 240))
        blur  = cv2.GaussianBlur(small, (5, 5), 0)
        hsv   = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)

        lower = np.array([0, 120, 200])     # H, S, V
        upper = np.array([35, 255, 255])
        mask  = cv2.inRange(hsv, lower, upper)
        mask  = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))

        ratio = cv2.countNonZero(mask) / mask.size

        # Flicker = pixels that changed fire/not-fire, divided by total fire area
        flicker = 0.0
        if self.prev_mask is not None:
            changed = cv2.countNonZero(cv2.bitwise_xor(mask, self.prev_mask))
            area    = cv2.countNonZero(cv2.bitwise_or(mask, self.prev_mask))
            flicker = changed / area if area > 0 else 0.0
        self.prev_mask = mask

        # Average flicker over the recent frames (single frames are noisy)
        self.flicker_history.append(flicker)
        self.flicker_history = self.flicker_history[-self.frames_needed:]
        avg_flicker = sum(self.flicker_history) / len(self.flicker_history)

        self.last_mask    = mask
        self.last_flicker = avg_flicker

        looks_like_fire = ratio > self.pixel_ratio
        self.count = self.count + 1 if looks_like_fire else 0

        is_fire = self.count >= self.frames_needed and avg_flicker >= self.flicker_min
        return is_fire, ratio

# ------------------------------------------------------------------
# 5. ALERT MANAGER
# ------------------------------------------------------------------
_last_sent = {}

def _on_cooldown(event):
    now = time.time()
    if now - _last_sent.get(event, 0) < COOLDOWN_SECONDS:
        return True
    _last_sent[event] = now
    return False

def build_message(event, confidence):
    info = EVENT_INFO.get(event, DEFAULT_EVENT)
    now  = datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")
    contacts = "\n".join(f"  - {NUM[c]}" for c in info["contacts"])

    subject = f"[{info['severity']}] {event.upper()} ALERT - {CAMERA_LOCATION}"
    body = (
        f"EMERGENCY ALERT - AI Surveillance System\n"
        f"{'=' * 45}\n\n"
        f"Event Type   : {event}\n"
        f"Purpose      : {info['purpose']}\n"
        f"Severity     : {info['severity']}\n"
        f"Confidence   : {confidence * 100:.1f}%\n"
        f"Date & Time  : {now}\n"
        f"Location     : {CAMERA_LOCATION}\n\n"
        f"Recommended Action:\n  {info['action']}\n\n"
        f"Emergency Numbers to Contact:\n{contacts}\n\n"
        f"A snapshot from the camera is attached.\n"
        f"This is an automated alert. Please verify the footage."
    )
    # short version for SMS (keep under ~300 characters)
    sms = (f"{info['severity']} ALERT: {event} at {CAMERA_LOCATION}, {now}. "
           f"{info['purpose']} Call: " + ", ".join(NUM[c].split(' ')[0] for c in info["contacts"]))
    return subject, body, sms

def send_email(subject, body, frame=None):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"]    = SENDER_EMAIL
    msg["To"]      = ", ".join(RECEIVER_EMAILS)
    msg.set_content(body)
    if frame is not None:
        ok, jpg = cv2.imencode(".jpg", frame)
        if ok:
            msg.add_attachment(jpg.tobytes(), maintype="image",
                               subtype="jpeg", filename="snapshot.jpg")
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as s:
            s.login(SENDER_EMAIL, SENDER_PASSWORD)
            s.send_message(msg)
        print("[EMAIL] Sent:", subject)
    except Exception as e:
        print("[EMAIL] Failed:", e)

def trigger_hardware(event):
    code = EVENT_INFO.get(event, DEFAULT_EVENT)["code"]
    try:
        requests.get(f"http://{SENDER_NODEMCU_IP}/alert",
                     params={"type": code}, timeout=2)
        print(f"[HARDWARE] Triggered (type={code})")
    except Exception as e:
        print("[HARDWARE] Failed:", e)

def raise_alert(event, confidence, frame=None, send_sms_func=None):
    """Call this whenever something is detected. Handles cooldown itself."""
    if _on_cooldown(event):
        return
    subject, body, sms = build_message(event, confidence)
    print("\n" + body + "\n")
    trigger_hardware(event)          # fastest first: buzzer
    send_email(subject, body, frame)
    if send_sms_func:                # plug in your existing SMS function
        send_sms_func(sms)