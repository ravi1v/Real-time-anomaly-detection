# ================================================
# server.py - SENTINEL: one app for everything
#
#   python server.py   ->  http://localhost:8000
#     /              3D landing page        (website/out, built with `npm run build`)
#     /console/      live operator console  (same website, talks to the API below)
#     /api/...       detection + alert API  (this file)
#
# The API wraps the same pieces the scripts use:
#   HybridDetector (BiGRU + CLIP + fire detector), AlertDispatcher (e-mail, NodeMCU,
#   popup, CSV log), settings.json, analyse_video().
# ================================================

import warnings
warnings.filterwarnings("ignore")      # library deprecation notices - keep the console window clean

import asyncio
import csv
import json
import os
import threading
import time
import uuid
from collections import deque

import cv2
import numpy as np
import pandas as pd
import uvicorn
from fastapi import Body, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

import config
from alert_system import EVENT_INFO, DEFAULT_EVENT
from alerts import AlertDispatcher, LOG_HEADER, build_sms_text, build_telegram_text, telegram_find_chats
from detector_core import (MODEL_PATHS, SEQUENCE_LEN, FeatureExtractor, analyse_video,
                           draw_overlay, is_file_source, load_bigru, open_source)
from hybrid import HybridDetector

BASE = config.BASE_PATH
WEB_OUT = os.path.join(BASE, "website", "out")
UPLOAD_DIR = os.path.join(BASE, "uploads")
BENCH = os.path.join(BASE, "youtube_tests", "benchmark")
VIDEO_EXT = (".mp4", ".avi", ".mov", ".mkv")

from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(_app):
    # load the models in the background so the first Start is instant
    threading.Thread(target=lambda: Models.load(settings()["model"]), daemon=True).start()
    yield


app = FastAPI(title="SENTINEL API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"],
                   allow_headers=["*"])

# ================================================
# MODELS - loaded once, in the background at startup
# ================================================
class Models:
    lock = threading.Lock()
    extractor = None
    clip = None
    bigru = {}
    status = "loading"

    @classmethod
    def load(cls, model_name):
        with cls.lock:
            if cls.extractor is None:
                cls.extractor = FeatureExtractor()
            if model_name not in cls.bigru:
                cls.bigru[model_name] = load_bigru(MODEL_PATHS[model_name])
            if cls.clip is None:
                from emergency_clip import SceneClassifier
                cls.clip = SceneClassifier()
            cls.status = "ready"

    @classmethod
    def detector(cls, settings):
        cls.load(settings["model"])
        return HybridDetector(params=config.detector_params(settings), load_models=False,
                              extractor=cls.extractor, model=cls.bigru[settings["model"]],
                              clip=cls.clip if settings["clip_enabled"] else None)


def settings():
    return config.load_settings()


def severity_of(event):
    return EVENT_INFO.get(event, DEFAULT_EVENT)["severity"]


