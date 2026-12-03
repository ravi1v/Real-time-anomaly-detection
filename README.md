# Public-Safety Surveillance — Anomaly, Fire & Road-Accident Detection

MobileNetV2 + BiGRU (UCF-Crime) + CLIP zero-shot scene recogniser + colour/flicker fire detector, with a multi-channel
alert system (e-mail with snapshot, NodeMCU buzzer request, desktop popup, CSV log). The NodeMCU route is a local
prototype request, not a verified connection to emergency services.

## How it works — three detectors on every camera

```
camera / video ──► 3 samples per second ─┬─► MobileNetV2 ─► 30-frame window (10 s) ─► BiGRU
                                         │      "is something abnormal?"  Normal · Fire · RoadAccidents · Anomaly
                                         │      alert: 7 of last 10 checks with 1 − P(Normal) ≥ 0.7
                                         │
                                         └─► CLIP ViT-B/32 scene recogniser (zero-shot, text prompts)
                                                "what is it?"  Fire · Explosion · RoadAccidents · Fight · Weapon ·
                                                MedicalEmergency · Stampede · Flood · Vandalism · Collapse
                                                alert: category score averaged over 2 s ≥ 0.6 (road accidents 0.7)
every decoded frame ──► flame colour + flicker detector (≥1.5% fire-colour area for 10 consecutive frames,
                       mean 10-frame flicker ≥0.15; alert only if CLIP also sees fire/explosion ≥0.05)

Fusion: a BiGRU "Anomaly" takes the scene recogniser's label when a category score is ≥ 0.5;
        a BiGRU alert is suppressed when the CLIP Normal score is ≥ 0.9.
        Alerts: e-mail + snapshot, NodeMCU buzzer request, desktop popup, CSV log (30 s cooldown per type).
```

Why two models: the BiGRU was trained on UCF-Crime and only knows 4 groups; CLIP was trained on
2 billion image–text pairs, so it can recognise emergencies UCF-Crime has no class for (weapon,
medical emergency, stampede, flood, collapse) and gives a specific label instead of "Anomaly".

## Results

### Real-world benchmark — 45 YouTube CCTV videos (`python 6_benchmark.py`)
33 incidents across 10 emergency types + 12 normal videos (shops, supermarket, office, traffic,
parking). Videos were alternated by category into tuning and nominal held-out subsets. Most
thresholds were chosen using tuning videos, but the CLIP Fire+Explosion gate on the colour fire
detector was added after a false alarm on a nominally held-out video was reviewed (the same
orange-object issue was visible on tuning data). The final hybrid therefore incorporates held-out
information: held-out and all-video results below are retrospective/descriptive, not an independent
test estimate. The archived records do not specify a prospective sampling frame or reproducible
selection and adjudication procedure; small category counts are descriptive, not representative.
A fresh, untouched benchmark is required for an independent final evaluation.

| System | Videos | Incidents detected | Correct type | Normal videos with a false alarm |
|---|---|---|---|---|
| Old: BiGRU + fire detector | all 45 | 23/33 (70 %) | 17/33 (52 %) | 4/12 (33 %) |
| New: BiGRU + CLIP + fire detector | all 45 | 30/33 (91 %) | 28/33 (85 %) | 1/12 (8 %) |
| New | held-out only | 10/13 | 10/13 | 0/6 |

Per type (new): Fire 4/4 · Explosion 3/3 · Road accident 5/5 · Stampede 2/2 · Vandalism 3/3 ·
Flood 1/1 · Collapse 1/1 · Robbery/weapon 4/5 · Fight 3/4 · Medical emergency 2/5.

`Detected` means at least one alert per incident video; `Correct type` means at least one alert
matches the benchmark grouping. Fire/Explosion are grouped, and generic Anomaly is accepted for
Fight, Robbery/Weapon and Vandalism. A false alarm means any alert on a Normal video. The held-out
row is post-hoc and must not be reported as independent test performance.

### Anomaly activity detection per crime type (UCF-Crime held-out videos, `python 5_evaluate_test.py activities`)
Each held-out video replayed with the live alert rule (BiGRU, 7 of the last 10 checks abnormal):

| Activity | Detected | Activity | Detected |
|---|---|---|---|
| Arrest | 12/12 (100 %) | Abuse | 6/7 (86 %) |
| Shooting | 4/4 (100 %) | Stealing | 19/22 (86 %) |
| Vandalism | 7/7 (100 %) | Explosion | 5/6 (83 %) |
| Arson | 9/9 (100 %) | Robbery | 20/25 (80 %) |
| Burglary | 17/18 (94 %) | Assault | 6/8 (75 %) |
| Fighting | 10/11 (91 %) | Shoplifting | 2/4 (50 %) |
| Road accidents | 21/24 (88 %) | **All anomaly videos** | **138/157 (88 %)** |

False alarms: 64 of 161 normal UCF videos (40 %) raised at least one alert with the BiGRU alone.
These are long, low-quality videos; the CLIP veto cannot be tested here because the frames are
not on disk (on the YouTube normal videos the full system gave 1/12).

