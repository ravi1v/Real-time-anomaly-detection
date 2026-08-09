"""
build_manifest.py

Walks the UCF-Crime dataset folder structure and builds a manifest CSV
that groups every frame by its source video, sorted in correct
numeric (temporal) order — regardless of how files are physically
ordered on disk.

Filename pattern handled:  <VideoID>_x264_<frameNumber>.png
  e.g. Vandalism011_x264_6340.png
       video_id = "Vandalism011_x264"
       frame_number = 6340

Usage:
    python build_manifest.py /path/to/dataset/root /path/to/output/manifest.csv
"""

import os
import re
import sys
import csv
from collections import defaultdict

# Matches: <anything>_x264_<digits>.png   (case-insensitive extension)
FRAME_PATTERN = re.compile(r"^(?P<video_id>.+_x264)_(?P<frame_num>\d+)\.png$", re.IGNORECASE)

# The 14 UCF-Crime classes (13 anomaly + NormalVideos); label 0 = Normal, 1 = Anomaly
NORMAL_CLASS_NAMES = {"normalvideos", "normal"}

# BiGRU needs a full sliding window; videos shorter than this are excluded
# from the manifest entirely (not just flagged) so the dataloader never
# has to special-case them.
MIN_FRAMES = 30


def label_for_class(class_name: str) -> int:
    return 0 if class_name.strip().lower() in NORMAL_CLASS_NAMES else 1


def build_manifest(root_dir: str, output_csv: str):
    # video_key -> class_name -> list of (frame_num, filepath)
    videos = defaultdict(list)
    video_class = {}

    skipped = []
    total_files = 0

    for class_name in sorted(os.listdir(root_dir)):
        class_path = os.path.join(root_dir, class_name)
        if not os.path.isdir(class_path):
            continue

        for fname in os.listdir(class_path):
            if not fname.lower().endswith(".png"):
                continue
            total_files += 1

            m = FRAME_PATTERN.match(fname)
            if not m:
                skipped.append(os.path.join(class_path, fname))
                continue

            video_id = m.group("video_id")
            frame_num = int(m.group("frame_num"))
            filepath = os.path.join(class_path, fname)

            # video_key includes class_name in case the same video_id
            # string could theoretically collide across classes
            video_key = f"{class_name}::{video_id}"
            videos[video_key].append((frame_num, filepath))
            video_class[video_key] = class_name

    # Sort frames within each video numerically, write manifest
    os.makedirs(os.path.dirname(output_csv), exist_ok=True) if os.path.dirname(output_csv) else None

    with open(output_csv, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["class", "label", "video_id", "frame_index", "frame_number", "filepath"])

        video_stats = []          # (class, video_id, n_frames) for videos WRITTEN to the manifest
        excluded_short = []       # (class, video_id, n_frames) for videos DROPPED for being too short

        for video_key in sorted(videos.keys()):
            class_name = video_class[video_key]
            label = label_for_class(class_name)
            video_id = video_key.split("::", 1)[1]

            frames = sorted(videos[video_key], key=lambda x: x[0])  # numeric sort

            if len(frames) < MIN_FRAMES:
                excluded_short.append((class_name, video_id, len(frames)))
                continue  # skip writing this video to the manifest entirely

            for idx, (frame_num, filepath) in enumerate(frames):
                writer.writerow([class_name, label, video_id, idx, frame_num, filepath])

            video_stats.append((class_name, video_id, len(frames)))

    # ---- Summary report ----
    print(f"Total PNG files scanned : {total_files}")
    print(f"Files skipped (no match): {len(skipped)}")
    if skipped:
        print("  Example skipped files:")
        for s in skipped[:5]:
            print(f"    {s}")

    print(f"\nTotal unique videos found : {len(video_stats) + len(excluded_short)}")
    print(f"Videos written to manifest: {len(video_stats)}")
    print(f"Videos excluded (<{MIN_FRAMES} frames): {len(excluded_short)}")

    per_class = defaultdict(list)
    for class_name, video_id, n_frames in video_stats:
        per_class[class_name].append(n_frames)

    print("\nPer-class summary:")
    print(f"{'Class':<15}{'#Videos':>10}{'MinFrames':>12}{'MaxFrames':>12}{'AvgFrames':>12}")
    for class_name, counts in sorted(per_class.items()):
        n = len(counts)
        mn, mx = min(counts), max(counts)
        avg = sum(counts) / n
        print(f"{class_name:<15}{n:>10}{mn:>12}{mx:>12}{avg:>12.1f}")

    # Videos excluded for being too short to form a full sliding window
    print(f"\nExcluded videos (fewer than {MIN_FRAMES} frames, dropped from manifest): {len(excluded_short)}")
    if excluded_short:
        for c, v, n in excluded_short[:10]:
            print(f"    [{c}] {v}: only {n} frames")
        if len(excluded_short) > 10:
            print(f"    ... and {len(excluded_short) - 10} more")

    print(f"\nManifest written to: {output_csv}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python build_manifest.py <dataset_root> <output_manifest.csv>")
        sys.exit(1)

    build_manifest(sys.argv[1], sys.argv[2])