def jpeg(frame, width=960, quality=80):
    h, w = frame.shape[:2]
    if w > width:
        frame = cv2.resize(frame, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buf.tobytes() if ok else None


def no_signal_frame(text="NO SIGNAL"):
    img = np.zeros((540, 960, 3), np.uint8)
    img[:] = (10, 8, 5)
    for y in range(0, 540, 3):
        img[y, :] = (16, 13, 9)
    cv2.putText(img, text, (330, 285), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (238, 211, 34), 2, cv2.LINE_AA)
    return jpeg(img)


NO_SIGNAL = no_signal_frame()


# ================================================
# LIVE SESSION - one detection loop in a background thread
# ================================================
class LiveSession(threading.Thread):
    def __init__(self, source, label):
        super().__init__(daemon=True)
        self.source, self.label = source, label
        self.s = settings()
        self.stop_flag = threading.Event()
        self.frame_jpeg, self.frame_id, self.last_frame = NO_SIGNAL, 0, None
        self.events = deque(maxlen=50)
        self.channel_log = deque(maxlen=30)
        self.error = None
        self.phase = "starting"
        self.state = {}
        self.proc_fps = 0.0
        self.t = 0.0
        self.hold = None            # (event, until_t): keep the alarm on screen for a few seconds
        self.dispatcher = AlertDispatcher(self.s, source=label, on_status=self.channel_log.append)

    def run(self):
        try:
            self.phase = "loading models"
            det = Models.detector(self.s)
            self.det = det
            cap = open_source(self.source)
            if not cap.isOpened():
                raise RuntimeError(f"Cannot open source: {self.label}")
            from_file = is_file_source(self.source)
            fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
            self.phase = "running"
            t0, idx, last_enc, failures, ticks = time.time(), 0, 0.0, 0, deque(maxlen=30)
            while not self.stop_flag.is_set():
                ok, frame = cap.read()
                if not ok:
                    if from_file:
                        self.phase = "finished"
                        break
                    failures += 1
                    if failures > 50:
                        raise RuntimeError("Camera disconnected")
                    time.sleep(0.1)
                    continue
                failures = 0
                if from_file:                       # play files at real speed, sample by video time
                    t = idx / fps
                    ahead = t0 + t - time.time()
                    if ahead > 0:
                        time.sleep(ahead)
                else:
                    t = time.time() - t0
                idx += 1
                self.t = t
                state, events = det.process(frame, t)
                shown = draw_overlay(frame, state, det.confirm_hits)
                if events:
                    self.hold = (events[0][0], t + 3.0)
                for ev, detail in events:
                    if self.dispatcher.alert(ev, detail, shown):
                        self.events.appendleft({"time": time.strftime("%H:%M:%S"), "videoTime": round(t, 1),
                                                "event": ev, "detail": detail, "severity": severity_of(ev)})
                self.last_frame = frame
                self.state = self.snapshot(state)
                ticks.append(time.time())
                if len(ticks) > 1:
                    self.proc_fps = (len(ticks) - 1) / max(ticks[-1] - ticks[0], 1e-6)
                if time.time() - last_enc > 1 / 15:        # stream ~15 fps
                    last_enc = time.time()
                    # the console draws its own HUD, so stream the clean frame (snapshots keep the overlay)
                    self.frame_jpeg = jpeg(frame) or self.frame_jpeg
                    self.frame_id += 1
            cap.release()
        except Exception as e:                      # surfaced to the console
            self.error = str(e)
            self.phase = "error"
        if self.phase not in ("finished", "error"):
            self.phase = "stopped"

    def snapshot(self, s):
        det = self.det
        alarm, event = bool(s["anomaly"]), s["event"]
        if not alarm and self.hold and self.t <= self.hold[1]:
            alarm, event = True, self.hold[0]
        if alarm:
            status = event
        elif s["fire"]:
            status = "Fire"
        elif s["buffer"] < SEQUENCE_LEN:
            status = "Warming up"
        elif s["hits"] > 0:
            status = "Suspicious"
        else:
            status = "Normal"
        scene = sorted(((n, float(p)) for n, p in (s.get("clip") or {}).items()), key=lambda x: -x[1])
        return {
            "status": status, "score": round(float(s["score"]), 4),
            "hits": s["hits"], "confirmHits": det.confirm_hits,
            "buffer": s["buffer"], "sequenceLen": SEQUENCE_LEN,
            "bigru": ({n: round(float(p), 4) for n, p in zip(det.class_names, s["probs"])}
                      if s["probs"] is not None else None),
            "scene": [{"name": n, "p": round(p, 4)} for n, p in scene[:5]],
            "fire": bool(s["fire"]), "fireRatio": round(float(s["fire_ratio"]), 4),
            "alarm": alarm, "event": event,
            "severity": severity_of(event) if alarm else None,
            "anomalyCount": s["anomaly_count"], "fireCount": s["fire_count"],
        }

    def public(self):
        return {"running": self.is_alive() and self.phase in ("starting", "loading models", "running"),
                "phase": self.phase, "error": self.error, "source": self.label,
                "videoTime": round(self.t, 1), "procFps": round(self.proc_fps, 1),
                "state": self.state, "events": list(self.events), "channels": list(self.channel_log)[-8:]}


live: LiveSession | None = None


# ================================================
# API - status / sources
# ================================================
@app.get("/api/status")
def status():
    s = settings()
    return {"models": Models.status, "model": s["model"], "models_available": list(MODEL_PATHS),
            "clip": s["clip_enabled"], "location": s["camera_location"],
            "live": live.public()["running"] if live else False}


@app.get("/api/videos")
def videos():
    groups = []
    root = [f for f in sorted(os.listdir(BASE)) if f.lower().endswith(VIDEO_EXT)]
    groups.append({"group": "Project", "items": [{"path": f, "label": f} for f in root]})
    if os.path.isdir(UPLOAD_DIR):
        up = [f for f in sorted(os.listdir(UPLOAD_DIR)) if f.lower().endswith(VIDEO_EXT)]
        groups.append({"group": "Uploads", "items": [{"path": f"uploads/{f}", "label": f} for f in up]})
    labels = os.path.join(BENCH, "labels.csv")
    if os.path.exists(labels):
        lab = pd.read_csv(labels)
        items = [{"path": f"youtube_tests/benchmark/{r.video_id}.mp4", "label": f"{r.category} - {r.video_id}"}
                 for r in lab.sort_values("category").itertuples()
                 if os.path.exists(os.path.join(BENCH, f"{r.video_id}.mp4"))]
        groups.append({"group": "Benchmark (YouTube CCTV)", "items": items})
    return [g for g in groups if g["items"]]


def resolve_video(rel):
    path = os.path.normpath(os.path.join(BASE, rel))
    if not path.startswith(os.path.normpath(BASE)) or not os.path.isfile(path):
        raise HTTPException(404, "video not found")
    return path


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    name = os.path.basename(file.filename or "")
    if not name.lower().endswith(VIDEO_EXT):
        raise HTTPException(400, "unsupported file type")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        while chunk := await file.read(1 << 20):
            f.write(chunk)
    return {"path": f"uploads/{name}"}


# ================================================
# API - live monitoring
# ================================================
@app.post("/api/live/start")
def live_start(body: dict = Body(...)):
    global live
    if live and live.public()["running"]:
        raise HTTPException(409, "already running")
    kind, value = body.get("kind"), str(body.get("value", "")).strip()
    if kind == "file":
        source, label = resolve_video(value), os.path.basename(value)
    elif kind == "webcam":
        source, label = str(int(value or 0)), f"webcam {int(value or 0)}"
    elif kind == "screen":
        source, label = "screen", "screen (left half)"
    elif kind == "url":
        if not value:
            raise HTTPException(400, "URL required")
        source, label = value, value
    else:
        raise HTTPException(400, "unknown source kind")
    live = LiveSession(source, label)
    live.start()
    return live.public()


@app.post("/api/live/stop")
def live_stop():
    if live:
        live.stop_flag.set()
    return {"ok": True}


@app.get("/api/live/state")
def live_state():
    return live.public() if live else {"running": False, "phase": "idle", "events": [], "state": {}}


@app.get("/api/live/events")
async def live_events():
    """Server-sent events: the live state ~5 times per second."""
    async def gen():
        while True:
            data = live.public() if live else {"running": False, "phase": "idle", "events": [], "state": {}}
            yield f"data: {json.dumps(data)}\n\n"
            await asyncio.sleep(0.2)
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/live/stream")
async def live_stream():
    """MJPEG stream of the annotated frames (works directly in an <img> tag)."""
    async def gen():
        last = -1
        while True:
            if live and live.frame_id != last:
                last, data = live.frame_id, live.frame_jpeg
            elif not live or not live.public()["running"]:
                data = live.frame_jpeg if live and live.frame_id else NO_SIGNAL
                await asyncio.sleep(0.5)
            else:
                await asyncio.sleep(0.02)
                continue
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + data + b"\r\n"
    return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.post("/api/live/test-alert")
def test_alert(body: dict = Body(...)):
    ev = body.get("event", "Anomaly")
    d = live.dispatcher if live else AlertDispatcher(settings(), "manual test")
    frame = live.last_frame if live else None
    d.alert(ev, f"Manual test alert ({ev}) from the console", frame, force=True)
    if live:
        live.events.appendleft({"time": time.strftime("%H:%M:%S"), "videoTime": round(live.t, 1), "event": ev,
                                "detail": "Manual test alert", "severity": severity_of(ev)})
    return {"ok": True}


# ================================================
# API - offline video analysis (background jobs)
# ================================================
jobs = {}


@app.post("/api/analyse")
def analyse_start(body: dict = Body(...)):
    path = resolve_video(body.get("path", ""))
    send = bool(body.get("sendAlerts"))
    job_id = uuid.uuid4().hex[:10]
    jobs[job_id] = {"id": job_id, "status": "running", "progress": 0.0, "video": os.path.basename(path)}

    def work():
        job = jobs[job_id]
        try:
            s = settings()
            det = Models.detector(s)
            t0 = time.time()
            timeline, events, snaps, info = analyse_video(
                path, det, progress=lambda p: job.__setitem__("progress", round(p, 3)))
            snap_dir = os.path.join(config.SNAPSHOT_DIR, "analysis")
            os.makedirs(snap_dir, exist_ok=True)
            out_events = []
            disp = AlertDispatcher(s, source=os.path.basename(path), on_status=lambda m: None) if send else None
            for i, e in enumerate(events):
                snap = ""
                if i in snaps:
                    snap = f"analysis/{job_id}_{i}.jpg"
                    cv2.imwrite(os.path.join(config.SNAPSHOT_DIR, snap), snaps[i])
                    if disp:
                        disp.alert(e["event"], f"[{os.path.basename(path)} @ {e['time_s']}s] {e['detail']}",
                                   snaps[i], force=True)
                out_events.append({**e, "severity": severity_of(e["event"]),
                                   "snapshot": f"/api/snapshots/{snap}" if snap else ""})
            info["runtime_s"] = round(time.time() - t0, 1)
            job.update(status="done", progress=1.0, timeline=timeline, events=out_events, info=info,
                       classNames=det.class_names)
        except Exception as ex:
            job.update(status="error", error=str(ex))

    threading.Thread(target=work, daemon=True).start()
    return {"id": job_id}


@app.get("/api/analyse/{job_id}")
def analyse_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "unknown job")
    return jobs[job_id]


