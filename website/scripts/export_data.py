"""
Exports the project's real results into the website:
  website/public/data/site.json      - benchmark, per-activity, BiGRU metrics, detection catalogue
  website/public/feeds/<type>.jpg    - one CCTV frame per alert type, taken at the moment
                                       the detector raised that alert (from the benchmark run)
Run from the project root:   python website/scripts/export_data.py
"""
import json, os
import cv2
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB = os.path.join(ROOT, "website", "public")
BENCH = os.path.join(ROOT, "youtube_tests", "benchmark")
os.makedirs(os.path.join(WEB, "data"), exist_ok=True)
os.makedirs(os.path.join(WEB, "feeds"), exist_ok=True)

# id, label, video, alert time (s, from 7_email_alert_demo run), severity, nodemcu code, description
FEEDS = [
    ("anomaly",   "Anomaly activity",  "test_video",  64, "HIGH",     3, "Abuse, assault, burglary, robbery, stealing, shoplifting - learned from UCF-Crime by the BiGRU."),
    ("fight",     "Fight",             "pghj5IUpbgM", 13, "HIGH",     3, "People fighting, punching or beating someone."),
    ("weapon",    "Weapon",            "Oc9ylarxGMw",  5, "CRITICAL", 3, "Gun or knife pointed at people - armed robbery or attack."),
    ("vandalism", "Vandalism",         "zV0wMxb7ht8",  6, "MEDIUM",   3, "Smashing cars, windows or property."),
    ("fire",      "Fire",              "Vhc1KUuCRmM",  5, "CRITICAL", 1, "Flames or thick smoke - colour/flicker detector confirmed by the scene recogniser."),
    ("explosion", "Explosion",         "F3nNn_GoD8k", 32, "CRITICAL", 1, "Blast, gas cylinder or vehicle explosion."),
    ("accident",  "Road accident",     "1fXmdxUzS54",  5, "CRITICAL", 2, "Vehicle crash, bike hit, person down on the road."),
    ("medical",   "Medical emergency", "5XxaSa14beI", 12, "CRITICAL", 2, "Person collapsing, fainting or lying unconscious."),
    ("stampede",  "Stampede",          "cvcdR_ykW5I",  2, "CRITICAL", 3, "Crowd crush or a crowd surging through an entrance."),
    ("flood",     "Flood",             "lMU-gofubNM",  2, "HIGH",     3, "Water rushing into the area."),
    ("collapse",  "Collapse",          "_vEgatEhun4",  3, "CRITICAL", 1, "Building or structure collapsing."),
    ("normal",    "Normal",            "KMJS66jBtVQ", 20, "CLEAR",    0, "Ordinary activity - no alert. 1 of 12 normal test videos raised a false alarm."),
]

feeds = []
for fid, label, vid, t, sev, code, desc in FEEDS:
    path = os.path.join(ROOT, "test_video.mp4") if vid == "test_video" else os.path.join(BENCH, f"{vid}.mp4")
    cap = cv2.VideoCapture(path)
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, frame = cap.read(); cap.release()
    if not ok:
        raise SystemExit(f"cannot read {vid} @ {t}s")
    h, w = frame.shape[:2]                      # centre-crop to 16:9, 768x432
    tw, th = (w, int(w * 9 / 16)) if w / h < 16 / 9 else (int(h * 16 / 9), h)
    x0, y0 = (w - tw) // 2, (h - th) // 2
    img = cv2.resize(frame[y0:y0 + th, x0:x0 + tw], (768, 432), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(WEB, "feeds", f"{fid}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 82])
    feeds.append({"id": fid, "label": label, "severity": sev, "code": code, "description": desc,
                  "alertAt": t, "source": "test_video.mp4 (CCTV compilation)" if vid == "test_video"
                  else f"https://www.youtube.com/watch?v={vid}",
                  "image": f"/feeds/{fid}.jpg"})

summary = pd.read_csv(os.path.join(BENCH, "benchmark_summary.csv"))
bycat = pd.read_csv(os.path.join(BENCH, "benchmark_by_category.csv"))
acts = pd.read_csv(os.path.join(ROOT, "anomaly_by_activity.csv"))
bigru = pd.read_csv(os.path.join(ROOT, "test_results_summary.csv"))
final = bigru.iloc[-1]

site = {
    "feeds": feeds,
    "benchmark": summary.to_dict("records"),
    "byCategory": bycat.to_dict("records"),
    "activities": acts.to_dict("records"),
    "bigru": {"accuracy": float(final["Accuracy (N vs A) %"]), "recall": float(final["Recall %"]),
              "precision": float(final["Precision %"]), "falseAlarm": float(final["False alarm %"]),
              "clipAuc": float(final["Clip AUC"]), "videoAuc": float(final["Video AUC"]),
              "macroF1": float(final["Macro-F1 (4 class)"])},
}
with open(os.path.join(WEB, "data", "site.json"), "w", encoding="utf-8") as f:
    json.dump(site, f, indent=1)
print("exported", len(feeds), "feeds ->", WEB)
