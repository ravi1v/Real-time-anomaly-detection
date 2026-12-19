# ================================================
# Script 6 - Real-world benchmark on YouTube CCTV videos
#
#   python 6_benchmark.py extract    # once: cache CLIP + MobileNetV2 features (3 fps) per video
#   python 6_benchmark.py evaluate   # fast: run the full detector on the cached features
#
# Videos + labels: youtube_tests/benchmark/  (labels.csv: video_id, category)
# Videos are split into a TUNING half (thresholds were chosen on these) and a
# HELD-OUT half (never used for tuning) - results are reported for both.
# ================================================

import os
import sys
import time

import cv2
import numpy as np
import pandas as pd

from alert_system import FireDetector
from detector_core import SAMPLE_FPS, FeatureExtractor

BASE  = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(BASE, "youtube_tests", "benchmark")
CACHE = os.path.join(BENCH, "cache")


def split_of(df):
    """Alternate videos of each category between tuning and held-out."""
    df = df.copy()
    df["split"] = df.groupby("category").cumcount().map(lambda i: "tune" if i % 2 == 0 else "heldout")
    return df


def extract():
    from emergency_clip import SceneClassifier
    os.makedirs(CACHE, exist_ok=True)
    labels = pd.read_csv(os.path.join(BENCH, "labels.csv"))
    mobile, clip = FeatureExtractor(), SceneClassifier()
    for i, vid in enumerate(labels.video_id):
        out = os.path.join(CACHE, f"{vid}.npz")
        if os.path.exists(out):
            continue
        t0 = time.time()
        cap = cv2.VideoCapture(os.path.join(BENCH, f"{vid}.mp4"))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        fire = FireDetector()
        frames, times, fire_flag, fire_any, idx, nxt = [], [], [], False, 0, 0.0
        while True:
            ok, f = cap.read()
            if not ok:
                break
            t = idx / fps
            found, _ = fire.check(f)
            fire_any |= found
            if t + 1e-6 >= nxt:
                nxt = t + 1.0 / SAMPLE_FPS
                frames.append(f); times.append(t); fire_flag.append(fire_any)
                fire_any = False
            idx += 1
        cap.release()
        mob = np.concatenate([mobile(frames[j:j + 32]) for j in range(0, len(frames), 32)])
        emb = np.concatenate([clip.embed(frames[j:j + 32]) for j in range(0, len(frames), 32)])
        np.savez_compressed(out, mob=mob, clip=emb.astype(np.float32),
                            t=np.array(times), fire=np.array(fire_flag))
        print(f"[{i+1}/{len(labels)}] {vid}: {len(frames)} samples in {time.time()-t0:.0f}s", flush=True)


def matches(event, expected):
    """Is an alert the right kind for this video? Fire and Explosion both go to the fire
    brigade; the BiGRU's generic 'Anomaly' counts for the crime categories."""
    from hybrid import EVENT_GROUP
    g = EVENT_GROUP.get(event, event)
    return (g == expected
            or {g, expected} <= {"Fire", "Explosion"}
            or (event == "Anomaly" and expected in ("Fight", "Robbery/Weapon", "Vandalism")))


SYSTEMS = {
    "Old: BiGRU + fire detector":          dict(clip_enabled=False, fire_clip_min=0.0),
    "New: BiGRU + CLIP + fire detector":   {},
}


def run_system(labels, params, det_cache={}):
    from hybrid import HybridDetector
    if "base" not in det_cache:
        det_cache["base"] = HybridDetector(load_models=True)
    base = det_cache["base"]
    det = HybridDetector(params=params, load_models=False, clip=base.clip,
                         model=(base.bigru, base.class_names))
    rows = []
    for _, r in labels.iterrows():
        z = np.load(os.path.join(CACHE, f"{r.video_id}.npz"))
        events = det.run_cached(z["mob"], z["clip"], z["t"], z["fire"])
        types = [e for _, e, _ in events]
        m = [matches(e, r.category) for e in types]
        rows.append({"video_id": r.video_id, "category": r.category, "split": r.split,
                     "alerts": ", ".join(f"{e}@{t:.0f}s" for t, e, _ in events[:6]),
                     "first_alert_s": f"{events[0][0]:.1f}" if events else "",
                     "detected": bool(events),
                     "correct": (not events) if r.category == "Normal" else any(m),
                     "n_alerts": len(m), "n_right": sum(m)})
    return pd.DataFrame(rows)


def summarise(res, system, split):
    d = res if split == "all" else res[res.split == split]
    inc, nor = d[d.category != "Normal"], d[d.category == "Normal"]
    return {"system": system, "videos": split,
            "incidents detected": f"{inc.detected.sum()}/{len(inc)}",
            "correct type": f"{inc.correct.sum()}/{len(inc)}",
            "normal videos with false alarm": f"{nor.detected.sum()}/{len(nor)}",
            "detection %": round(100 * inc.detected.mean(), 1),
            "correct type %": round(100 * inc.correct.mean(), 1),
            "false alarm %": round(100 * nor.detected.mean(), 1)}


def evaluate():
    labels = split_of(pd.read_csv(os.path.join(BENCH, "labels.csv")))
    summary = []
    for system, params in SYSTEMS.items():
        res = run_system(labels, params)
        summary += [summarise(res, system, sp) for sp in ("tune", "heldout", "all")]
    res.to_csv(os.path.join(BENCH, "benchmark_results.csv"), index=False)   # new system, per video
    pd.set_option("display.width", 220, "display.max_colwidth", 90)
    print(res[["split", "category", "video_id", "correct", "alerts"]].to_string(index=False))
    summary = pd.DataFrame(summary)
    summary.to_csv(os.path.join(BENCH, "benchmark_summary.csv"), index=False)
    print("\nSUMMARY (tune = thresholds chosen on these; heldout = never used for tuning)")
    print(summary.iloc[:, :5].to_string(index=False))

    # per-category table for the new system (all videos)
    by = res[res.category != "Normal"].groupby("category").agg(
        videos=("video_id", "count"), detected=("detected", "sum"), correct_type=("correct", "sum"))
    by.to_csv(os.path.join(BENCH, "benchmark_by_category.csv"))
    print("\nPER CATEGORY (new system)\n" + by.to_string())


if __name__ == "__main__":
    {"extract": extract, "evaluate": evaluate}[sys.argv[1] if len(sys.argv) > 1 else "evaluate"]()