# ================================================
# API - alert log + snapshots
# ================================================
def read_log():
    if not os.path.exists(config.ALERT_LOG):
        return pd.DataFrame(columns=LOG_HEADER)
    df = pd.read_csv(config.ALERT_LOG, dtype=str).fillna("")
    for c in LOG_HEADER:
        if c not in df:
            df[c] = ""
    return df[LOG_HEADER]


@app.get("/api/alerts")
def alerts():
    df = read_log()
    rows = []
    for i, r in df.iterrows():
        snap = r["snapshot"].replace("\\", "/")
        if snap.startswith("alert_snapshots/"):
            snap = snap[len("alert_snapshots/"):]
        rows.append({"id": int(i), **r.to_dict(), "severity": severity_of(r["event"]),
                     "snapshot": f"/api/snapshots/{snap}" if snap else ""})
    real, false = (df["verified"] == "REAL").sum(), (df["verified"] == "FALSE").sum()
    return {"rows": rows[::-1], "total": len(df), "real": int(real), "false": int(false)}


@app.patch("/api/alerts/{row_id}")
def alert_verify(row_id: int, body: dict = Body(...)):
    v = body.get("verified", "")
    if v not in ("", "REAL", "FALSE"):
        raise HTTPException(400, "verified must be REAL, FALSE or empty")
    df = read_log()
    if row_id < 0 or row_id >= len(df):
        raise HTTPException(404, "no such alert")
    df.loc[row_id, "verified"] = v
    df.to_csv(config.ALERT_LOG, index=False)
    return {"ok": True}


