# ================================================
# Script 8 - Demo videos: the detector's decisions drawn on real CCTV clips
#
# For each clip: runs the full detector (BiGRU + CLIP + fire detector) and writes
# demo_videos/<name>.mp4 with
#   - a status bar: current state, BiGRU abnormal score, top scene types (CLIP)
#   - a red border + "ALERT: <type>" banner for 4 s after every alert
#   - the alert history in the corner
#
# Run:   python 8_make_demo_videos.py
# ================================================

import os
import time

import cv2
import numpy as np

from config import detector_params, load_settings
from detector_core import EVENT_LABEL, SEQUENCE_LEN
from hybrid import HybridDetector

BASE  = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(BASE, "youtube_tests", "benchmark")
OUT   = os.path.join(BASE, "demo_videos")
WIDTH = 960            # output width (keeps files small)
BANNER_S = 4.0         # how long the alert banner stays on screen

CLIPS = [  # (output name, source video, what happens)
    ("01_street_fight",      os.path.join(BENCH, "pghj5IUpbgM.mp4"), "Street fight"),
    ("02_gas_station_robbery", os.path.join(BENCH, "Oc9ylarxGMw.mp4"), "Armed robbery at a gas station"),
    ("03_market_gun_robbery", os.path.join(BENCH, "V-7ypvfxYrY.mp4"), "Gun-toting robber takes cash drawer"),
    ("04_knife_attacker",    os.path.join(BENCH, "KMC5lqRmKvo.mp4"), "Man with a knife stopped by police"),
    ("05_vandalism",         os.path.join(BENCH, "zV0wMxb7ht8.mp4"), "Teens vandalising property"),
    ("06_car_vandalism",     os.path.join(BENCH, "azLV9Ob7VKY.mp4"), "Vandals destroy a car"),
    ("07_cctv_compilation",  os.path.join(BASE, "test_video.mp4"),   "Street crime CCTV compilation"),
]


def put(img, text, org, scale, color, thick=1):
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), thick + 3, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)


def render(frame, s, t, banner, history, title):
    h, w = frame.shape[:2]
    img = cv2.resize(frame, (WIDTH, int(h * WIDTH / w)))
    H = img.shape[0]
    bar = np.zeros((92, WIDTH, 3), np.uint8)
    bar[:] = (32, 32, 32)

    # status line
    if banner:
        status, color = f"ALERT: {EVENT_LABEL.get(banner, banner.upper())}", (60, 60, 255)
    elif s["buffer"] < SEQUENCE_LEN:
        status, color = f"Warming up ({s['buffer']}/{SEQUENCE_LEN})", (220, 220, 220)
    elif s["hits"] > 0:
        status, color = "Suspicious - confirming...", (0, 215, 255)
    else:
        status, color = "Normal", (80, 220, 80)
    put(bar, status, (12, 32), 0.85, color, 2)
    put(bar, f"{title}   t = {t:5.1f} s", (WIDTH - 420, 28), 0.5, (200, 200, 200))
    put(bar, f"BiGRU abnormal score {s['score']:.2f}", (12, 62), 0.55, (230, 230, 230))
    if s.get("clip"):
        top = sorted(((p, n) for n, p in s["clip"].items() if n != "Normal"), reverse=True)[:3]
        put(bar, "Scene: " + "   ".join(f"{n} {p:.2f}" for p, n in top), (12, 84), 0.5, (230, 230, 230))
    # score meter
    x0, x1 = 300, 520
    cv2.rectangle(bar, (x0, 50), (x1, 66), (90, 90, 90), 1)
    cv2.rectangle(bar, (x0, 50), (x0 + int((x1 - x0) * s["score"]), 66),
                  (60, 60, 255) if s["score"] >= 0.7 else (80, 220, 80), -1)

    if banner:
        cv2.rectangle(img, (0, 0), (WIDTH - 1, H - 1), (0, 0, 255), 10)
        label = f"ALERT: {EVENT_LABEL.get(banner, banner.upper())}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 1.2, 3)
        cv2.rectangle(img, ((WIDTH - tw) // 2 - 14, 16), ((WIDTH + tw) // 2 + 14, 30 + th), (0, 0, 200), -1)
        cv2.putText(img, label, ((WIDTH - tw) // 2, 22 + th), cv2.FONT_HERSHEY_SIMPLEX, 1.2,
                    (255, 255, 255), 3, cv2.LINE_AA)
    for i, (et, ev) in enumerate(history[-4:]):
        put(img, f"{et:5.1f}s  {ev}", (12, H - 14 - 22 * (len(history[-4:]) - 1 - i)), 0.55, (255, 255, 255))
    return np.vstack([bar, img])


def make(name, path, title, det):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    det.reset()
    writer, idx, history, last, banner_until, banner = None, 0, [], {}, -1, None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = idx / fps
        s, events = det.process(frame, t)
        for ev, _ in events:
            if t - last.get(ev, -1e9) >= 30:          # same 30 s cooldown as the live system
                last[ev] = t
                history.append((t, ev))
                banner, banner_until = ev, t + BANNER_S
        out = render(frame, s, t, banner if t <= banner_until else None, history, title)
        if writer is None:
            writer = cv2.VideoWriter(os.path.join(OUT, f"{name}.mp4"),
                                     cv2.VideoWriter_fourcc(*"mp4v"), fps, (out.shape[1], out.shape[0]))
        writer.write(out)
        idx += 1
    cap.release()
    writer.release()
    return history, idx / fps


def main():
    os.makedirs(OUT, exist_ok=True)
    s = load_settings()
    det = HybridDetector(params=detector_params(s), model_name=s["model"])
    for name, path, title in CLIPS:
        t0 = time.time()
        history, dur = make(name, path, title, det)
        alerts = ", ".join(f"{ev} @ {t:.0f}s" for t, ev in history) or "no alert"
        print(f"{name}.mp4  ({dur:.0f} s video, {time.time()-t0:.0f} s)  ->  {alerts}", flush=True)


if __name__ == "__main__":
    main()
