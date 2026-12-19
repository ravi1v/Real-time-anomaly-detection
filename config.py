# ================================================
# config.py - one settings file for the whole system
#
# Settings live in settings.json (created on first run, edited from the app's
# Settings page or by hand). settings.json holds your e-mail password and SMS keys, so it is
# listed in .gitignore - share settings.example.json instead.
# ================================================

import json
import os

BASE_PATH     = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(BASE_PATH, "settings.json")
ALERT_LOG     = os.path.join(BASE_PATH, "alerts_log.csv")
SNAPSHOT_DIR  = os.path.join(BASE_PATH, "alert_snapshots")

DEFAULTS = {
    # where the camera is (written in every alert)
    "camera_location": "Main Gate Camera",

    # alert channels
    "email_enabled":    True,
    "hardware_enabled": True,
    "popup_enabled":    True,
    "sender_email":     "",
    "sender_password":  "",       # Gmail App Password, not the normal password
    "recipients":       [],
    "esp_ip":           "192.168.0.6",   # Sender NodeMCU, receives GET /alert?type=1|2|3

    # SMS alerts (one short text per alert to every number)
    "sms_enabled":   False,
    "sms_provider":  "twilio",   # "twilio" (worldwide) or "fast2sms" (India)
    "sms_numbers":   [],         # Twilio: +91XXXXXXXXXX   Fast2SMS: 10-digit mobile number
    "twilio_sid":    "",
    "twilio_token":  "",
    "twilio_from":   "",         # your Twilio phone number, e.g. +1XXXXXXXXXX
    "fast2sms_key":  "",

    # Telegram alerts (free): bot from @BotFather, message + snapshot photo to every chat
    "telegram_enabled":  False,
    "telegram_token":    "",
    "telegram_chat_ids": [],     # filled automatically by "Connect" after you press Start in the bot

    # detection
    "model":          "4-class v2 (final)",
    "threshold":      0.7,   # a check is abnormal when 1 - P(Normal) >= this
    "confirm_window": 10,    # look at the last N checks (3 checks per second)
    "confirm_hits":   7,     # ...and alert when this many were abnormal
    "cooldown_s":     30,    # min seconds between alerts of the same type

    # CLIP scene recogniser (fire, explosion, accident, fight, weapon, medical emergency,
    # stampede, flood, vandalism, collapse)
    "clip_enabled":   True,
    "clip_threshold": 0.6,   # averaged category score (2 s) needed to alert (road accidents: 0.7)

    # fire detector (colour + flicker)
    "fire_enabled":       True,
    "fire_pixel_ratio":   0.015,
    "fire_frames_needed": 10,
    "fire_flicker_min":   0.15,
}


def load_settings():
    settings = dict(DEFAULTS)
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            settings.update(json.load(f))
    else:
        save_settings(settings)
    return settings


def detector_params(s):
    """Settings -> parameters for hybrid.HybridDetector."""
    keys = ["threshold", "confirm_window", "confirm_hits", "clip_enabled", "clip_threshold",
            "fire_enabled", "fire_pixel_ratio", "fire_frames_needed", "fire_flicker_min"]
    return {k: s[k] for k in keys}


SECRET_KEYS = ("sender_password", "twilio_token", "fast2sms_key", "telegram_token")   # never sent back to the browser


def save_settings(settings):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