@app.get("/api/snapshots/{path:path}")
def snapshot(path: str):
    full = os.path.normpath(os.path.join(config.SNAPSHOT_DIR, path))
    if not full.startswith(os.path.normpath(config.SNAPSHOT_DIR)) or not os.path.isfile(full):
        raise HTTPException(404)
    return FileResponse(full)


# ================================================
# API - settings + channel tests
# ================================================
@app.get("/api/settings")
def get_settings():
    s = settings()
    # secrets never leave the server: send empty fields + "is it set" flags
    return {**s, **{k: "" for k in config.SECRET_KEYS},
            "has_password": bool(s["sender_password"]), "has_twilio_token": bool(s["twilio_token"]),
            "has_fast2sms_key": bool(s["fast2sms_key"]), "has_telegram_token": bool(s["telegram_token"]),
            "models_available": list(MODEL_PATHS)}


@app.post("/api/telegram/connect")
def telegram_connect():
    """Checks the bot token and saves every chat that has pressed Start in the bot."""
    s = settings()
    if not s["telegram_token"]:
        raise HTTPException(400, "Save the bot token first")
    try:
        bot, chats = telegram_find_chats(s["telegram_token"])
    except ValueError as e:
        raise HTTPException(400, f"Telegram: {e}")
    if chats:
        s["telegram_chat_ids"] = sorted(set(s["telegram_chat_ids"]) | {c["id"] for c in chats})
        config.save_settings(s)
    return {"bot": bot, "chats": chats, "chat_ids": s["telegram_chat_ids"]}


