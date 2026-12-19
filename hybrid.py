# ================================================
# hybrid.py - the complete detector used by the app and scripts
#
#   1. BiGRU (UCF-Crime, 4 classes)   - "something abnormal is happening"
#   2. CLIP scene recogniser          - WHAT it is: fire, explosion, road accident,
#                                        fight, weapon, medical emergency, stampede,
#                                        flood, vandalism, collapse
#   3. Colour + flicker fire detector - visible flames
#
# All three run on the same 3 fps samples (fire detector on every frame).
# Each has its own temporal confirmation so single-frame spikes never alert.
# Same interface as detector_core.DetectionEngine (process / reset / state),
# so analyse_video(), the app and 3_realtime_detect.py use it unchanged.
# ================================================

from collections import Counter, deque

import numpy as np
import torch

from alert_system import FireDetector
from detector_core import (DEFAULT_MODEL, MODEL_PATHS, SAMPLE_FPS, SEQUENCE_LEN,
                           FeatureExtractor, load_bigru)
from emergency_clip import CATEGORY_NAMES, SceneClassifier

# Which benchmark/report group each alert name belongs to
EVENT_GROUP = {
    "Fire": "Fire", "Explosion": "Explosion", "RoadAccidents": "RoadAccident",
    "Fight": "Fight", "Weapon": "Robbery/Weapon", "MedicalEmergency": "MedicalEmergency",
    "Stampede": "Stampede", "Flood": "Flood", "Vandalism": "Vandalism",
    "Collapse": "BuildingCollapse",
}

# Default detector parameters (chosen on the TUNING half of the benchmark, see 6_benchmark.py)
DEFAULT_PARAMS = {
    "threshold": 0.7, "confirm_window": 10, "confirm_hits": 7,   # BiGRU
    "clip_window": 6,                 # CLIP scores averaged over 6 samples = 2 s
    "clip_threshold": 0.6,            # mean category probability needed to alert
    # per-class thresholds = max(0.6, highest score on the TUNING normal videos + 0.1);
    # only RoadAccidents needed more (parked cars look a bit like crashes to CLIP)
    "clip_threshold_per_class": {"RoadAccidents": 0.7},
    "relabel_min": 0.5,               # BiGRU "Anomaly" takes CLIP's label only if CLIP is fairly sure (>= 0.5)
    "bigru_veto_normal": 0.9,         # BiGRU alert suppressed when CLIP is >= 90% sure the scene is normal
    "fire_enabled": True, "fire_pixel_ratio": 0.015,
    "fire_frames_needed": 10, "fire_flicker_min": 0.15,
    "fire_clip_min": 0.05,            # colour-fire alert needs CLIP Fire+Explosion >= this
                                      # (stops orange clothes / lights; real fires score 0.3-0.99)
    "clip_enabled": True,
    "bigru_enabled": True,
}


