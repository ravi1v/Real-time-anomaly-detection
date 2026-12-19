# ================================================
# Script 2b (v2) - BiGRU Multi-Class Training, anti-overfitting version
# Classes: Normal / Fire (Arson+Explosion) / RoadAccidents / Anomaly (all other crimes)
#
# Changes from v1 (which overfit: train 100%, val loss rising from epoch 2):
#   1. Temporal mean pooling   - uses ALL 30 time steps, not just the last one
#   2. Feature augmentation    - small noise + random frame dropout on training clips
#   3. Smaller model           - hidden 128 instead of 256, dropout 0.5
#   4. AdamW + weight decay    - discourages memorising
#   5. Lower learning rate     - 3e-4, with gradient clipping
#   6. Early stopping on MACRO-F1 (treats rare Fire/Accident classes fairly),
#      instead of plain accuracy, which is dominated by Normal
#   7. Reports binary (Normal vs Abnormal) metrics + ROC-AUC, as used in papers
#
# Uses the features you already extracted. Saves to bigru_4class.pth
# (rename your current bigru_4class.pth first if you want to keep it).
# ================================================

import os
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import (classification_report, confusion_matrix,
                             f1_score, roc_auc_score, roc_curve)
import matplotlib.pyplot as plt
import warnings
warnings.filterwarnings('ignore')

# ================================================
# CONFIGURATION
# ================================================
BASE_PATH     = r"D:\Final year project"
MANIFEST_PATH = os.path.join(BASE_PATH, "feature_manifest_train.csv")
MODEL_SAVE    = os.path.join(BASE_PATH, "bigru_4class.pth")
GRAPH_SAVE    = os.path.join(BASE_PATH, "training_graphs_4class.png")
CM_SAVE       = os.path.join(BASE_PATH, "confusion_matrix_4class.png")
ROC_SAVE      = os.path.join(BASE_PATH, "roc_curve_4class.png")

SEQUENCE_LEN  = 30
STRIDE        = 15
FEATURE_SIZE  = 1280
HIDDEN_SIZE   = 128      # was 256
NUM_LAYERS    = 2
DROPOUT       = 0.5      # was 0.4
BATCH_SIZE    = 32
MAX_EPOCHS    = 25
PATIENCE      = 5        # stop if macro-F1 hasn't improved for 5 epochs
LEARNING_RATE = 3e-4     # was 8e-4
WEIGHT_DECAY  = 1e-3

# Augmentation strength (training clips only)
NOISE_STD      = 0.05    # Gaussian noise relative to each feature's scale
FRAME_DROP_P   = 0.10    # chance each frame is replaced by its neighbour

MAX_WINDOWS_PER_VIDEO = 100

# Class list - ORDER MATTERS, the real-time script uses the same order
CLASS_NAMES = ["Normal", "Fire", "RoadAccidents", "Anomaly"]
NUM_CLASSES = len(CLASS_NAMES)

CLASS_MAP = {
    "NormalVideos":  0,
    "Arson":         1,
    "Explosion":     1,
    "RoadAccidents": 2,
    # everything else -> 3 (Anomaly)
}

torch.manual_seed(42)
np.random.seed(42)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Using device: {device}")

# ================================================
# DATASET - loads windows from disk on demand, augments training clips
# ================================================
class WindowDataset(Dataset):
    def __init__(self, windows, feature_files, augment=False):
        self.windows = windows
        self.files   = feature_files
        self.augment = augment
        self.cache   = {}

    def _features(self, vid):
        if vid not in self.cache:
            self.cache[vid] = np.load(self.files[vid], mmap_mode="r")
        return self.cache[vid]

    def __len__(self):
        return len(self.windows)

    def __getitem__(self, i):
        vid, start, label = self.windows[i]
        seq = np.array(self._features(vid)[start:start + SEQUENCE_LEN], dtype=np.float32)
        if seq.shape[0] < SEQUENCE_LEN:
            pad = np.repeat(seq[-1:], SEQUENCE_LEN - seq.shape[0], axis=0)
            seq = np.vstack([seq, pad])

        if self.augment:
            # random frame dropout: copy the previous frame (simulates dropped frames)
            drop = np.random.rand(SEQUENCE_LEN) < FRAME_DROP_P
            drop[0] = False
            for t in np.where(drop)[0]:
                seq[t] = seq[t - 1]
            # small Gaussian noise scaled to the clip's feature magnitude
            seq = seq + np.random.randn(*seq.shape).astype(np.float32) * NOISE_STD * (seq.std() + 1e-6)

        return torch.from_numpy(seq), label

