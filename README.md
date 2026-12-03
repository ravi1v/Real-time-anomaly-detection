# Public-Safety Video Anomaly Detection

A prototype computer-vision system for reviewing webcam, video-file, screen-capture, and IP-camera footage. It combines a MobileNetV2 feature extractor and BiGRU temporal classifier with CLIP zero-shot scene recognition and a colour-and-flicker fire detector.

The system can display candidate events, save snapshots, record an alert log, and send configured email, desktop, or NodeMCU prototype notifications. Alerts are not verified emergencies: a person must review the footage before taking action.

## Features

- Live monitoring and uploaded-video analysis through a Streamlit app.
- BiGRU classes: Normal, Fire, RoadAccidents, and Anomaly.
- CLIP scene labels including Fight, Weapon, MedicalEmergency, Stampede, Flood, Vandalism, and Collapse.
- Event snapshots, CSV logging, and configurable notification channels.
- Evaluation scripts that generate metrics, timelines, and figures.

## Requirements

- Linux and Python 3.12 or newer.
- A webcam, video file, or supported IP-camera stream for detection.
- Internet access on the first run to download pretrained MobileNetV2 and CLIP weights.

## Setup

From the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.6" "torchvision>=0.21"
python -m pip install -r requirements.txt
cp settings.example.json settings.json
```

Edit `settings.json` only on your local machine to configure notification options. It may contain an email app password and is excluded from Git; never commit credentials. Screen capture requires a logged-in graphical Linux session.

## Run

Start the web application:

```bash
streamlit run app.py
```

Other useful commands:

```bash
# Live detection: webcam (0), screen, local video, or RTSP stream
python 3_realtime_detect.py 0
python 3_realtime_detect.py /path/to/video.mp4
python 3_realtime_detect.py rtsp://camera-address/stream

# Analyze a recorded video
python 4_test_video.py test_video.mp4

# Evaluate available BiGRU models
python 5_evaluate_test.py

# Evaluate the CCTV benchmark (extract once, then evaluate)
python 6_benchmark.py extract
python 6_benchmark.py evaluate
```

## Project files

| File | Purpose |
|---|---|
| `app.py` | Streamlit monitoring, analysis, alert log, results, and settings |
| `hybrid.py` | Combines BiGRU, CLIP, and fire-detector results |
| `detector_core.py` | Video sources, feature extraction, model loading, and analysis |
| `emergency_clip.py` | CLIP scene recognition and category prompts |
| `alerts.py`, `alert_system.py` | Alert logging and notification channels |
| `build_manifest.py`, `feature_extraction.py` | Prepare manifests and frame features for training |
| `2b_train_bigru_multiclass.py` | Train the four-class BiGRU |
| `3_realtime_detect.py` | OpenCV live detection |
| `4_test_video.py`, `5_evaluate_test.py`, `6_benchmark.py` | Video analysis and evaluation |

## Data and model files

The training datasets and generated feature arrays are not included. Follow the project workflow to prepare a compatible dataset before training. The repository may include trained `.pth` model files; check GitHub's file-size limits before uploading them. Git LFS may be needed for large model files or video assets.

## Evaluation notes

Reported results are project-specific retrospective measurements, not guarantees of performance in deployment. The official UCF-Crime test features are not included, and the final hybrid thresholds were influenced by review of nominal held-out benchmark results. Those benchmark results should not be treated as an independent test estimate. Evaluate on new, untouched footage before drawing conclusions about generalization.

The model can miss events or raise false alarms, and its output is not proof that a scene is safe or dangerous. This is a research prototype, not a replacement for trained human operators or emergency services. The NodeMCU integration sends a local prototype request and is not connected to emergency services.

## Privacy and responsible use

Use only footage you are authorized to process. Protect recordings, snapshots, alert logs, and email credentials; apply appropriate access controls and retention limits. Verify every candidate event with a human reviewer.
