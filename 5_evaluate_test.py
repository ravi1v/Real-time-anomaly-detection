# ================================================
# Script 5 - Final Evaluation on unseen videos
#
# Uses the official UCF-Crime TEST set if its features exist
# (feature_manifest_test.csv). Otherwise it automatically uses the
# 318 HELD-OUT validation videos - the same video-level split the 4-class
# models were trained with (random_state=42), so none of these videos
# were used for training.
#
# Tests every model side by side and saves report-ready tables and figures:
#   - test_results_summary.csv      (comparison table for the report)
#   - test_confusion_<model>.png    (4-class models)
#   - test_roc_comparison.png       (ROC curves of all models together)
#
# Run:   python 5_evaluate_test.py              (everything)
#        python 5_evaluate_test.py activities   (only detection per crime type)
# ================================================

import os
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import (classification_report, confusion_matrix,
                             f1_score, roc_auc_score, roc_curve)
import matplotlib.pyplot as plt
import warnings
warnings.filterwarnings('ignore')

BASE_PATH     = r"D:\Final year project"
TEST_MANIFEST  = os.path.join(BASE_PATH, "feature_manifest_test.csv")
TRAIN_MANIFEST = os.path.join(BASE_PATH, "feature_manifest_train.csv")

# Models to compare (any missing file is skipped)
MODELS = {
    "Original 2-class (random split)": "bigru_model.pth",
    "4-class v1":                      "bigru_4class_v1.pth",
    "4-class v2 (final)":              "bigru_4class.pth",
}

SEQUENCE_LEN = 30
STRIDE       = 15
FEATURE_SIZE = 1280
NUM_LAYERS   = 2
BATCH_SIZE   = 64

CLASS_NAMES_4 = ["Normal", "Fire", "RoadAccidents", "Anomaly"]
CLASS_MAP_4   = {"NormalVideos": 0, "Arson": 1, "Explosion": 1, "RoadAccidents": 2}

# ================================================
# MODEL (loads v1 / v2 / 2-class automatically)
# ================================================
class BiGRUClassifier(nn.Module):
    def __init__(self, num_classes, hidden, mean_pool):
        super().__init__()
        self.mean_pool = mean_pool
        if mean_pool:
            self.register_buffer("use_mean_pool", torch.tensor(1))
        self.bigru = nn.GRU(FEATURE_SIZE, hidden, NUM_LAYERS, batch_first=True,
                            bidirectional=True, dropout=0.4)
        self.classifier = nn.Sequential(nn.Linear(hidden * 2, 128), nn.ReLU(),
                                        nn.Dropout(0.4), nn.Linear(128, num_classes))

    def forward(self, x):
        out, _ = self.bigru(x)
        out = out.mean(1) if self.mean_pool else out[:, -1, :]
        return self.classifier(out)

def load_model(path):
    state = torch.load(path, map_location="cpu")
    m = BiGRUClassifier(state["classifier.3.weight"].shape[0],
                        state["bigru.weight_hh_l0"].shape[1],
                        "use_mean_pool" in state)
    m.load_state_dict(state)
    m.eval()
    return m

# ================================================
# TEST WINDOWS (all windows of every test video)
# ================================================
def get_eval_videos():
    """Official test set if available, else the held-out validation videos."""
    if os.path.exists(TEST_MANIFEST):
        return pd.read_csv(TEST_MANIFEST), "UCF-Crime Test set"

    # Rebuild EXACTLY the same split as 2b_train_bigru_multiclass.py
    df = pd.read_csv(TRAIN_MANIFEST)
    exists = df["feature_path"].apply(lambda p: os.path.exists(os.path.join(BASE_PATH, p)))
    df = df[exists].reset_index(drop=True)
    y = df["class"].map(lambda c: CLASS_MAP_4.get(c, 3))
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    _, va_idx = next(splitter.split(df, y, groups=df["video_id"]))
    return df.iloc[va_idx].reset_index(drop=True), "Held-out validation videos"

