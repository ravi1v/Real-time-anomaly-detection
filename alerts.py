# ================================================
# alerts.py - sends every alert channel for a detected event
#   e-mail (with snapshot) | Telegram (with snapshot) | SMS (Twilio / Fast2SMS) | NodeMCU buzzer |
#   desktop popup | CSV log + snapshot
# Used by the app and by 3_realtime_detect.py. Settings come from settings.json.
# ================================================

import csv
import os
import smtplib
import threading
import time
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import cv2
import requests

from alert_system import EVENT_INFO, DEFAULT_EVENT, NUM
from config import ALERT_LOG, SNAPSHOT_DIR

LOG_HEADER = ["timestamp", "event", "detail", "source", "verified", "snapshot"]
_log_lock = threading.Lock()


def event_info(event):
    return EVENT_INFO.get(event, DEFAULT_EVENT)


def build_alert_text(event, timestamp, detail, location):
    info     = event_info(event)
    contacts = "\n".join(f"  - {NUM[c]}" for c in info["contacts"])
    subject  = f"🚨 [{info['severity']}] {event.upper()} ALERT — {timestamp}"
    body = f"""
EMERGENCY ALERT - AI Public Safety Surveillance System
======================================================

Alert Type      : {event}
Purpose         : {info['purpose']}
Severity        : {info['severity']}
Detection Detail: {detail}
Time Detected   : {timestamp}
Location        : {location}

Recommended Action:
  {info['action']}

Emergency Numbers to Contact:
{contacts}

A snapshot from the camera is attached to this email.
Please verify the surveillance feed immediately.

-- Automated Alert System
   Real-Time Anomaly Detection using OpenCV and Deep Learning
"""
    numbers = ", ".join(NUM[c].split(" ")[0] for c in info["contacts"])
    popup   = f"{event} detected at {timestamp[-8:]}\nCall: {numbers}"
    return subject, body, popup


def build_sms_text(event, timestamp, location):
    """Short plain-text SMS (no emoji, so it stays in 1-2 GSM segments)."""
    info = event_info(event)
    numbers = ", ".join(NUM[c].split(" ")[0] for c in info["contacts"])
    where = location.split(",")[0][:32]            # camera name only - keeps it to one 160-char SMS
    head = f"ALERT {info['severity']}: {event} - {where} {timestamp[-8:-3]}. "
    tail = f" Call {numbers}."
    action = info["action"]
    room = 160 - len(head) - len(tail)                 # one SMS segment
    if len(action) > room:
        action = action[:room - 2].rsplit(" ", 1)[0].rstrip(".,") + ".."
    return head + action + tail


SEVERITY_ICON = {"CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🟡", "LOW": "⚪"}


def build_telegram_text(event, timestamp, detail, location):
    """Telegram caption (<= 1024 chars, plain text)."""
    info = event_info(event)
    contacts = "  ".join(NUM[c].split(" ")[0] + " " + NUM[c].split("(", 1)[1].split(")")[0].split(" -")[0]
                         for c in info["contacts"])
    lines = [f"🚨 {event.upper()} ALERT",
             f"{SEVERITY_ICON.get(info['severity'], '')} Severity: {info['severity']}",
             f"📍 {location}",
             f"🕒 {timestamp}",
             "",
             info["purpose"],
             "",
             f"✅ Action: {info['action']}",
             f"📞 Call: {contacts}",
             "",
             f"🔎 {detail}"]
    text = chr(10).join(lines)
    return text[:1020]


def telegram_api(token, method, **kw):
    r = requests.post(f"https://api.telegram.org/bot{token}/{method}", timeout=20, **kw)
    return r.json()


def telegram_find_chats(token):
    """Bot username + every chat that has messaged the bot (user must press Start first)."""
    me = telegram_api(token, "getMe")
    if not me.get("ok"):
        raise ValueError(me.get("description", "invalid bot token"))
    upd = telegram_api(token, "getUpdates", data={"limit": 100})
    chats = {}
    for u in upd.get("result", []):
        msg = u.get("message") or u.get("my_chat_member") or u.get("channel_post") or {}
        c = msg.get("chat")
        if c:
            name = c.get("title") or " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x) or c.get("username", "")
            chats[str(c["id"])] = name
    return me["result"]["username"], [{"id": k, "name": v} for k, v in chats.items()]


