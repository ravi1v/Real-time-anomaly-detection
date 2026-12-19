# ================================================
# detector_core.py - shared detection engine
#
# One place for everything the CLI scripts and the app need:
#   - BiGRU model definition + loader (2-class, 4-class v1, 4-class v2)
#   - MobileNetV2 feature extractor (same preprocessing as feature_extraction.py)
#   - DetectionEngine: frame-by-frame detection with temporal confirmation + fire
#   - analyse_video(): offline analysis of a whole video file (timeline + events)
#
# Timing matches training: the UCF-Crime frames were sampled every 10th frame of
# 30 fps video = 3 frames per second, so a 30-frame window covers 10 seconds.
# The engine therefore samples the stream at SAMPLE_FPS (3 fps) by timestamp,
# whatever the camera/video frame rate is.
# ================================================

import os
from collections import deque, Counter

import cv2
import numpy as np
import torch
import torch.nn as nn
from torchvision import models, transforms

from alert_system import FireDetector

BASE_PATH = os.path.dirname(os.path.abspath(__file__))

MODEL_PATHS = {
    "4-class v2 (final)": os.path.join(BASE_PATH, "bigru_4class.pth"),
    "4-class v1":         os.path.join(BASE_PATH, "bigru_4class_V1.pth"),
    "2-class (original)": os.path.join(BASE_PATH, "bigru_model.pth"),
}
DEFAULT_MODEL = "4-class v2 (final)"

CLASS_NAMES_4 = ["Normal", "Fire", "RoadAccidents", "Anomaly"]   # order from 2b_train_bigru_multiclass.py
CLASS_NAMES_2 = ["Normal", "Anomaly"]

SEQUENCE_LEN = 30
FEATURE_SIZE = 1280
NUM_LAYERS   = 2
SAMPLE_FPS   = 3.0     # training frame rate (every 10th frame of 30 fps video)

torch.set_num_threads(max(1, os.cpu_count() or 1))


# ================================================
# MODEL
# ================================================
class BiGRUClassifier(nn.Module):
    def __init__(self, num_classes, hidden, mean_pool):
        super().__init__()
        self.mean_pool = mean_pool
        if mean_pool:   # v2 models store this flag in the file
            self.register_buffer("use_mean_pool", torch.tensor(1))
        self.bigru = nn.GRU(FEATURE_SIZE, hidden, NUM_LAYERS, batch_first=True,
                            bidirectional=True, dropout=0.4)
        self.classifier = nn.Sequential(nn.Linear(hidden * 2, 128), nn.ReLU(),
                                        nn.Dropout(0.4), nn.Linear(128, num_classes))

    def forward(self, x):
        out, _ = self.bigru(x)
        out = out.mean(1) if self.mean_pool else out[:, -1, :]
        return self.classifier(out)


def load_bigru(path):
    """Builds the right architecture from the saved weights. Returns (model, class_names)."""
    state = torch.load(path, map_location="cpu")
    num_classes = state["classifier.3.weight"].shape[0]
    model = BiGRUClassifier(num_classes,
                            state["bigru.weight_hh_l0"].shape[1],
                            "use_mean_pool" in state)
    model.load_state_dict(state)
    model.eval()
    return model, (CLASS_NAMES_4 if num_classes == 4 else CLASS_NAMES_2)


class FeatureExtractor:
    """MobileNetV2 (ImageNet) without its classifier -> 1280-d vector per frame."""
    def __init__(self):
        try:
            net = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)
        except AttributeError:          # older torchvision
            net = models.mobilenet_v2(pretrained=True)
        net.classifier = nn.Identity()
        self.net = net.eval()
        self.tf = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])

    def __call__(self, frames_bgr):
        """frames_bgr: one BGR frame or a list of them. Returns (N, 1280) float32."""
        if isinstance(frames_bgr, np.ndarray):
            frames_bgr = [frames_bgr]
        batch = torch.stack([self.tf(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)) for f in frames_bgr])
        with torch.no_grad():
            return self.net(batch).numpy().astype(np.float32)


