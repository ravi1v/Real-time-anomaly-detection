# ================================================
# Script 3 - Real-Time Anomaly + Fire + Accident Detection (OpenCV window)
# MobileNetV2 + BiGRU (4-class) + CLIP scene recogniser + Fire Detector + All Alerts
#
# Same engine as the web app (detector_core.py), without the browser.
# Settings (e-mail, NodeMCU IP, thresholds) come from settings.json -
# edit them in the app's Settings page or in the file.
#
# Run:   python 3_realtime_detect.py                 (source below)
#        python 3_realtime_detect.py test_video.mp4  (or 0, screen, rtsp://...)
# ================================================

import sys
import time

import cv2

from alerts import AlertDispatcher
from config import ALERT_LOG, detector_params, load_settings
from detector_core import ScreenCapture, draw_overlay, is_file_source, open_source
from hybrid import HybridDetector

# Camera options:
#   "0"                     -> laptop webcam
#   r"D:\...\video.mp4"     -> a video file
#   "screen"                -> reads the LEFT HALF of your screen
#                              (play a YouTube video there, detection window opens on the right)
#   "rtsp://..."            -> IP camera
CAMERA_SOURCE = "screen"


def main(source):
    s = load_settings()
    print("=" * 60)
    print("Real-Time Anomaly + Fire Detection System")
    print("MobileNetV2 + BiGRU + Fire Detector")
    print("=" * 60)
    print(f"Loading models ({s['model']})...")
    engine = HybridDetector(params=detector_params(s), model_name=s["model"])
    print(f"  Classes: {', '.join(engine.class_names)}")
    alerts = AlertDispatcher(s, source=source)

    cap = open_source(source)
    if not cap.isOpened():
        print(f"ERROR: Cannot open source: {source}")
        return
    from_file = is_file_source(source)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    print(f"Source opened: {source}")

    window = "Anomaly Detection System"
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    if isinstance(cap, ScreenCapture):
        # keep the detection window on the right half so it isn't captured itself
        half = cap.screen_w // 2
        cv2.resizeWindow(window, half - 20, int((half - 20) * 0.6))
        cv2.moveWindow(window, half + 10, 40)
        print("Screen mode: play the video on the LEFT half of your screen.")
    print("\nControls:  Q quit | SPACE test anomaly | F test fire | A test accident\n")

    t0, idx = time.time(), 0
    while True:
        ok, frame = cap.read()
        if not ok:
            if from_file:
                print("Video finished.")
                break
            print("Camera disconnected - reopening...")
            cap.release()
            time.sleep(1)
            cap = open_source(source)
            engine.reset()
            continue

        if from_file:   # video time, played at real speed
            t = idx / fps
            ahead = t0 + t - time.time()
            if ahead > 0:
                time.sleep(ahead)
        else:
            t = time.time() - t0
        idx += 1

        state, events = engine.process(frame, t)
        shown = draw_overlay(frame, state, engine.confirm_hits)
        for event, detail in events:
            alerts.alert(event, detail, shown)
        cv2.imshow(window, shown)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break
        for k, ev in ((ord(" "), "Anomaly"), (ord("f"), "Fire"), (ord("a"), "RoadAccidents")):
            if key in (k, ord(chr(k).upper())):
                print(f"\nManual {ev} test alert")
                alerts.alert(ev, "Manual test alert (keyboard)", shown, force=True)

    cap.release()
    cv2.destroyAllWindows()
    print("\nSystem stopped.")
    print(f"Confirmed events this session : {engine.state['anomaly_count']}")
    print(f"Fire events this session      : {engine.state['fire_count']}")
    print(f"All alerts are logged in      : {ALERT_LOG}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else CAMERA_SOURCE)
