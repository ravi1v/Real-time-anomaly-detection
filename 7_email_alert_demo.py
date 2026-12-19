# ================================================
# Script 7 - E-mail alert demo: one real alert e-mail per emergency type
#
# Runs one benchmark video per alert type through the full detector
# (BiGRU + CLIP + fire detector). The first time the detector raises that type,
# the alert e-mail (with the detection snapshot) is sent and logged.
# Subjects are marked [TEST VIDEO] so they are not mistaken for live alerts.
#
# Run:   python 7_email_alert_demo.py
# ================================================

import os
import time

from alerts import AlertDispatcher, build_alert_text, log_alert
from config import load_settings, detector_params
from detector_core import analyse_video
from hybrid import HybridDetector

BENCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "youtube_tests", "benchmark")

# alert type -> test video (from youtube_tests/benchmark/labels.csv)
DEMO = [
    ("Fire",             "Vhc1KUuCRmM", "OC garage fire caught on camera"),
    ("Explosion",        "F3nNn_GoD8k", "Electric SUVs catch fire at Fort Worth dealership"),
    ("RoadAccidents",    "1fXmdxUzS54", "Bike hits car accident - Tirupati Traffic Police"),
    ("Fight",            "pghj5IUpbgM", "Real street fight caught on camera"),
    ("Weapon",           "Oc9ylarxGMw", "Gas station armed robbery"),
    ("MedicalEmergency", "5XxaSa14beI", "Caretaker slips, caught on CCTV"),
    ("Stampede",         "cvcdR_ykW5I", "Bandra Terminus stampede CCTV"),
    ("Flood",            "lMU-gofubNM", "Flash flood smashes through hospital doors"),
    ("Vandalism",        "zV0wMxb7ht8", "Teens vandalism caught on camera"),
    ("Collapse",         "_vEgatEhun4", "Indore building collapse CCTV"),
    ("Anomaly",          "azLV9Ob7VKY", "Vandals destroy a car (generic BiGRU anomaly)"),
]


def main():
    s = load_settings()
    disp = AlertDispatcher(s, source="email demo")
    det = HybridDetector(params=detector_params(s), model_name=s["model"])
    results = []
    for event, vid, title in DEMO:
        path = os.path.join(BENCH, f"{vid}.mp4")
        t0 = time.time()
        _, events, snaps, _ = analyse_video(path, det)
        hit = next((i for i, e in enumerate(events) if e["event"] == event), None)
        if hit is None:
            print(f"[{event}] NOT detected in {vid} - no e-mail. Alerts were: "
                  f"{[e['event'] for e in events]}")
            results.append((event, vid, "not detected", ""))
            continue
        e = events[hit]
        detail = f"[TEST VIDEO: {title} @ {e['time_s']:.0f} s] {e['detail']}"
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        subject, body, _ = build_alert_text(event, timestamp, detail, s["camera_location"])
        subject = "[TEST VIDEO] " + subject
        log_alert(timestamp, event, detail, f"test video {vid}")
        sent = []
        disp.on_status = sent.append
        disp.send_email(subject, body, snaps.get(hit))           # synchronous - waits for Gmail
        ok = any(m.startswith("[EMAIL] sent") for m in sent)
        print(f"[{event}] detected at {e['time_s']:.0f} s in {vid} ({time.time()-t0:.0f} s) -> "
              f"{'e-mail SENT' if ok else 'e-mail FAILED: ' + '; '.join(sent)}", flush=True)
        results.append((event, vid, f"{e['time_s']:.0f} s", "sent" if ok else "failed"))

    print("\nSUMMARY")
    for event, vid, when, mail in results:
        print(f"  {event:<17} {vid:<12} detected {when:<14} e-mail {mail}")


if __name__ == "__main__":
    main()