# ================================================
# DETECTION ENGINE (live / frame by frame)
# ================================================
class DetectionEngine:
    """
    Feed frames with process(frame, t). Returns a state dict and, when an event
    is confirmed, the event name + detail text so the caller can raise an alert.

    Rules (same as 3_realtime_detect.py):
      - BiGRU check every new sampled frame once 30 features are buffered
      - a check is abnormal when 1 - P(Normal) >= threshold
      - alert when confirm_hits of the last confirm_window checks are abnormal
      - fire detector runs on every frame (colour + flicker + persistence)
    """
    def __init__(self, model_name=DEFAULT_MODEL, threshold=0.7,
                 confirm_window=10, confirm_hits=7,
                 fire_enabled=True, fire_pixel_ratio=0.015,
                 fire_frames_needed=10, fire_flicker_min=0.15,
                 extractor=None, model=None):
        self.extractor = extractor or FeatureExtractor()
        if model is None:
            model = load_bigru(MODEL_PATHS[model_name])
        self.bigru, self.class_names = model
        self.threshold = threshold
        self.confirm_hits = confirm_hits
        self.fire_enabled = fire_enabled
        self.fire = FireDetector(fire_pixel_ratio, fire_frames_needed, fire_flicker_min)
        self.buffer = deque(maxlen=SEQUENCE_LEN)
        self.recent = deque(maxlen=confirm_window)
        self.next_sample_t = 0.0
        self.state = {"score": 0.0, "probs": None, "event": "Normal", "hits": 0,
                      "anomaly": False, "checked": False, "fire": False, "fire_ratio": 0.0,
                      "flicker": 0.0, "buffer": 0, "anomaly_count": 0, "fire_count": 0}

    def reset(self):
        self.buffer.clear()
        self.recent.clear()
        self.next_sample_t = 0.0

    def process(self, frame, t):
        """frame: BGR image, t: time in seconds (video position or wall clock).
        Returns (state, events) where events is a list of (event, detail)."""
        s, events = self.state, []
        s["checked"] = False          # True when the BiGRU ran on this frame

        # ---- fire (every frame) ----
        if self.fire_enabled:
            found, ratio = self.fire.check(frame)
            if found and not s["fire"]:
                s["fire_count"] += 1
            s["fire"], s["fire_ratio"], s["flicker"] = found, ratio, self.fire.last_flicker
            if found:
                events.append(("Fire", f"Flickering flame colour covering {ratio*100:.1f}% "
                                       f"of the frame (flicker {self.fire.last_flicker:.2f})"))

        # ---- BiGRU (sampled at SAMPLE_FPS) ----
        if t + 1e-6 >= self.next_sample_t:
            self.next_sample_t = t + 1.0 / SAMPLE_FPS
            self.buffer.append(self.extractor(frame)[0])
            s["buffer"] = len(self.buffer)
            if len(self.buffer) == SEQUENCE_LEN:
                probs = self.predict(np.stack(self.buffer)[None])[0]
                s["checked"] = True
                s["probs"] = probs
                s["score"] = 1.0 - float(probs[0])
                top = self.class_names[1 + int(np.argmax(probs[1:]))]
                self.recent.append(top if s["score"] >= self.threshold else None)
                hits = [e for e in self.recent if e is not None]
                s["hits"] = len(hits)
                confirmed = len(hits) >= self.confirm_hits
                s["event"] = Counter(hits).most_common(1)[0][0] if confirmed else (
                    top if s["score"] >= self.threshold else "Normal")
                if confirmed:
                    if not s["anomaly"]:
                        s["anomaly_count"] += 1
                    events.append((s["event"],
                                   f"BiGRU predicted '{s['event']}' in {len(hits)} of the last "
                                   f"{len(self.recent)} checks (latest score {s['score']:.3f}, "
                                   f"threshold {self.threshold})"))
                s["anomaly"] = confirmed
        return s, events

    def predict(self, seqs):
        with torch.no_grad():
            return torch.softmax(self.bigru(torch.from_numpy(seqs)), 1).numpy()


# ================================================
# OVERLAY (shared by CLI script and app)
# ================================================
EVENT_LABEL = {"RoadAccidents": "ROAD ACCIDENT", "Fire": "FIRE", "Explosion": "EXPLOSION",
               "MedicalEmergency": "MEDICAL EMERGENCY", "Weapon": "WEAPON", "Fight": "FIGHT",
               "Stampede": "STAMPEDE", "Flood": "FLOOD", "Vandalism": "VANDALISM",
               "Collapse": "COLLAPSE", "Anomaly": "ANOMALY"}