# ================================================
# MODEL - BiGRU with temporal mean pooling
# The 'use_mean_pool' buffer tells the real-time script which pooling to use.
# ================================================
class BiGRUClassifier(nn.Module):
    def __init__(self, num_classes=NUM_CLASSES, hidden=HIDDEN_SIZE):
        super().__init__()
        self.bigru = nn.GRU(
            input_size=FEATURE_SIZE, hidden_size=hidden,
            num_layers=NUM_LAYERS, batch_first=True, bidirectional=True,
            dropout=DROPOUT if NUM_LAYERS > 1 else 0
        )
        self.classifier = nn.Sequential(
            nn.Linear(hidden * 2, 128),
            nn.ReLU(),
            nn.Dropout(DROPOUT),
            nn.Linear(128, num_classes)
        )
        self.register_buffer("use_mean_pool", torch.tensor(1))

    def forward(self, x):
        out, _ = self.bigru(x)           # (batch, 30, hidden*2)
        out = out.mean(dim=1)            # average over all 30 time steps
        return self.classifier(out)

# ================================================
# BUILD WINDOWS, SPLIT BY VIDEO
# ================================================
def build_windows(df, video_indices):
    windows = []
    for vid in video_indices:
        row    = df.iloc[vid]
        label  = CLASS_MAP.get(row["class"], 3)
        n      = int(row["n_frames"])
        starts = list(range(0, max(n - SEQUENCE_LEN, 0) + 1, STRIDE))
        if len(starts) > MAX_WINDOWS_PER_VIDEO:
            pick   = np.linspace(0, len(starts) - 1, MAX_WINDOWS_PER_VIDEO).astype(int)
            starts = [starts[p] for p in pick]
        windows += [(vid, s, label) for s in starts]
    return windows

def load_data():
    df = pd.read_csv(MANIFEST_PATH)
    df["file"] = df["feature_path"].apply(lambda p: os.path.join(BASE_PATH, p))
    missing = ~df["file"].apply(os.path.exists)
    if missing.any():
        print(f"Skipping {missing.sum()} videos with missing .npy files")
    df = df[~missing].reset_index(drop=True)
    df["y"] = df["class"].map(lambda c: CLASS_MAP.get(c, 3))

    # Same video-level split as v1 (random_state=42) so results are comparable
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    tr_idx, va_idx = next(splitter.split(df, df["y"], groups=df["video_id"]))

    train_w = build_windows(df, tr_idx)
    val_w   = build_windows(df, va_idx)

    print(f"\nVideos  - train: {len(tr_idx)}, val: {len(va_idx)}")
    print(f"Windows - train: {len(train_w)}, val: {len(val_w)}")
    for c, name in enumerate(CLASS_NAMES):
        print(f"  {name:<14} train {sum(w[2]==c for w in train_w):>6}"
              f"   val {sum(w[2]==c for w in val_w):>6}")
    return df["file"].tolist(), train_w, val_w

# ================================================
# TRAIN / EVALUATE
# ================================================
def run_epoch(model, loader, criterion, optimizer=None):
    training = optimizer is not None
    model.train() if training else model.eval()
    total_loss = 0.0
    probs_all, labels_all = [], []

    with torch.set_grad_enabled(training):
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            out  = model(x)
            loss = criterion(out, y)
            if training:
                optimizer.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
            total_loss += loss.item()
            probs_all.append(torch.softmax(out, 1).detach().cpu().numpy())
            labels_all.append(y.cpu().numpy())

    probs  = np.concatenate(probs_all)
    labels = np.concatenate(labels_all)
    preds  = probs.argmax(1)
    acc      = 100 * (preds == labels).mean()
    macro_f1 = f1_score(labels, preds, average="macro", zero_division=0)
    return total_loss / len(loader), acc, macro_f1, probs, labels

def binary_report(probs, labels):
    """Normal vs Abnormal - the decision that actually triggers an alert."""
    abnormal_score = 1.0 - probs[:, 0]          # used for the ROC curve / AUC
    y_true = (labels != 0).astype(int)
    y_pred = (probs.argmax(1) != 0).astype(int)  # same decision as the confusion matrix
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    auc = roc_auc_score(y_true, abnormal_score)
    print("\nBINARY RESULTS (Normal vs Abnormal)")
    print(f"  Accuracy          : {100*(tp+tn)/len(y_true):.2f}%")
    print(f"  Abnormal recall   : {100*tp/(tp+fn):.2f}%   (incidents caught)")
    print(f"  Abnormal precision: {100*tp/max(tp+fp,1):.2f}%   (alerts that were real)")
    print(f"  False alarm rate  : {100*fp/(fp+tn):.2f}%   (normal clips flagged)")
    print(f"  ROC-AUC           : {auc:.4f}")
    return y_true, abnormal_score, auc

def plot_graphs(hist):
    ep = range(1, len(hist["tl"]) + 1)
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(18, 5))
    a1.plot(ep, hist["tl"], "b-o", ms=4, label="Train Loss")
    a1.plot(ep, hist["vl"], "r-o", ms=4, label="Val Loss")
    a1.set(title="Loss", xlabel="Epoch", ylabel="Loss"); a1.legend(); a1.grid(True)
    a2.plot(ep, hist["ta"], "b-o", ms=4, label="Train Accuracy")
    a2.plot(ep, hist["va"], "r-o", ms=4, label="Val Accuracy")
    a2.set(title="Accuracy", xlabel="Epoch", ylabel="Accuracy (%)"); a2.legend(); a2.grid(True)
    a3.plot(ep, hist["tf"], "b-o", ms=4, label="Train Macro-F1")
    a3.plot(ep, hist["vf"], "r-o", ms=4, label="Val Macro-F1")
    a3.set(title="Macro F1-score", xlabel="Epoch", ylabel="F1"); a3.legend(); a3.grid(True)
    plt.tight_layout(); plt.savefig(GRAPH_SAVE, dpi=150); plt.show()
    print(f"Graphs saved to: {GRAPH_SAVE}")