def log_alert(timestamp, event, detail, source, snapshot=""):
    """Append to alerts_log.csv. Fill 'verified' later with REAL or FALSE."""
    with _log_lock:
        new_file = not os.path.exists(ALERT_LOG)
        with open(ALERT_LOG, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new_file:
                w.writerow(LOG_HEADER)
            w.writerow([timestamp, event, detail, source, "", snapshot])


class AlertDispatcher:
    def __init__(self, settings, source="camera", on_status=print):
        self.s = settings
        self.source = str(source)
        self.on_status = on_status        # receives short status lines (console / app)
        self.last_alert = {}

    # ---------- channels ----------
    def send_hardware(self, event):
        code = event_info(event)["code"]
        try:
            r = requests.get(f"http://{self.s['esp_ip']}/alert", params={"type": code}, timeout=4)
            self.on_status(f"[ESP] type={code} -> HTTP {r.status_code}")
        except requests.exceptions.RequestException:
            self.on_status("[ESP] NodeMCU not reachable - skipped hardware alert")

    def send_email(self, subject, body, frame):
        if not (self.s["sender_email"] and self.s["sender_password"] and self.s["recipients"]):
            self.on_status("[EMAIL] not configured - skipped")
            return
        try:
            jpg = None
            if frame is not None:
                ok, buf = cv2.imencode(".jpg", frame)
                jpg = buf.tobytes() if ok else None
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
                server.login(self.s["sender_email"], self.s["sender_password"])
                for to in self.s["recipients"]:
                    msg = MIMEMultipart()
                    msg["From"], msg["To"], msg["Subject"] = self.s["sender_email"], to, subject
                    msg.attach(MIMEText(body, "plain"))
                    if jpg:
                        img = MIMEImage(jpg, name="snapshot.jpg")
                        img.add_header("Content-Disposition", "attachment", filename="snapshot.jpg")
                        msg.attach(img)
                    server.send_message(msg)
                    self.on_status(f"[EMAIL] sent to {to}")
        except Exception as e:
            self.on_status(f"[EMAIL] error: {e}")

    def send_telegram(self, text, frame):
        token, chats = self.s.get("telegram_token"), [str(c).strip() for c in self.s.get("telegram_chat_ids", []) if str(c).strip()]
        if not (token and chats):
            self.on_status("[TELEGRAM] not connected - skipped")
            return
        jpg = None
        if frame is not None:
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            jpg = buf.tobytes() if ok else None
        for chat in chats:
            try:
                if jpg:
                    res = telegram_api(token, "sendPhoto", data={"chat_id": chat, "caption": text},
                                       files={"photo": ("snapshot.jpg", jpg, "image/jpeg")})
                else:
                    res = telegram_api(token, "sendMessage", data={"chat_id": chat, "text": text})
                self.on_status(f"[TELEGRAM] sent to {chat}" if res.get("ok")
                               else f"[TELEGRAM] {chat}: {res.get('description', 'error')}")
            except requests.exceptions.RequestException as e:
                self.on_status(f"[TELEGRAM] network error: {e}")

    def send_sms(self, text):
        numbers = [n.strip() for n in self.s.get("sms_numbers", []) if n.strip()]
        provider = self.s.get("sms_provider", "twilio")
        if not numbers:
            self.on_status("[SMS] no phone numbers - skipped")
            return
        try:
            if provider == "twilio":
                sid, token, sender = self.s.get("twilio_sid"), self.s.get("twilio_token"), self.s.get("twilio_from")
                if not (sid and token and sender):
                    self.on_status("[SMS] Twilio not configured - skipped")
                    return
                for to in numbers:
                    r = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                                      data={"From": sender, "To": to, "Body": text}, auth=(sid, token), timeout=10)
                    if r.status_code in (200, 201):
                        self.on_status(f"[SMS] sent to {to}")
                    else:
                        self.on_status(f"[SMS] {to}: Twilio error {r.status_code} - {r.json().get('message', r.text)[:120]}")
            elif provider == "fast2sms":
                key = self.s.get("fast2sms_key")
                if not key:
                    self.on_status("[SMS] Fast2SMS not configured - skipped")
                    return
                digits = ["".join(ch for ch in n if ch.isdigit())[-10:] for n in numbers]
                r = requests.post("https://www.fast2sms.com/dev/bulkV2", headers={"authorization": key},
                                  json={"route": "q", "message": text, "numbers": ",".join(digits)}, timeout=10)
                body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
                if body.get("return") is True:
                    self.on_status(f"[SMS] sent to {', '.join(digits)}")
                else:
                    self.on_status(f"[SMS] Fast2SMS error {r.status_code} - {str(body.get('message', r.text))[:120]}")
            else:
                self.on_status(f"[SMS] unknown provider '{provider}'")
        except requests.exceptions.RequestException as e:
            self.on_status(f"[SMS] network error: {e}")

    def show_popup(self, event, text):
        try:
            from plyer import notification
            notification.notify(title=f"🚨 {event.upper()} ALERT", message=text,
                                app_name="Anomaly Detection System", timeout=10)
        except Exception as e:
            self.on_status(f"[POPUP] error: {e}")

    # ---------- entry point ----------
    def can_alert(self, event):
        return time.time() - self.last_alert.get(event, 0) > self.s["cooldown_s"]

    def alert(self, event, detail, frame=None, force=False):
        """Raise all enabled channels in background threads. Returns True if sent."""
        if not (force or self.can_alert(event)):
            return False
        self.last_alert[event] = time.time()
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        subject, body, popup = build_alert_text(event, timestamp, detail, self.s["camera_location"])

        snapshot = ""
        if frame is not None:
            os.makedirs(SNAPSHOT_DIR, exist_ok=True)
            snapshot = os.path.join(SNAPSHOT_DIR, f"{time.strftime('%Y%m%d_%H%M%S')}_{event}.jpg")
            cv2.imwrite(snapshot, frame)
            snapshot = os.path.relpath(snapshot, os.path.dirname(SNAPSHOT_DIR))
        log_alert(timestamp, event, detail, self.source, snapshot)
        self.on_status(f"🚨 {event.upper()} at {timestamp} - {detail}")

        jobs = []
        if self.s["hardware_enabled"]:
            jobs.append((self.send_hardware, (event,)))
        if self.s["email_enabled"]:
            jobs.append((self.send_email, (subject, body, None if frame is None else frame.copy())))
        if self.s["popup_enabled"]:
            jobs.append((self.show_popup, (event, popup)))
        if self.s.get("telegram_enabled"):
            jobs.append((self.send_telegram, (build_telegram_text(event, timestamp, detail, self.s["camera_location"]),
                                              None if frame is None else frame.copy())))
        if self.s.get("sms_enabled"):
            jobs.append((self.send_sms, (build_sms_text(event, timestamp, self.s["camera_location"]),)))
        for fn, args in jobs:
            threading.Thread(target=fn, args=args, daemon=True).start()
        return True