def load_test_windows(df):
    seqs, cls4, vids = [], [], []
    for vid_idx, row in df.iterrows():
        path = os.path.join(BASE_PATH, row["feature_path"])
        if not os.path.exists(path):
            continue
        feats = np.load(path).astype(np.float32)
        if len(feats) < SEQUENCE_LEN:
            feats = np.vstack([feats, np.repeat(feats[-1:], SEQUENCE_LEN - len(feats), 0)])
        for s in range(0, len(feats) - SEQUENCE_LEN + 1, STRIDE):
            seqs.append(feats[s:s + SEQUENCE_LEN])
            cls4.append(CLASS_MAP_4.get(row["class"], 3))
            vids.append(vid_idx)
    print(f"Videos: {df.shape[0]}   Windows: {len(seqs)}")
    return np.stack(seqs), np.array(cls4), np.array(vids)

def predict(model, seqs):
    probs = []
    with torch.no_grad():
        for i in range(0, len(seqs), BATCH_SIZE):
            probs.append(torch.softmax(model(torch.from_numpy(seqs[i:i + BATCH_SIZE])), 1).numpy())
    return np.concatenate(probs)

def video_level(scores, labels_bin, vids):
    """Video is abnormal if its 3-window moving average ever exceeds 0.5
    (similar to the real-time confirmation rule)."""
    v_true, v_score = [], []
    for v in np.unique(vids):
        s = scores[vids == v]
        smooth = np.convolve(s, np.ones(3) / 3, mode="valid") if len(s) >= 3 else s
        v_score.append(smooth.max())
        v_true.append(labels_bin[vids == v][0])
    v_true, v_score = np.array(v_true), np.array(v_score)
    return roc_auc_score(v_true, v_score), 100 * ((v_score >= 0.5) == v_true).mean()

def plot_confusion(cm, title, path):
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(4)); ax.set_xticklabels(CLASS_NAMES_4, rotation=30)
    ax.set_yticks(range(4)); ax.set_yticklabels(CLASS_NAMES_4)
    ax.set(xlabel="Predicted", ylabel="Actual", title=title)
    for i in range(4):
        for j in range(4):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black")
    plt.tight_layout(); plt.savefig(path, dpi=150); plt.close()

# ================================================
# ANOMALY ACTIVITY - detection per crime type
# Replays every held-out video with the live alert rule (3 checks per second,
# alert when 7 of the last 10 checks have 1 - P(Normal) >= 0.7) and reports,
# per original UCF-Crime class, how many videos raised an alert.
# ================================================
def per_crime_type(eval_df, model_file="bigru_4class.pth"):
    model = load_model(os.path.join(BASE_PATH, model_file))
    rows = []
    for _, row in eval_df.iterrows():
        path = os.path.join(BASE_PATH, row["feature_path"])
        if not os.path.exists(path):
            continue
        f = np.load(path).astype(np.float32)
        if len(f) < SEQUENCE_LEN:
            f = np.vstack([f, np.repeat(f[-1:], SEQUENCE_LEN - len(f), 0)])
        w = np.stack([f[s:s + SEQUENCE_LEN] for s in range(len(f) - SEQUENCE_LEN + 1)])
        hits = (1 - predict(model, w)[:, 0] >= 0.7).astype(int)
        alert = any(hits[max(0, i - 9):i + 1].sum() >= 7 for i in range(len(hits)))
        rows.append((row["class"], alert, hits.mean()))
    d = pd.DataFrame(rows, columns=["Activity", "alert", "flagged"])
    t = d.groupby("Activity").agg(Videos=("alert", "size"), Alerted=("alert", "sum"),
                                  flagged=("flagged", "mean")).reset_index()
    t["Detection %"] = (100 * t["Alerted"] / t["Videos"]).round(0)
    t["Time flagged %"] = (100 * t["flagged"]).round(0)
    t["Activity"] = t["Activity"].replace({"NormalVideos": "Normal (false alarm)"})
    t = t.drop(columns="flagged").sort_values("Detection %", ascending=False)
    t.to_csv(os.path.join(BASE_PATH, "anomaly_by_activity.csv"), index=False)
    print("\nANOMALY ACTIVITY - detection per crime type (saved to anomaly_by_activity.csv)")
    print(t.to_string(index=False))
    return t


