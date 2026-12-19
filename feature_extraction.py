"""
extract_features.py

Reads a frame-level manifest CSV (produced by build_manifest.py) and
converts every frame into a 1280-d MobileNetV2 feature vector, using
ImageNet-pretrained weights with the classifier head removed. Frames are
grouped by video, feature vectors are stacked in frame order, and each
video's [n_frames, 1280] array is saved as one .npy file.

Also writes a feature-level manifest CSV (class, label, video_id,
n_frames, feature_path) that the BiGRU training script will read to
build 30-frame sliding windows.

CPU-only. Resumable: if a video's .npy already exists on disk and its
frame count matches the manifest, that video is skipped, so an
interrupted run can be restarted without redoing finished work.

Usage:
    python extract_features.py manifest_train.csv features/train feature_manifest_train.csv
    python extract_features.py manifest_test.csv  features/test  feature_manifest_test.csv
"""

import os
import sys
import csv
import time
from collections import defaultdict

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from torchvision.models import mobilenet_v2, MobileNet_V2_Weights
from PIL import Image

IMG_SIZE = 224
BATCH_SIZE = 64      # frames per forward pass; lower this if you hit RAM limits
NUM_WORKERS = 4       # parallel frame-loading processes (CPU work, not GPU)


# ---------------------------------------------------------------------------
# Manifest handling
# ---------------------------------------------------------------------------

def load_manifest(manifest_csv):
    """Group manifest rows by (class, video_id), preserving frame_index order."""
    videos = defaultdict(list)   # (class, video_id) -> list of (frame_index, filepath)
    label_of = {}
    with open(manifest_csv, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            key = (row["class"], row["video_id"])
            videos[key].append((int(row["frame_index"]), row["filepath"]))
            label_of[key] = int(row["label"])
    for key in videos:
        videos[key].sort(key=lambda x: x[0])   # guarantee temporal order
    return videos, label_of


# ---------------------------------------------------------------------------
# Frame loading
# ---------------------------------------------------------------------------

class FrameDataset(Dataset):
    """Loads and preprocesses the ordered list of frame filepaths for ONE video."""

    def __init__(self, filepaths, transform):
        self.filepaths = filepaths
        self.transform = transform

    def __len__(self):
        return len(self.filepaths)

    def __getitem__(self, idx):
        img = Image.open(self.filepaths[idx]).convert("RGB")
        return self.transform(img)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

def build_feature_extractor():
    """MobileNetV2, ImageNet-pretrained, classifier removed -> outputs [B, 1280]."""
    weights = MobileNet_V2_Weights.IMAGENET1K_V1
    model = mobilenet_v2(weights=weights)
    model.classifier = nn.Identity()   # forward() still does features -> avgpool -> flatten
    model.eval()
    for p in model.parameters():
        p.requires_grad = False
    return model


def extract_video_features(model, filepaths, transform, device):
    """Runs MobileNetV2 over every frame of one video, batched. Returns [N, 1280] float32 array."""
    ds = FrameDataset(filepaths, transform)
    loader = DataLoader(ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=NUM_WORKERS)

    feats = []
    with torch.no_grad():
        for batch in loader:
            batch = batch.to(device)
            out = model(batch)               # [B, 1280]
            feats.append(out.cpu().numpy())
    return np.concatenate(feats, axis=0).astype(np.float32)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(manifest_csv, output_feature_dir, output_manifest_csv):
    device = torch.device("cpu")

    transform = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    videos, label_of = load_manifest(manifest_csv)
    print(f"Loaded manifest: {len(videos)} videos to process")

    model = build_feature_extractor()
    os.makedirs(output_feature_dir, exist_ok=True)

    feature_rows = []      # class, label, video_id, n_frames, feature_path
    start_time = time.time()
    done = 0
    resumed = 0

    for (class_name, video_id), frames in sorted(videos.items()):
        n_frames = len(frames)
        filepaths = [fp for _, fp in frames]

        class_dir = os.path.join(output_feature_dir, class_name)
        os.makedirs(class_dir, exist_ok=True)
        out_path = os.path.join(class_dir, f"{video_id}.npy")

        # Resume support: skip videos already extracted with a matching frame count.
        if os.path.exists(out_path):
            try:
                existing = np.load(out_path, mmap_mode="r")
                if existing.shape[0] == n_frames:
                    feature_rows.append([class_name, label_of[(class_name, video_id)],
                                          video_id, n_frames, out_path])
                    resumed += 1
                    done += 1
                    continue
            except Exception:
                pass  # corrupt/partial file from an interrupted run -> re-extract below

        feats = extract_video_features(model, filepaths, transform, device)
        assert feats.shape[0] == n_frames, (
            f"Frame count mismatch for {video_id}: expected {n_frames}, got {feats.shape[0]}"
        )
        np.save(out_path, feats)

        feature_rows.append([class_name, label_of[(class_name, video_id)],
                              video_id, n_frames, out_path])
        done += 1

        if done % 20 == 0 or done == len(videos):
            elapsed = time.time() - start_time
            rate = done / elapsed if elapsed > 0 else 0
            remaining_min = (len(videos) - done) / rate / 60 if rate > 0 else float("inf")
            print(f"[{done}/{len(videos)}] videos done | "
                  f"{elapsed/60:.1f} min elapsed | ~{remaining_min:.1f} min remaining "
                  f"| {resumed} resumed from a prior run")

    with open(output_manifest_csv, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["class", "label", "video_id", "n_frames", "feature_path"])
        for row in sorted(feature_rows, key=lambda r: (r[0], r[2])):
            writer.writerow(row)

    print(f"\nDone. {done} videos processed ({resumed} resumed from a previous run).")
    print(f"Feature manifest written to: {output_manifest_csv}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python extract_features.py <frame_manifest.csv> <output_feature_dir> <output_feature_manifest.csv>")
        sys.exit(1)

    main(sys.argv[1], sys.argv[2], sys.argv[3])