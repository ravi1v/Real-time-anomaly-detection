# Real-Time Public Safety Surveillance — Anomaly, Fire & Road-Accident Detection

MobileNetV2 + BiGRU (UCF-Crime) + CLIP zero-shot scene recogniser + colour/flicker fire detector, with a multi-channel alert system (e-mail with snapshot, Telegram with snapshot, SMS, NodeMCU buzzer, desktop popup, CSV log).

## Table of Contents

1. [How It Works](#how-it-works)
2. [Dataset: UCF-Crime](#dataset-ucf-crime)
3. [Results](#results)
4. [Limitations](#limitations)
5. [Setup](#setup)
6. [Run the App](#run-the-app)
7. [Scripts](#scripts)
8. [Project Files](#project-files)
9. [Alert Channels](#alert-channels)
10. [Hardware (NodeMCU)](#hardware-nodemcu)

---

## How It Works

Three detectors run on every camera:

```
camera / video ──► 3 samples per second ─┬─► MobileNetV2 ─► 30-frame window (10 s) ─► BiGRU
                                         │      "is something abnormal?"  Normal · Fire · RoadAccidents · Anomaly
                                         │      alert: 7 of last 10 checks with 1 − P(Normal) ≥ 0.7
                                         │
                                         └─► CLIP ViT-B/32 scene recogniser (zero-shot, text prompts)
                                                "what is it?"  Fire · Explosion · RoadAccidents · Fight · Weapon ·
                                                MedicalEmergency · Stampede · Flood · Vandalism · Collapse
                                                alert: category score averaged over 2 s ≥ 0.6 (road accidents 0.7)
every frame ──► flame colour + flicker detector (alert only if CLIP also sees fire/explosion ≥ 0.05)

Fusion: a BiGRU "Anomaly" takes the scene recogniser's label when CLIP is ≥ 0.5 sure of one type;
        a BiGRU alert is suppressed when CLIP is ≥ 90 % sure the scene is normal.
        Alerts: e-mail + snapshot, Telegram + snapshot, SMS, NodeMCU buzzer, desktop popup, CSV log (30 s cooldown per type).
```

**Why two models:** the BiGRU was trained on UCF-Crime and only knows 4 groups. CLIP was trained on 2 billion image–text pairs, so it can recognise emergencies UCF-Crime has no class for (weapon, medical emergency, stampede, flood, collapse) and gives a specific label instead of "Anomaly".

---

## Dataset: UCF-Crime

The BiGRU is trained and evaluated on **UCF-Crime**, a large-scale surveillance-video dataset of real-world anomalies (arrest, abuse, arson, assault, burglary, explosion, fighting, road accidents, robbery, shooting, shoplifting, stealing, vandalism) plus normal videos.

| Resource | Link |
|---|---|
| UCF-Crime dataset (Kaggle) | https://www.kaggle.com/datasets/odins0n/ucf-crime-dataset |

How it is used in this project:

- Frames are indexed with `build_manifest.py`, and MobileNetV2 features are extracted with `feature_extraction.py` (saved to `features/`).
- Training and evaluation use a **video-level split**, so frames from one video never appear in both train and test.
- The official UCF-Crime test frames are not on disk, so the **held-out validation videos (318)** serve as the test set. `5_evaluate_test.py` automatically uses the official test set if `feature_manifest_test.csv` exists.

---

## Results

### 1. Real-world benchmark — 45 YouTube CCTV videos (`python 6_benchmark.py`)

33 incidents across 10 emergency types + 12 normal videos (shops, supermarket, office, traffic, parking). Thresholds were set on the *tune* half only; the *held-out* half was never used for tuning.

| System | Videos | Incidents detected | Correct type | Normal videos with a false alarm |
|---|---|---|---|---|
| Old: BiGRU + fire detector | all 45 | 23/33 (70 %) | 17/33 (52 %) | 4/12 (33 %) |
| **New: BiGRU + CLIP + fire detector** | all 45 | **30/33 (91 %)** | **28/33 (85 %)** | **1/12 (8 %)** |
| New | held-out only | 10/13 | 10/13 | 0/6 |

**Per type (new system):** Fire 4/4 · Explosion 3/3 · Road accident 5/5 · Stampede 2/2 · Vandalism 3/3 · Flood 1/1 · Collapse 1/1 · Robbery/weapon 4/5 · Fight 3/4 · Medical emergency 2/5.

> **Note:** the CLIP check on the flame-colour detector was added after a held-out false alarm (the same problem was already visible on the tuning half), so the held-out 0/6 is slightly optimistic.

### 2. Anomaly activity detection per crime type (UCF-Crime, held-out videos)

Run with `python 5_evaluate_test.py activities`. Each held-out video from the [UCF-Crime dataset](https://www.kaggle.com/datasets/odins0n/ucf-crime-dataset) is replayed with the live alert rule (BiGRU, 7 of the last 10 checks abnormal):

| Activity | Detected | Activity | Detected |
|---|---|---|---|
| Arrest | 12/12 (100 %) | Abuse | 6/7 (86 %) |
| Shooting | 4/4 (100 %) | Stealing | 19/22 (86 %) |
| Vandalism | 7/7 (100 %) | Explosion | 5/6 (83 %) |
| Arson | 9/9 (100 %) | Robbery | 20/25 (80 %) |
| Burglary | 17/18 (94 %) | Assault | 6/8 (75 %) |
| Fighting | 10/11 (91 %) | Shoplifting | 2/4 (50 %) |
| Road accidents | 21/24 (88 %) | **All anomaly videos** | **138/157 (88 %)** |

**False alarms:** 64 of 161 normal UCF videos (40 %) raised at least one alert with the BiGRU alone. These are long, low-quality videos; the CLIP veto cannot be tested here because the frames are not on disk (on the YouTube normal videos the full system gave 1/12).

### 3. BiGRU on UCF-Crime (318 held-out videos, video-level split)

| Model | Acc. Normal vs Abnormal | Recall | Precision | False alarm | Clip AUC | Video AUC | Macro-F1 (4-class) |
|---|---|---|---|---|---|---|---|
| 4-class v1 | 80.86 % | 71.04 % | 58.98 % | 15.97 % | 0.840 | 0.828 | 0.447 |
| **4-class v2 (final)** | **80.96 %** | **76.42 %** | 58.44 % | 17.57 % | 0.824 | 0.814 | **0.477** |

Dataset source: [UCF-Crime on Kaggle](https://www.kaggle.com/datasets/odins0n/ucf-crime-dataset). Full classification reports are in `classification_report.txt`.

---

## Limitations

- **Medical emergencies are the weakest type (2/5).** A person slowly sinking to the floor looks very similar to normal activity in single frames.
- Busy news clips often produce a second alert with a different label (e.g. "Stampede" when people run away from a robbery) — the first alert is usually the right one.
- Detection needs ~2 s (scene recogniser) to ~13 s (BiGRU: 10 s window + confirmation).
- CPU only: 720p runs about 2x faster than real time; 1080p (with the web app display) slightly slower than real time.
- 45 videos is a small test set; numbers will vary on other cameras.

---

## Setup

```bash
pip install -r requirements.txt
copy settings.example.json settings.json    # Windows  (Linux/macOS: cp settings.example.json settings.json)
```

Then fill in the e-mail settings and NodeMCU IP in `settings.json`, or use the app's Settings page.

> `settings.json` holds the Gmail **App Password** and is git-ignored — never commit it.

---

## Run the App

```bash
python server.py            # or double-click start_sentinel.bat
```

Opens **http://localhost:8000**:

| Page | What it does |
|---|---|
| `/` | 3D landing page — panoramic ring of real CCTV detections, results, pipeline |
| `/console/` | **Live console** (same design): live detection on webcam / video file / screen / IP camera with the annotated stream, telemetry and alert feed; video analysis with timeline charts and event snapshots; alert log with REAL/FALSE verification; all settings + channel tests |

`server.py` runs the detector (BiGRU + CLIP + fire detector) and the alert system (e-mail, NodeMCU, popup, CSV log) and serves the website from `website/out`.

Build the website once (or after editing it):

```bash
cd website && npm install && npm run build
```

---

## Scripts

No browser needed:

| What | Command |
|---|---|
| Live detection in an OpenCV window | `python 3_realtime_detect.py [0 \| screen \| video.mp4 \| rtsp://...]` |
| Test a recorded video → events + timeline figure | `python 4_test_video.py test_video.mp4` |
| Evaluate BiGRU models on held-out UCF-Crime videos | `python 5_evaluate_test.py` |
| Real-world benchmark (45 YouTube videos) | `python 6_benchmark.py extract` (once), then `python 6_benchmark.py evaluate` |
| One real alert e-mail per emergency type | `python 7_email_alert_demo.py` |
| Annotated demo videos | `python 8_make_demo_videos.py` |

`app.py` is the earlier Streamlit version of the console; it still works with `streamlit run app.py`, but the website console replaces it.

---

## Project Files

| File | Purpose |
|---|---|
| `build_manifest.py`, `feature_extraction.py` | Step 1 — frame manifest, MobileNetV2 features (`features/`) from UCF-Crime |
| `2_train_bigru.ipynb` | Step 2 — original 2-class BiGRU (`bigru_model.pth`) |
| `2b_train_bigru_multiclass.py` | Step 2b — 4-class BiGRU (`bigru_4class.pth`, v1 in `bigru_4class_V1.pth`) |
| `3_realtime_detect.py` | Step 3 — real-time detection (OpenCV window) |
| `4_test_video.py` | Step 4 — offline test on a video file |
| `5_evaluate_test.py` | Step 5 — final evaluation + report figures |
| `6_benchmark.py` | Step 6 — real-world benchmark (`youtube_tests/benchmark/`) |
| `7_email_alert_demo.py` | Step 7 — sends one real alert e-mail per emergency type from the test videos |
| `classification_report.txt` | Classification reports of the BiGRU and the complete system |
| `server.py`, `start_sentinel.bat` | **The app**: detection/alert API + serves the website and console |
| `website/` | 3D landing page + live console (Next.js, React Three Fiber) — see `website/README.md` |
| `app.py`, `studio_ui.py` | Earlier Streamlit console (optional) |
| `hybrid.py` | **The detector**: BiGRU + CLIP + fire detector, temporal confirmation, fusion |
| `emergency_clip.py` | CLIP scene recogniser and its text prompts per emergency type |
| `detector_core.py` | BiGRU model loading, MobileNetV2 extractor, video sources, overlay, video analysis |
| `alerts.py`, `alert_system.py` | Alert channels; event details, emergency numbers, fire detector |
| `config.py`, `settings.json` | Settings |

---

## Alert Channels

### Telegram alerts (free)

Console → Settings → **Telegram alerts**:

1. Create a bot with @BotFather (`/newbot`) and paste the token.
2. Press **Start** in the bot.
3. Click **Connect** (links every chat that pressed Start).
4. Click **Test Telegram**.

Every alert arrives as the camera snapshot with type, severity, location, time, recommended action, emergency numbers and the detection detail. The token is stored only in `settings.json`.

### SMS alerts

Console → Settings → **SMS alerts**: switch on, pick a provider, enter the phone numbers, press **Test SMS**.

| Provider | What you need | Number format |
|---|---|---|
| **Twilio** (worldwide) | Account SID, Auth token, a Twilio phone number (twilio.com → Console). Trial accounts can only text numbers you have verified. | `+919876543210` |
| **Fast2SMS** (India) | API key (fast2sms.com → Dev API). Uses the Quick SMS route (paid per SMS). | `9876543210` |

Every alert sends one SMS (≤ 160 characters) to every number, e.g.:

```
ALERT CRITICAL: Fire - Main Gate Camera 10:15. Evacuate the area immediately. Do not use lifts. Call the fire brigade. Call 101, 108, 112.
```

The token / API key are stored only in `settings.json` (git-ignored) and are never sent back to the browser.

---

## Hardware (NodeMCU)

The detector sends `GET http://<esp_ip>/alert?type=<code>`:

| Code | Meaning | Responder |
|---|---|---|
| `1` | Fire / explosion / collapse | Fire brigade |
| `2` | Road accident / medical emergency | Ambulance |
| `3` | Fight / weapon / stampede / flood / other | Police |