@app.put("/api/settings")
def put_settings(body: dict = Body(...)):
    s = settings()
    for k in config.DEFAULTS:
        if k in body and k not in config.SECRET_KEYS:
            s[k] = type(config.DEFAULTS[k])(body[k]) if not isinstance(config.DEFAULTS[k], list) else list(body[k])
    for k in config.SECRET_KEYS:                    # empty = keep the stored secret
        if body.get(k):
            s[k] = body[k]
    s["confirm_hits"] = min(int(s["confirm_hits"]), int(s["confirm_window"]))
    config.save_settings(s)
    return {"ok": True}


@app.post("/api/hardware/find")
def hardware_find():
    """Scans every local /24 network of this laptop (home Wi-Fi, phone hotspot, or the Sender's own
    SENTINEL-ALERT network) for the Sender NodeMCU and saves its address."""
    import concurrent.futures
    import socket
    import requests as rq
    prefixes = set()
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127."):
                prefixes.add(ip.rsplit(".", 1)[0])
    except OSError:
        pass
    prefixes.add("192.168.4")                     # Sender's own fallback network

    def probe(ip):
        sock = socket.socket()
        sock.settimeout(1.5)                      # phone hotspots add latency
        try:
            if sock.connect_ex((ip, 80)) != 0:
                return None
        finally:
            sock.close()
        try:
            r = rq.get(f"http://{ip}/", timeout=3)
            return ip if "Sender ESP" in r.text else None
        except rq.RequestException:
            return None

    # 1) the saved address usually still works - check it first (instant)
    saved = settings()["esp_ip"]
    if saved and probe(saved):
        return {"found": [saved], "esp_ip": saved, "networks": sorted(prefixes)}

    # 2) otherwise scan; the Sender may be reconnecting (hotspot changed channel), so try 3 times
    candidates = [f"{p}.{i}" for p in sorted(prefixes) for i in range(1, 255)]
    found = []
    for _attempt in range(3):
        with concurrent.futures.ThreadPoolExecutor(128) as ex:
            found = [ip for ip in ex.map(probe, candidates) if ip]
        if found:
            break
    if found:
        s = settings()
        s["esp_ip"] = found[0]
        config.save_settings(s)
    return {"found": found, "esp_ip": found[0] if found else None, "networks": sorted(prefixes)}


@app.post("/api/test/{channel}")
def test_channel(channel: str):
    out = []
    d = AlertDispatcher(settings(), source="console test", on_status=out.append)
    if channel == "email":
        d.send_email("✅ Test - SENTINEL alert e-mail", "This is a test of the alert e-mail channel.", None)
    elif channel == "hardware":
        d.send_hardware("Anomaly")
    elif channel == "telegram":
        sample = os.path.join(BASE, "website", "public", "feeds", "fight.jpg")
        frame = cv2.imread(sample) if os.path.exists(sample) else None
        text = build_telegram_text("Fight", time.strftime("%Y-%m-%d %H:%M:%S"), "Test alert from the SENTINEL console",
                                   settings()["camera_location"]).replace("ALERT", "TEST ALERT", 1)
        d.send_telegram(text, frame)
    elif channel == "sms":
        d.send_sms(build_sms_text("Anomaly", time.strftime("%Y-%m-%d %H:%M:%S"), settings()["camera_location"])
                   .replace("ALERT", "TEST ALERT", 1))
    elif channel == "popup":
        d.show_popup("Test", "This is a test notification from the SENTINEL console.")
        out.append("[POPUP] shown")
    else:
        raise HTTPException(404, "unknown channel")
    return {"log": out}


# ================================================
# WEBSITE (static export of website/) - mounted last so /api wins
# ================================================
if os.path.isdir(WEB_OUT):
    app.mount("/", StaticFiles(directory=WEB_OUT, html=True), name="site")
else:
    @app.get("/")
    def no_site():
        return JSONResponse({"error": "website not built - run: cd website && npm install && npm run build"})




if __name__ == "__main__":
    import sys
    import webbrowser
    import socket
    url = "http://localhost:8000"
    probe = socket.socket()
    busy = probe.connect_ex(("127.0.0.1", 8000)) == 0
    probe.close()
    if busy:
        print("SENTINEL is ALREADY RUNNING (port 8000 is in use).")
        print(f"Open {url}/console/ in the browser, or close the other SENTINEL window first.")
        if "--no-browser" not in sys.argv:
            webbrowser.open(url + "/console/")
        sys.exit(0)
    print(f"SENTINEL running at {url}   (console: {url}/console/)   Ctrl+C to stop")
    if "--no-browser" not in sys.argv:
        threading.Timer(2.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
