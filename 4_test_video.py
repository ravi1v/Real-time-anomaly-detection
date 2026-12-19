# ================================================
# Script 4 - Test the full pipeline on a recorded video (no alerts sent)
#
# Runs MobileNetV2 -> BiGRU + fire detector over the whole clip, prints every
# detected event, and saves for the report:
#   <video>_timeline.csv   score + class probabilities for every check (3 per second)
#   <video>_timeline.png   abnormal score / class probabilities over time
#
# Run:   python 4_test_video.py test_video.mp4
# ================================================

import os
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import detector_params, load_settings
from detector_core import analyse_video
from hybrid import HybridDetector

COLORS = {"Normal": "#2a78d6", "Fire": "#eb6834", "RoadAccidents": "#1baf7a", "Anomaly": "#eda100"}
SCENE_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]   # fixed categorical order


def main(path):
    s = load_settings()
    engine = HybridDetector(params=detector_params(s), model_name=s["model"])
    print(f"Analysing {path} with {s['model']} ...")
    t0 = time.time()
    timeline, events, _, info = analyse_video(
        path, engine, progress=lambda p: print(f"\r  {p*100:5.1f}%", end=""))
    print(f"\r  done: {info['duration_s']} s of video in {time.time() - t0:.1f} s")

    tl = pd.DataFrame(timeline)
    print(f"\nDETECTED EVENTS ({len(events)})")
    for e in events:
        print(f"  {e['time_s']:7.1f} s  {e['event']:<14} {e['detail']}")
    if tl.empty:
        print("Video too short for a 10-second window.")
        return

    print("\nShare of checks with an active alert:")
    print((tl["predicted"].value_counts(normalize=True) * 100).round(1).to_string())

    stem = os.path.splitext(path)[0]
    tl.to_csv(stem + "_timeline.csv", index=False)

    scene = [c for c in tl.columns if c.startswith("c_") and c != "c_Normal" and tl[c].max() >= 0.3]
    scene = sorted(scene, key=lambda c: -tl[c].max())[:4]          # strongest 4 emergency types
    fig, axes = plt.subplots(3 if scene else 2, 1, figsize=(12, 8.5 if scene else 6), sharex=True)
    a1, a2 = axes[0], axes[1]
    a1.plot(tl["time_s"], tl["abnormal_score"], color=COLORS["Normal"], lw=2, label="Abnormal score")
    a1.axhline(s["threshold"], color="gray", ls="--", lw=1, label=f"Threshold {s['threshold']}")
    for i, e in enumerate(events):   # labels alternate height so close events don't overlap
        a1.axvline(e["time_s"], color="#d03b3b", lw=1)
        a1.text(e["time_s"] + 0.3, 1.03 + 0.07 * (i % 2), e["event"], fontsize=8, color="#d03b3b")
    a1.set(ylim=(0, 1.18), ylabel="1 - P(Normal)", title=f"Detection timeline - {os.path.basename(path)}")
    a1.legend(loc="lower right"); a1.grid(alpha=.3)
    for name in engine.class_names:
        if f"p_{name}" in tl:
            a2.plot(tl["time_s"], tl[f"p_{name}"], lw=2, label=name, color=COLORS.get(name))
    a2.set(ylabel="BiGRU probability"); a2.legend(ncol=4, loc="upper left"); a2.grid(alpha=.3)
    if scene:
        a3 = axes[2]
        for c, col in zip(scene, SCENE_COLORS):
            a3.plot(tl["time_s"], tl[c], lw=2, color=col, label=c[2:])
        a3.set(ylim=(0, 1.05), ylabel="Scene score (CLIP)"); a3.legend(ncol=4, loc="upper left")
        a3.grid(alpha=.3)
    axes[-1].set_xlabel("Time (s)")
    plt.tight_layout(); plt.savefig(stem + "_timeline.png", dpi=150)
    print(f"\nSaved: {stem}_timeline.csv, {stem}_timeline.png")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "test_video.mp4"))