def plot_confusion(cm):
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(NUM_CLASSES)); ax.set_xticklabels(CLASS_NAMES, rotation=30)
    ax.set_yticks(range(NUM_CLASSES)); ax.set_yticklabels(CLASS_NAMES)
    ax.set(xlabel="Predicted", ylabel="Actual", title="Confusion Matrix (Validation)")
    for i in range(NUM_CLASSES):
        for j in range(NUM_CLASSES):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black")
    plt.tight_layout(); plt.savefig(CM_SAVE, dpi=150); plt.show()
    print(f"Confusion matrix saved to: {CM_SAVE}")

def plot_roc(y_true, scores, auc):
    fpr, tpr, _ = roc_curve(y_true, scores)
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.plot(fpr, tpr, "b-", lw=2, label=f"BiGRU (AUC = {auc:.3f})")
    ax.plot([0, 1], [0, 1], "k--", lw=1, label="Random")
    ax.set(xlabel="False Positive Rate", ylabel="True Positive Rate",
           title="ROC Curve - Normal vs Abnormal"); ax.legend(); ax.grid(True)
    plt.tight_layout(); plt.savefig(ROC_SAVE, dpi=150); plt.show()
    print(f"ROC curve saved to: {ROC_SAVE}")

# ================================================
# MAIN
# ================================================
if __name__ == "__main__":
    print("=" * 60)
    print("BiGRU Multi-Class Training v2:", " / ".join(CLASS_NAMES))
    print("=" * 60)

    files, train_w, val_w = load_data()

    counts  = np.bincount([w[2] for w in train_w], minlength=NUM_CLASSES).astype(float)
    weights = counts.sum() / (NUM_CLASSES * np.maximum(counts, 1))
    print("\nClass weights:", {n: round(w, 2) for n, w in zip(CLASS_NAMES, weights)})

    train_loader = DataLoader(WindowDataset(train_w, files, augment=True),
                              batch_size=BATCH_SIZE, shuffle=True)
    val_loader   = DataLoader(WindowDataset(val_w, files),
                              batch_size=BATCH_SIZE, shuffle=False)

    model     = BiGRUClassifier().to(device)
    criterion = nn.CrossEntropyLoss(weight=torch.FloatTensor(weights).to(device),
                                    label_smoothing=0.1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE,
                                  weight_decay=WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="max",
                                                           factor=0.5, patience=2)

    hist = {k: [] for k in ("tl", "vl", "ta", "va", "tf", "vf")}
    best_f1, best_epoch, waited = -1.0, 0, 0

    print("\nStarting training (early stopping on validation macro-F1)...\n" + "=" * 60)
    for epoch in range(MAX_EPOCHS):
        tl, ta, tf, _, _ = run_epoch(model, train_loader, criterion, optimizer)
        vl, va, vf, _, _ = run_epoch(model, val_loader, criterion)
        scheduler.step(vf)
        for k, v in zip(hist, (tl, vl, ta, va, tf, vf)):
            hist[k].append(v)

        saved = ""
        if vf > best_f1:
            best_f1, best_epoch, waited = vf, epoch + 1, 0
            torch.save(model.state_dict(), MODEL_SAVE)
            saved = "✓ SAVED"
        else:
            waited += 1

        print(f"Epoch [{epoch+1:2d}/{MAX_EPOCHS}] Train Loss {tl:.4f} Acc {ta:.2f}% F1 {tf:.3f} | "
              f"Val Loss {vl:.4f} Acc {va:.2f}% F1 {vf:.3f} {saved}")

        if waited >= PATIENCE:
            print(f"\nEarly stopping: no improvement for {PATIENCE} epochs.")
            break

    print(f"\nBest epoch: {best_epoch}   Best validation macro-F1: {best_f1:.3f}")

    # Final evaluation with the best model
    model.load_state_dict(torch.load(MODEL_SAVE, map_location=device))
    _, va, vf, probs, labels = run_epoch(model, val_loader, criterion)
    preds = probs.argmax(1)

    print("\n4-CLASS RESULTS")
    print(classification_report(labels, preds, labels=list(range(NUM_CLASSES)),
                                target_names=CLASS_NAMES, digits=3, zero_division=0))
    cm = confusion_matrix(labels, preds, labels=list(range(NUM_CLASSES)))
    print("Confusion Matrix:\n", cm)

    y_true, scores, auc = binary_report(probs, labels)

    plot_graphs(hist)
    plot_confusion(cm)
    plot_roc(y_true, scores, auc)
    print("\nTRAINING COMPLETE - model saved to:", MODEL_SAVE)