def draw_overlay(frame, s, confirm_hits):
    out = frame.copy()
    h, w = out.shape[:2]
    scale = max(0.5, w / 1280)
    if s["anomaly"]:
        cv2.rectangle(out, (0, 0), (w, h), (0, 0, 255), 8)
        label = EVENT_LABEL.get(s["event"], s["event"].upper())
        text, color = f"{label} DETECTED!", (0, 0, 255)
    elif s["fire"]:
        cv2.rectangle(out, (0, 0), (w, h), (0, 140, 255), 10)
        text, color = f"FIRE DETECTED ({s['fire_ratio']*100:.1f}% of frame)", (0, 140, 255)
    elif s["buffer"] < SEQUENCE_LEN:
        text, color = f"Warming up {s['buffer']}/{SEQUENCE_LEN}", (255, 255, 255)
    elif s["hits"] > 0:
        text, color = f"Suspicious - checking {s['hits']}/{confirm_hits}  score {s['score']:.2f}", (0, 220, 255)
    else:
        text, color = f"Normal  score {s['score']:.2f}", (0, 255, 0)
    y = int(40 * scale)
    cv2.putText(out, text, (12, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), int(5 * scale))
    cv2.putText(out, text, (12, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, int(2 * scale))
    return out


# ================================================
# OFFLINE VIDEO ANALYSIS
# ================================================
def analyse_video(path, engine, progress=None, max_seconds=None):
    """Runs the engine over a video file using video timestamps.
    Returns (timeline DataFrame-like list of dicts, list of event dicts, info dict)."""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise IOError(f"Cannot open video: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    engine.reset()
    timeline, events, last_event_t, snapshots = [], [], {}, {}
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = idx / fps
        if max_seconds and t > max_seconds:
            break
        s, evs = engine.process(frame, t)
        if s["checked"]:
            row = {"time_s": round(t, 2), "abnormal_score": round(s["score"], 4),
                   "predicted": s["event"], "confirmed": s["anomaly"], "fire": s["fire"]}
            if s["probs"] is not None:
                for name, p in zip(engine.class_names, s["probs"]):
                    row[f"p_{name}"] = round(float(p), 4)
            if s.get("clip"):
                row["scene_top"] = s["clip_top"]
                for name, p in s["clip"].items():
                    row[f"c_{name}"] = round(float(p), 4)
            timeline.append(row)
        for ev, detail in evs:
            # one entry per event type per 30 s, like the live cooldown
            if t - last_event_t.get(ev, -1e9) >= 30:
                last_event_t[ev] = t
                events.append({"time_s": round(t, 2), "event": ev, "detail": detail})
                snapshots[len(events) - 1] = draw_overlay(frame, s, engine.confirm_hits)
        idx += 1
        if progress and total and idx % 15 == 0:
            progress(min(idx / total, 1.0))
    cap.release()
    info = {"fps": fps, "frames": idx, "duration_s": round(idx / fps, 1)}
    return timeline, events, snapshots, info


# ================================================
# VIDEO SOURCES
# ================================================
class ScreenCapture:
    """Reads the LEFT half of the main screen like a camera (needs: pip install mss).
    Play a YouTube/CCTV video on the left, keep the detector window on the right."""
    def __init__(self):
        import mss
        self.sct = mss.mss()
        mon = self.sct.monitors[1]
        self.region = {"left": mon["left"], "top": mon["top"],
                       "width": mon["width"] // 2, "height": mon["height"]}
        self.screen_w = mon["width"]

    def isOpened(self):
        return True

    def read(self):
        img = np.array(self.sct.grab(self.region))       # BGRA
        return True, cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def get(self, prop):
        return 0

    def release(self):
        self.sct.close()


def open_source(source):
    """source: 0/1 (webcam index), 'screen', a video file path, or an RTSP/HTTP URL."""
    if str(source).lower() == "screen":
        return ScreenCapture()
    if isinstance(source, str) and source.isdigit():
        source = int(source)
    return cv2.VideoCapture(source)


def is_file_source(source):
    return isinstance(source, str) and os.path.isfile(source)