class HybridDetector:
    def __init__(self, params=None, model_name=DEFAULT_MODEL, load_models=True,
                 extractor=None, model=None, clip=None):
        self.p = dict(DEFAULT_PARAMS)
        self.p.update(params or {})
        self.threshold = self.p["threshold"]
        self.confirm_hits = self.p["confirm_hits"]
        self.extractor = extractor or (FeatureExtractor() if load_models else None)
        self.bigru, self.class_names = model or load_bigru(MODEL_PATHS[model_name])
        self.clip = clip
        if self.clip is None and load_models and self.p["clip_enabled"]:
            self.clip = SceneClassifier()
        self.fire = FireDetector(self.p["fire_pixel_ratio"], self.p["fire_frames_needed"],
                                 self.p["fire_flicker_min"])
        self.ci = {n: i for i, n in enumerate(CATEGORY_NAMES)}
        self.reset()

    def reset(self):
        self.buffer = deque(maxlen=SEQUENCE_LEN)
        self.recent = deque(maxlen=self.p["confirm_window"])
        self.clip_hist = deque(maxlen=self.p["clip_window"])
        self.next_sample_t = 0.0
        self.state = {"score": 0.0, "probs": None, "event": "Normal", "hits": 0,
                      "anomaly": False, "checked": False, "fire": False, "fire_ratio": 0.0,
                      "flicker": 0.0, "buffer": 0, "anomaly_count": 0, "fire_count": 0,
                      "clip": None, "clip_top": None}

    # ---------------- core logic (shared by live and cached modes) ----------------
    def _clip_thr(self, name):
        return self.p["clip_threshold_per_class"].get(name, self.p["clip_threshold"])

    def step(self, mob_feat, clip_prob, fire_found, fire_ratio=0.0, bigru_probs=None):
        """One 3-fps sample (mob_feat/clip_prob may be None between samples).
        Returns a list of (event, detail)."""
        s, events = self.state, []
        s["checked"] = False
        was_alarm = s["anomaly"]
        # the alarm state only changes when there is new evidence (a 3-fps check or a fire frame);
        # frames in between keep the last decision instead of flickering back to normal
        new_info = clip_prob is not None or mob_feat is not None or bigru_probs is not None

        # ---- CLIP: smoothed category probabilities ----
        if clip_prob is not None:
            self.clip_hist.append(clip_prob)
        clip_mean = np.mean(self.clip_hist, 0) if self.clip_hist else None
        if clip_mean is not None:
            s["clip"] = dict(zip(CATEGORY_NAMES, clip_mean.tolist()))
            abn = [(clip_mean[i], n) for n, i in self.ci.items() if n != "Normal"]
            s["clip_top"] = max(abn)[1]
            if clip_prob is not None and len(self.clip_hist) >= self.p["clip_window"]:
                for p, name in sorted(abn, reverse=True):
                    if p >= self._clip_thr(name):
                        events.append((name, f"Scene recogniser (CLIP): '{name}' score {p:.2f} "
                                             f"averaged over the last {len(self.clip_hist)/SAMPLE_FPS:.0f} s"))
                        break

        # ---- colour + flicker fire detector ----
        if fire_found and not s["fire"]:
            s["fire_count"] += 1
        s["fire"], s["fire_ratio"] = bool(fire_found), fire_ratio
        if fire_found:
            fire_clip = (clip_mean[self.ci["Fire"]] + clip_mean[self.ci["Explosion"]]
                         if clip_mean is not None else 1.0)
            if fire_clip >= self.p["fire_clip_min"]:
                events.append(("Fire", f"Flickering flame colour covering {fire_ratio*100:.1f}% of the frame"))

        # ---- BiGRU ----
        if self.p["bigru_enabled"] and (mob_feat is not None or bigru_probs is not None):
            if bigru_probs is None:
                self.buffer.append(mob_feat)
                s["buffer"] = len(self.buffer)
                if len(self.buffer) == SEQUENCE_LEN:
                    with torch.no_grad():
                        x = torch.from_numpy(np.stack(self.buffer)[None].astype(np.float32))
                        bigru_probs = torch.softmax(self.bigru(x), 1).numpy()[0]
            else:
                s["buffer"] = SEQUENCE_LEN
            if bigru_probs is not None:
                s["checked"], s["probs"] = True, bigru_probs
                s["score"] = 1.0 - float(bigru_probs[0])
                top = self.class_names[1 + int(np.argmax(bigru_probs[1:]))]
                self.recent.append(top if s["score"] >= self.threshold else None)
                hits = [e for e in self.recent if e is not None]
                s["hits"] = len(hits)
                if len(hits) >= self.confirm_hits:
                    ev = Counter(hits).most_common(1)[0][0]
                    detail = (f"BiGRU predicted '{ev}' in {len(hits)} of the last {len(self.recent)} "
                              f"checks (latest score {s['score']:.3f})")
                    vetoed = False
                    if clip_mean is not None:
                        # give the generic "Anomaly" a specific name when the scene recogniser agrees
                        best = s["clip_top"]
                        if ev == "Anomaly" and clip_mean[self.ci[best]] >= self.p["relabel_min"]:
                            detail += f"; scene recogniser says '{best}' ({clip_mean[self.ci[best]]:.2f})"
                            ev = best
                        vetoed = clip_mean[self.ci["Normal"]] >= self.p["bigru_veto_normal"]
                    if not vetoed:
                        events.append((ev, detail))

        if events:
            s["event"], s["anomaly"] = events[0][0], True
            if not was_alarm:
                s["anomaly_count"] += 1
        elif new_info:
            s["event"], s["anomaly"] = "Normal", False
        return events

    # ---------------- live / video mode ----------------
    def process(self, frame, t):
        fire_found, ratio = (self.fire.check(frame) if self.p["fire_enabled"] else (False, 0.0))
        self.state["flicker"] = self.fire.last_flicker
        mob = clip_prob = None
        if t + 1e-6 >= self.next_sample_t:
            self.next_sample_t = t + 1.0 / SAMPLE_FPS
            mob = self.extractor(frame)[0]
            if self.clip is not None:
                clip_prob = self.clip.category_probs(self.clip.embed(frame))[0]
        events = self.step(mob, clip_prob, fire_found, ratio)
        return self.state, events

    # ---------------- cached features (benchmark) ----------------
    def run_cached(self, mob, clip_emb, times, fire, cooldown=30):
        """Replays a video from cached 3 fps features. Returns [(time, event, detail)]."""
        self.reset()
        clip_p = self.clip.category_probs(clip_emb) if (self.clip is not None and self.p["clip_enabled"]) else None
        # BiGRU on every complete window at once (same result as step-by-step, much faster)
        n = len(mob)
        bigru = [None] * n
        if n >= SEQUENCE_LEN:
            w = np.stack([mob[i - SEQUENCE_LEN + 1:i + 1] for i in range(SEQUENCE_LEN - 1, n)]).astype(np.float32)
            with torch.no_grad():
                pr = torch.softmax(self.bigru(torch.from_numpy(w)), 1).numpy()
            bigru[SEQUENCE_LEN - 1:] = list(pr)
        out, last = [], {}
        for i in range(n):
            if bigru[i] is None:
                self.state["buffer"] = i + 1
            evs = self.step(None, None if clip_p is None else clip_p[i],
                            bool(fire[i]) and self.p["fire_enabled"], 0.0, bigru_probs=bigru[i])
            for ev, detail in evs:
                if times[i] - last.get(ev, -1e9) >= cooldown:
                    last[ev] = times[i]
                    out.append((float(times[i]), ev, detail))
        return out