### BiGRU on UCF-Crime (318 held-out validation videos, video-level split)

The official UCF-Crime test features are not present in the supplied project; these are the
video-level validation split used for early stopping/model selection and reported metrics, not an
official test-set evaluation or an independent estimate of generalisation. The window metrics in
the table use 15,733 windows, while video AUC uses one aggregated score per video.

| Model | Window Acc. (N vs A) | Window Recall | Window Precision | Window FAR | Window AUC | Video AUC | Window Macro-F1 (4-class) |
|---|---|---|---|---|---|---|---|
| 4-class v1 | 80.86 % | 71.04 % | 58.98 % | 15.97 % | 0.840 | 0.828 | 0.447 |
| **4-class v2 (final)** | **80.96 %** | **76.42 %** | 58.44 % | 17.57 % | 0.824 | 0.814 | **0.477** |

`5_evaluate_test.py` uses an official test manifest if `feature_manifest_test.csv` exists; otherwise
it reconstructs the held-out validation split.

### Limitations
- **Medical emergencies are the weakest type (2/5).** A person slowly sinking to the floor looks
  very similar to normal activity in single frames.
- Some clips emit multiple alerts with different labels. The paper reports first-alert classification
  separately from the benchmark's at-least-one-alert type-match count; these are different measures.
- A controlled FPS or event-to-alert latency benchmark (resolution, duration, repetitions and
  percentile latency) is not present in the archived outputs. The two-second CLIP history and
  ten-second BiGRU window describe algorithmic context, not measured end-to-end delay.
- The 45-video benchmark is small and the final hybrid was influenced by nominal held-out results;
  performance on new cameras is unknown.

## Setup

Use Python 3.12 or newer. From the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.6" "torchvision>=0.21"
python -m pip install -r requirements.txt
test -f settings.json || cp settings.example.json settings.json
```

`settings.json` holds the Gmail **App Password** and is git-ignored — never commit it.
The first detector run downloads the pretrained MobileNetV2 and CLIP weights. Screen
capture requires a logged-in graphical Linux session; use the webcam, a video path, or
an IP camera when running headless.

## Run

| What | Command |
|---|---|
| **Web app** (live monitor, video analysis, alert log, results, settings) | `streamlit run app.py` |
| Live detection in an OpenCV window | `python 3_realtime_detect.py [0 \| screen \| /path/to/video.mp4 \| rtsp://...]` |
| Test a recorded video → events + timeline figure | `python 4_test_video.py test_video.mp4` |
| Evaluate BiGRU models on held-out UCF-Crime videos | `python 5_evaluate_test.py` |
| Real-world benchmark (45 YouTube videos) | `python 6_benchmark.py extract` (once), then `python 6_benchmark.py evaluate` |

### App pages
- **Live monitor** — webcam, video file, screen (left half) or IP camera. Live status, class
  probabilities, alerts feed, and test-alert buttons.
- **Analyse video** — upload a clip; score timeline, class probabilities, every event with snapshot,
  CSV download. Optionally sends the alerts.
- **Alert log** — every alert with snapshot; mark each REAL / FALSE to measure real-world precision.
- **Model results** — evaluation table and all figures for the report.
- **Settings** — e-mail, recipients, NodeMCU IP, model, threshold, confirmation rule, fire detector,
  plus buttons to test each channel.

## Files

| File | Purpose |
|---|---|
| `build_manifest.py`, `feature_extraction.py` | Step 1 — frame manifest, MobileNetV2 features (`features/`) |
| `2_train_bigru.ipynb` | Step 2 — original 2-class BiGRU (`bigru_model.pth`) |
| `2b_train_bigru_multiclass.py` | Step 2b — 4-class BiGRU (`bigru_4class.pth`, v1 in `bigru_4class_V1.pth`) |
| `3_realtime_detect.py` | Step 3 — real-time detection (OpenCV window) |
| `4_test_video.py` | Step 4 — offline test on a video file |
| `5_evaluate_test.py` | Step 5 — final evaluation + report figures |
| `6_benchmark.py` | Step 6 — real-world benchmark (`youtube_tests/benchmark/`) |
| `7_email_alert_demo.py` | Step 7 — sends one real alert e-mail per emergency type from the test videos |
| `classification_report.txt` | Classification reports of the BiGRU and the complete system |
| `app.py` | Web application |
| `hybrid.py` | **The detector**: BiGRU + CLIP + fire detector, temporal confirmation, fusion |
| `emergency_clip.py` | CLIP scene recogniser and its text prompts per emergency type |
| `detector_core.py` | BiGRU model loading, MobileNetV2 extractor, video sources, overlay, video analysis |
| `alerts.py`, `alert_system.py` | Alert channels; event details, emergency numbers, fire detector |
| `config.py`, `settings.json` | Settings |

## Hardware (NodeMCU)
The detector sends `GET http://<esp_ip>/alert?type=<code>` with
`1 = fire / explosion / collapse`, `2 = road accident / medical emergency` (ambulance),
`3 = fight / weapon / stampede / flood / other` (police).
# Real-time-anomaly-detection
# Real-time-anomaly-detection