# ================================================
# MAIN
# ================================================
if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "activities":     # only the per-crime-type table
        per_crime_type(get_eval_videos()[0])
        sys.exit()

    print("=" * 60)
    eval_df, eval_name = get_eval_videos()
    print(f"FINAL EVALUATION ON: {eval_name}")
    print("=" * 60)
    seqs, cls4, vids = load_test_windows(eval_df)
    using_validation = not os.path.exists(TEST_MANIFEST)
    y_bin = (cls4 != 0).astype(int)

    rows = []
    plt.figure(figsize=(6, 5.5))

    for name, fname in MODELS.items():
        path = os.path.join(BASE_PATH, fname)
        if not os.path.exists(path):
            print(f"\n[skip] {name}: {fname} not found")
            continue
        if using_validation and fname == "bigru_model.pth":
            # This model was trained on a RANDOM window split of all training videos,
            # so it has already seen these validation videos - testing it here is unfair.
            print(f"\n[skip] {name}: it was trained on these videos (random split), "
                  f"so it can only be fairly tested on the official Test set")
            continue

        model = load_model(path)
        probs = predict(model, seqs)
        n_cls = probs.shape[1]
        abnormal_score = 1.0 - probs[:, 0]
        pred_bin = (probs.argmax(1) != 0).astype(int)

        tn, fp, fn, tp = confusion_matrix(y_bin, pred_bin, labels=[0, 1]).ravel()
        auc = roc_auc_score(y_bin, abnormal_score)
        v_auc, v_acc = video_level(abnormal_score, y_bin, vids)

        row = {
            "Model": name,
            "Accuracy (N vs A) %": round(100 * (tp + tn) / len(y_bin), 2),
            "Recall %":            round(100 * tp / (tp + fn), 2),
            "Precision %":         round(100 * tp / max(tp + fp, 1), 2),
            "F1 (abnormal)":       round(2 * tp / max(2 * tp + fp + fn, 1), 3),
            "False alarm %":       round(100 * fp / (fp + tn), 2),
            "Clip AUC":            round(auc, 4),
            "Video AUC":           round(v_auc, 4),
            "Video accuracy %":    round(v_acc, 2),
            "Macro-F1 (4 class)":  "",
        }

        print(f"\n{'-'*60}\n{name}  ({fname}, {n_cls} classes)\n{'-'*60}")
        if n_cls == 4:
            pred4 = probs.argmax(1)
            row["Macro-F1 (4 class)"] = round(f1_score(cls4, pred4, average="macro"), 3)
            print(classification_report(cls4, pred4, labels=[0, 1, 2, 3],
                                        target_names=CLASS_NAMES_4, digits=3, zero_division=0))
            cm = confusion_matrix(cls4, pred4, labels=[0, 1, 2, 3])
            print("Confusion Matrix:\n", cm)
            safe = fname.replace(".pth", "")
            plot_confusion(cm, f"Test Confusion Matrix - {name}",
                           os.path.join(BASE_PATH, f"test_confusion_{safe}.png"))

        for k, v in row.items():
            if k != "Model":
                print(f"  {k:<22}: {v}")
        rows.append(row)

        fpr, tpr, _ = roc_curve(y_bin, abnormal_score)
        plt.plot(fpr, tpr, lw=2, label=f"{name} (AUC={auc:.3f})")

    plt.plot([0, 1], [0, 1], "k--", lw=1, label="Random")
    plt.xlabel("False Positive Rate"); plt.ylabel("True Positive Rate")
    plt.title(f"ROC Curves - {eval_name}"); plt.legend(fontsize=8); plt.grid(True)
    plt.tight_layout(); plt.savefig(os.path.join(BASE_PATH, "test_roc_comparison.png"), dpi=150)
    plt.close()

    summary = pd.DataFrame(rows)
    summary.to_csv(os.path.join(BASE_PATH, "test_results_summary.csv"), index=False)
    print("\n" + "=" * 60 + "\nSUMMARY (saved to test_results_summary.csv)\n" + "=" * 60)
    print(summary.to_string(index=False))
    print("\nFigures saved: test_roc_comparison.png, test_confusion_*.png")
    per_crime_type(eval_df)
