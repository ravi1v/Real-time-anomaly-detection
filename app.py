# ================================================
# app.py - Public Safety Surveillance System (web app)
#
#   Live Monitor   : webcam / video file / screen / IP camera, real-time alerts
#   Analyse Video  : upload a clip, get a timeline of scores + detected events
#   Alert Log      : every alert with snapshot; mark REAL / FALSE
#   Model Results  : evaluation tables and figures for the report
#   Settings       : e-mail, NodeMCU, thresholds, fire detector
#
# Run:   streamlit run app.py
# ================================================

import os
import time

import altair as alt
import cv2
import pandas as pd
import streamlit as st

import config
from alerts import AlertDispatcher, LOG_HEADER
from detector_core import (MODEL_PATHS, SEQUENCE_LEN, FeatureExtractor, analyse_video,
                           draw_overlay, is_file_source, load_bigru, open_source)
from hybrid import HybridDetector

BASE = config.BASE_PATH
UPLOAD_DIR = os.path.join(BASE, "uploads")

# categorical slots in fixed order (dataviz reference palette)
CLASS_COLORS = {"Normal": "#2a78d6", "Fire": "#eb6834", "RoadAccidents": "#1baf7a", "Anomaly": "#eda100"}
EVENT_ICON = {"Fire": "🔥", "Explosion": "💥", "RoadAccidents": "🚗", "Anomaly": "⚠️",
              "Fight": "🥊", "Weapon": "🔫", "MedicalEmergency": "🚑", "Stampede": "🏃",
              "Flood": "🌊", "Vandalism": "🔨", "Collapse": "🏚️"}

st.set_page_config(page_title="Public Safety Surveillance", page_icon="🚨", layout="wide")
ss = st.session_state
ss.setdefault("settings", config.load_settings())
S = ss.settings


# ================================================
# CACHED MODELS (loaded once per server)
# ================================================
@st.cache_resource(show_spinner="Loading MobileNetV2...")
def get_extractor():
    return FeatureExtractor()


@st.cache_resource(show_spinner="Loading BiGRU...")
def get_model(name):
    return load_bigru(MODEL_PATHS[name])


@st.cache_resource(show_spinner="Loading CLIP scene recogniser (first time downloads ~600 MB)...")
def get_clip():
    from emergency_clip import SceneClassifier
    return SceneClassifier()


def new_engine():
    return HybridDetector(params=config.detector_params(S), load_models=False,
                          extractor=get_extractor(), model=get_model(S["model"]),
                          clip=get_clip() if S["clip_enabled"] else None)


def video_picker(key):
    """Choose a video already in the project folder / uploads, or upload one."""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    up = st.file_uploader("Upload a video", type=["mp4", "avi", "mov", "mkv"], key=f"up_{key}")
    if up is not None:
        path = os.path.join(UPLOAD_DIR, up.name)
        if not os.path.exists(path) or os.path.getsize(path) != up.size:
            with open(path, "wb") as f:
                f.write(up.getbuffer())
    files = [f for f in os.listdir(BASE) if f.lower().endswith((".mp4", ".avi", ".mov", ".mkv"))]
    files += [os.path.join("uploads", f) for f in sorted(os.listdir(UPLOAD_DIR))]
    if not files:
        return None
    default = files.index(os.path.join("uploads", up.name)) if up is not None else 0
    return os.path.join(BASE, st.selectbox("Video", files, index=default, key=f"pick_{key}"))


# ================================================
# PAGE: LIVE MONITOR
# ================================================
def stop_live():
    ss.running = False
    if ss.get("cap") is not None:
        ss.cap.release()
        ss.cap = None


def page_live():
    st.header("Live monitor")
    st.caption(f"BiGRU **{S['model']}** + scene recogniser "
               f"{'**on**' if S['clip_enabled'] else '**off**'} + fire detector · 3 checks per second")
    ss.setdefault("running", False)
    ss.setdefault("live_events", [])
    ss.setdefault("live_status", [])

    kind = st.radio("Source", ["Video file", "Webcam", "Screen (left half)", "IP camera URL"],
                    horizontal=True, disabled=ss.running)
    if kind == "Video file":
        source = video_picker("live")
    elif kind == "Webcam":
        source = str(st.number_input("Camera index", 0, 5, 0, disabled=ss.running))
    elif kind == "Screen (left half)":
        source = "screen"
        st.info("Play the video on the LEFT half of the screen and keep this browser on the right half.")
    else:
        source = st.text_input("RTSP / HTTP URL", "rtsp://user:pass@192.168.0.10:554/stream")

    b = st.columns([1, 1, 1, 1, 1, 3])
    if b[0].button("▶ Start", type="primary", disabled=ss.running or not source):
        ss.cap = open_source(source)
        if not ss.cap.isOpened():
            st.error(f"Cannot open source: {source}")
            ss.cap = None
        else:
            ss.engine = new_engine()
            ss.dispatcher = AlertDispatcher(S, source=os.path.basename(str(source)) or source,
                                            on_status=ss.live_status.append)
            ss.source, ss.frame_idx, ss.t0 = source, 0, time.time()
            ss.fps = ss.cap.get(cv2.CAP_PROP_FPS) or 25.0
            ss.live_events, ss.running, ss.last_frame = [], True, None
    if b[1].button("■ Stop", disabled=not ss.running):
        stop_live()
    # manual test alerts (also work while running - the loop resumes afterwards)
    for col, (label, ev) in zip(b[2:5], [("Test anomaly", "Anomaly"), ("Test fire", "Fire"),
                                         ("Test accident", "RoadAccidents")]):
        if col.button(label):
            d = ss.get("dispatcher") or AlertDispatcher(S, "manual test", ss.live_status.append)
            d.alert(ev, f"Manual test alert ({label})", ss.get("last_frame"), force=True)
            ss.live_events.insert(0, (time.strftime("%H:%M:%S"), ev, "Manual test alert"))

    left, right = st.columns([3, 1.3])
    frame_ph = left.empty()
    with right:
        status_ph, probs_ph = st.empty(), st.empty()
        st.markdown("**Alerts this session**")
        events_ph = st.empty()
        with st.expander("Channel status"):
            chan_ph = st.empty()

    def render_side(state, names):
        with status_ph.container():
            c1, c2 = st.columns(2)
            if state["fire"]:
                label = "🔥 FIRE"
            elif state["anomaly"]:
                label = f"{EVENT_ICON.get(state['event'], '⚠️')} {state['event']}"
            elif state["buffer"] < SEQUENCE_LEN:
                label = f"Warming up {state['buffer']}/{SEQUENCE_LEN}"
            elif state["hits"]:
                label = f"Checking {state['hits']}/{S['confirm_hits']}"
            else:
                label = "✅ Normal"
            c1.metric("Status", label)
            c2.metric("Abnormal score", f"{state['score']:.2f}")
        if state["probs"] is not None or state.get("clip"):
            with probs_ph.container():
                if state.get("clip"):
                    st.caption("Scene recogniser (top 3)")
                    for n, p in sorted(state["clip"].items(), key=lambda kv: -kv[1])[:3]:
                        st.progress(min(float(p), 1.0), text=f"{EVENT_ICON.get(n, '')} {n}: {p:.2f}")
                if state["probs"] is not None:
                    st.caption("BiGRU")
                    for n, p in zip(names, state["probs"]):
                        st.progress(float(p), text=f"{n}: {p:.2f}")
        events_ph.markdown("\n".join(f"- `{t}` {EVENT_ICON.get(e, '⚠️')} **{e}** - {d}"
                                     for t, e, d in ss.live_events[:8]) or "_none yet_")
        chan_ph.text("\n".join(ss.live_status[-10:]) or "-")

    if not ss.running:
        if ss.get("last_frame") is not None:
            frame_ph.image(ss.last_frame, channels="BGR", width="stretch",
                           caption="Last frame (stopped)")
        else:
            frame_ph.info("Choose a source and press Start.")
        render_side(ss.engine.state if ss.get("engine") else
                    {"fire": False, "anomaly": False, "buffer": 0, "hits": 0, "score": 0.0,
                     "probs": None, "event": "Normal"}, [])
        return

    # ---------- detection loop (a button click reruns the script and ends it) ----------
    engine, disp = ss.engine, ss.dispatcher
    disp.s = S
    from_file = is_file_source(ss.source)
    wall0 = time.time() - ss.frame_idx / ss.fps if from_file else None
    last_draw, failures = 0.0, 0
    while ss.running:
        ok, frame = ss.cap.read()
        if not ok:
            if from_file:
                st.success("Video finished.")
                stop_live()
                break
            failures += 1
            if failures > 50:
                st.error("Camera disconnected.")
                stop_live()
                break
            time.sleep(0.1)
            continue
        failures = 0
        if from_file:   # use video time, played back at real speed
            t = ss.frame_idx / ss.fps
            ahead = wall0 + t - time.time()
            if ahead > 0:
                time.sleep(ahead)
        else:
            t = time.time() - ss.t0
        ss.frame_idx += 1

        state, events = engine.process(frame, t)
        for ev, detail in events:
            if disp.alert(ev, detail, draw_overlay(frame, state, engine.confirm_hits)):
                ss.live_events.insert(0, (time.strftime("%H:%M:%S"), ev, detail))
        ss.last_frame = frame

        if time.time() - last_draw > 0.1:   # refresh UI ~10x per second
            last_draw = time.time()
            shown = draw_overlay(frame, state, engine.confirm_hits)
            h, w = shown.shape[:2]
            if w > 960:
                shown = cv2.resize(shown, (960, int(h * 960 / w)))
            frame_ph.image(shown, channels="BGR", width="stretch")
            render_side(state, engine.class_names)


# ================================================
# PAGE: ANALYSE VIDEO
# ================================================
def page_analyse():
    st.header("Analyse a video")
    st.caption("Runs the full pipeline (MobileNetV2 → BiGRU + fire detector) over a recorded clip "
               "(BiGRU + CLIP scene recogniser + fire detector) and shows when each event happens.")
    path = video_picker("analyse")
    c1, c2 = st.columns([1, 3])
    send = c2.checkbox("Also send alerts (e-mail / buzzer / popup) for detected events", value=False)
    if c1.button("Analyse", type="primary", disabled=path is None):
        bar = st.progress(0.0, text="Analysing...")
        engine = new_engine()
        t0 = time.time()
        timeline, events, snaps, info = analyse_video(
            path, engine, progress=lambda p: bar.progress(p, text=f"Analysing... {p*100:.0f}%"))
        bar.empty()
        info["runtime_s"] = round(time.time() - t0, 1)
        ss.analysis = {"path": path, "timeline": pd.DataFrame(timeline), "events": events,
                       "snaps": snaps, "info": info, "names": engine.class_names}
        if send:
            disp = AlertDispatcher(S, source=os.path.basename(path), on_status=lambda m: None)
            for i, e in enumerate(events):
                disp.alert(e["event"], f"[{os.path.basename(path)} @ {e['time_s']}s] {e['detail']}",
                           snaps.get(i), force=True)
            st.toast(f"Sent {len(events)} alert(s)")

    a = ss.get("analysis")
    if not a:
        return
    tl, info = a["timeline"], a["info"]
    st.subheader(os.path.basename(a["path"]))
    m = st.columns(4)
    m[0].metric("Duration", f"{info['duration_s']} s")
    m[1].metric("BiGRU checks", len(tl))
    m[2].metric("Events detected", len(a["events"]))
    m[3].metric("Processing time", f"{info['runtime_s']} s")
    if tl.empty:
        st.warning(f"Video is shorter than {SEQUENCE_LEN / 3:.0f} s - not enough frames for one check.")
        return

    # abnormal score over time + threshold
    base = alt.Chart(tl).encode(x=alt.X("time_s:Q", title="Time (s)"))
    line = base.mark_line(strokeWidth=2, color=CLASS_COLORS["Normal"]).encode(
        y=alt.Y("abnormal_score:Q", title="Abnormal score (1 − P(Normal))", scale=alt.Scale(domain=[0, 1])))
    hover = alt.selection_point(fields=["time_s"], nearest=True, on="pointerover", empty=False)
    points = base.mark_point(size=80, filled=True, color=CLASS_COLORS["Normal"]).encode(
        y="abnormal_score:Q", opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("time_s:Q", title="Time (s)"),
                 alt.Tooltip("abnormal_score:Q", title="Score", format=".3f"),
                 alt.Tooltip("predicted:N", title="Prediction"),
                 alt.Tooltip("confirmed:N", title="Confirmed")]).add_params(hover)
    rule = alt.Chart(pd.DataFrame({"y": [S["threshold"]]})).mark_rule(
        strokeDash=[4, 4], color="gray").encode(y="y:Q")
    layers = [line, points, rule]
    if a["events"]:
        ev = pd.DataFrame(a["events"])
        layers.append(alt.Chart(ev).mark_rule(color="#d03b3b", strokeWidth=1.5).encode(
            x="time_s:Q", tooltip=["time_s", "event", "detail"]))
    st.markdown("**Abnormal score over time** · dashed = threshold · red lines = alerts")
    st.altair_chart(alt.layer(*layers).properties(height=260), width="stretch")

    # class probabilities (4-class models)
    pcols = [f"p_{n}" for n in a["names"] if f"p_{n}" in tl]
    if len(pcols) > 2:
        long = tl.melt("time_s", pcols, "class", "probability")
        long["class"] = long["class"].str[2:]
        names = [n for n in a["names"]]
        prob = alt.Chart(long).mark_line(strokeWidth=2).encode(
            x=alt.X("time_s:Q", title="Time (s)"),
            y=alt.Y("probability:Q", title="Probability"),
            color=alt.Color("class:N", sort=names, title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=names, range=[CLASS_COLORS[n] for n in names])),
            tooltip=["time_s", "class", alt.Tooltip("probability:Q", format=".3f")])
        st.markdown("**Class probabilities**")
        st.altair_chart(prob.properties(height=220), width="stretch")

    scene = [c for c in tl.columns if c.startswith("c_") and c != "c_Normal" and tl[c].max() >= 0.3]
    scene = sorted(scene, key=lambda c: -tl[c].max())[:4]       # strongest 4 emergency types
    if scene:
        long = tl.melt("time_s", scene, "type", "score")
        long["type"] = long["type"].str[2:]
        order = [c[2:] for c in scene]
        chart = alt.Chart(long).mark_line(strokeWidth=2).encode(
            x=alt.X("time_s:Q", title="Time (s)"),
            y=alt.Y("score:Q", title="Scene score", scale=alt.Scale(domain=[0, 1])),
            color=alt.Color("type:N", sort=order, title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=order, range=list(CLASS_COLORS.values())[:len(order)])),
            tooltip=["time_s", "type", alt.Tooltip("score:Q", format=".2f")])
        st.markdown("**Scene recogniser (CLIP)** · strongest emergency types in this clip")
        st.altair_chart(chart.properties(height=220), width="stretch")

    st.markdown("**Detected events**")
    if not a["events"]:
        st.success("No events detected - the clip looks normal.")
    for i, e in enumerate(a["events"]):
        with st.expander(f"{EVENT_ICON.get(e['event'], '⚠️')} {e['time_s']} s - {e['event']}", expanded=i < 3):
            c1, c2 = st.columns([2, 3])
            if i in a["snaps"]:
                c1.image(a["snaps"][i], channels="BGR", width="stretch")
            c2.write(e["detail"])
    st.download_button("Download timeline (CSV)", tl.to_csv(index=False),
                       file_name=os.path.splitext(os.path.basename(a["path"]))[0] + "_timeline.csv")


# ================================================
# PAGE: ALERT LOG
# ================================================
def page_log():
    st.header("Alert log")
    if not os.path.exists(config.ALERT_LOG):
        st.info("No alerts yet.")
        return
    df = pd.read_csv(config.ALERT_LOG, dtype=str).fillna("")
    for c in LOG_HEADER:
        if c not in df:
            df[c] = ""
    df = df[LOG_HEADER]

    real, false = (df["verified"] == "REAL").sum(), (df["verified"] == "FALSE").sum()
    m = st.columns(4)
    m[0].metric("Total alerts", len(df))
    m[1].metric("Verified real", int(real))
    m[2].metric("False alarms", int(false))
    m[3].metric("Precision (verified)", f"{100 * real / (real + false):.0f}%" if real + false else "-")

    st.caption("Set **verified** to REAL or FALSE after checking each alert, then save. "
               "This gives the real-world precision of the system for your report.")
    edited = st.data_editor(
        df, width="stretch", hide_index=True, num_rows="dynamic",
        column_config={"verified": st.column_config.SelectboxColumn(options=["", "REAL", "FALSE"]),
                       "detail": st.column_config.TextColumn(width="large")},
        disabled=["timestamp", "event", "detail", "source", "snapshot"])
    if st.button("Save changes", type="primary"):
        edited.to_csv(config.ALERT_LOG, index=False)
        st.success("Saved.")

    snaps = df[df["snapshot"] != ""]
    if len(snaps):
        st.subheader("Snapshots")
        cols = st.columns(3)
        for i, (_, r) in enumerate(snaps.iloc[::-1].head(9).iterrows()):
            p = os.path.join(BASE, r["snapshot"])
            if os.path.exists(p):
                cols[i % 3].image(p, caption=f"{r['timestamp']} · {r['event']}", width="stretch")


# ================================================
# PAGE: MODEL RESULTS
# ================================================
def page_results():
    st.header("Model results")
    st.markdown(
        "**Three detectors run together on every camera (3 checks per second):**\n"
        "1. **BiGRU** - MobileNetV2 features → 30-frame window (10 s) → 2-layer bidirectional GRU, "
        "trained on UCF-Crime: Normal · Fire · RoadAccidents · **Anomaly** - abnormal / criminal "
        "activity: abuse, arrest, assault, burglary, fighting, robbery, shooting, shoplifting, "
        "stealing, vandalism.\n"
        "2. **Scene recogniser** - CLIP ViT-B/32 (LAION-2B), zero-shot: names the emergency - fire, "
        "explosion, road accident, fight, weapon, medical emergency, stampede, flood, vandalism, collapse.\n"
        "3. **Fire detector** - flame colour + flicker on every frame, confirmed by the scene recogniser.")

    bench = os.path.join(BASE, "youtube_tests", "benchmark", "benchmark_summary.csv")
    if os.path.exists(bench):
        st.subheader("Real-world test: 45 YouTube CCTV videos")
        st.caption("33 incidents in 10 emergency types + 12 normal videos (shops, office, traffic, parking). "
                   "Thresholds were chosen on the *tune* half only; the *heldout* half was never used for tuning.")
        b = pd.read_csv(bench)
        new_all = b[(b.videos == "all") & b.system.str.startswith("New")].iloc[0]
        old_all = b[(b.videos == "all") & b.system.str.startswith("Old")].iloc[0]
        m = st.columns(3)
        m[0].metric("Incidents detected", new_all["incidents detected"],
                    f"{new_all['detection %'] - old_all['detection %']:+.0f} pts vs old system")
        m[1].metric("Correct emergency type", new_all["correct type"],
                    f"{new_all['correct type %'] - old_all['correct type %']:+.0f} pts vs old system")
        m[2].metric("Normal videos with a false alarm", new_all["normal videos with false alarm"],
                    f"{new_all['false alarm %'] - old_all['false alarm %']:+.0f} pts vs old system",
                    delta_color="inverse")
        st.dataframe(b.iloc[:, :5], hide_index=True, width="stretch")
        cat = os.path.join(BASE, "youtube_tests", "benchmark", "benchmark_by_category.csv")
        if os.path.exists(cat):
            st.markdown("**Per emergency type (new system)**")
            st.dataframe(pd.read_csv(cat), hide_index=True, width="stretch")

    act = os.path.join(BASE, "anomaly_by_activity.csv")
    if os.path.exists(act):
        st.subheader("Anomaly activity detection (UCF-Crime, 318 held-out videos)")
        st.caption("Each held-out video replayed with the live alert rule (BiGRU, 7 of the last 10 checks "
                   "abnormal). *Detection %* = videos that raised an alert; *Time flagged %* = share of the "
                   "video's checks scored abnormal. The last row is the false-alarm rate on normal videos.")
        a = pd.read_csv(act)
        crimes = a[~a.Activity.str.startswith("Normal")]
        normal = a[a.Activity.str.startswith("Normal")]
        m = st.columns(3)
        m[0].metric("Anomaly videos detected",
                    f"{int(crimes.Alerted.sum())}/{int(crimes.Videos.sum())}",
                    f"{100 * crimes.Alerted.sum() / crimes.Videos.sum():.0f}%", delta_color="off")
        m[1].metric("Activity types at ≥ 90%", f"{int((crimes['Detection %'] >= 90).sum())}/{len(crimes)}")
        if len(normal):
            m[2].metric("Normal videos with an alert (BiGRU alone)",
                        f"{int(normal.Alerted.iloc[0])}/{int(normal.Videos.iloc[0])}",
                        f"{normal['Detection %'].iloc[0]:.0f}%", delta_color="off")
        st.dataframe(a, hide_index=True, width="stretch",
                     column_config={"Detection %": st.column_config.ProgressColumn(
                         min_value=0, max_value=100, format="%d%%")})

    st.subheader("BiGRU on UCF-Crime (318 held-out videos)")
    p = os.path.join(BASE, "test_results_summary.csv")
    if os.path.exists(p):
        res = pd.read_csv(p)
        final = res.iloc[-1]
        m = st.columns(5)
        m[0].metric("Accuracy (Normal vs Abnormal)", f"{final['Accuracy (N vs A) %']}%")
        m[1].metric("Recall (incidents caught)", f"{final['Recall %']}%")
        m[2].metric("False alarm rate", f"{final['False alarm %']}%")
        m[3].metric("Clip ROC-AUC", f"{final['Clip AUC']:.3f}")
        m[4].metric("Video ROC-AUC", f"{final['Video AUC']:.3f}")
        st.dataframe(res, hide_index=True, width="stretch")

    figs = [("Test ROC curves", "test_roc_comparison.png"),
            ("Test confusion (final)", "test_confusion_bigru_4class.png"),
            ("Test confusion (v1)", "test_confusion_bigru_4class_v1.png"),
            ("Training curves (final)", "training_graphs_4class.png"),
            ("Training curves (v1)", "training_graphs_4class_V1.png"),
            ("Validation confusion", "confusion_matrix_4class.png"),
            ("Validation ROC", "roc_curve_4class.png")]
    figs = [(t, f) for t, f in figs if os.path.exists(os.path.join(BASE, f))]
    for tab, (_, f) in zip(st.tabs([t for t, _ in figs]), figs):
        tab.image(os.path.join(BASE, f), width="stretch")


# ================================================
# PAGE: SETTINGS
# ================================================
def page_settings():
    st.header("Settings")
    with st.form("settings"):
        st.subheader("Location & alert channels")
        loc = st.text_input("Camera location (written in alerts)", S["camera_location"])
        c = st.columns(3)
        email_on = c[0].toggle("E-mail", S["email_enabled"])
        hw_on = c[1].toggle("NodeMCU buzzer", S["hardware_enabled"])
        popup_on = c[2].toggle("Desktop popup", S["popup_enabled"])
        c = st.columns(3)
        sender = c[0].text_input("Sender Gmail", S["sender_email"])
        pwd = c[1].text_input("Gmail App Password", S["sender_password"], type="password")
        esp = c[2].text_input("NodeMCU IP", S["esp_ip"])
        rec = st.text_area("Recipients (one e-mail per line)", "\n".join(S["recipients"]))

        st.subheader("Detection")
        c = st.columns(3)
        model = c[0].selectbox("Model", list(MODEL_PATHS), list(MODEL_PATHS).index(S["model"]))
        thr = c[1].slider("Abnormal threshold", 0.5, 0.99, float(S["threshold"]), 0.01)
        cool = c[2].number_input("Cooldown per event type (s)", 5, 600, int(S["cooldown_s"]))
        c = st.columns(3)
        win = c[0].number_input("Confirmation window (checks)", 1, 30, int(S["confirm_window"]))
        hits = c[1].number_input("Abnormal checks needed", 1, 30, int(S["confirm_hits"]))

        st.subheader("Scene recogniser (CLIP)")
        st.caption("Names the emergency: fire, explosion, road accident, fight, weapon, medical "
                   "emergency, stampede, flood, vandalism, collapse.")
        c = st.columns(3)
        clip_on = c[0].toggle("Enabled", S["clip_enabled"], key="clip_on")
        clip_thr = c[1].slider("Scene score needed to alert", 0.2, 0.95, float(S["clip_threshold"]), 0.01)

        st.subheader("Fire detector")
        c = st.columns(4)
        fire_on = c[0].toggle("Enabled", S["fire_enabled"], key="fire_on")
        fpr = c[1].number_input("Min fire area (fraction)", 0.001, 0.5, float(S["fire_pixel_ratio"]),
                                0.005, format="%.3f")
        ffr = c[2].number_input("Consecutive frames", 1, 100, int(S["fire_frames_needed"]))
        ffl = c[3].number_input("Min flicker", 0.0, 1.0, float(S["fire_flicker_min"]), 0.01)

        if st.form_submit_button("Save settings", type="primary"):
            S.update(camera_location=loc, email_enabled=email_on, hardware_enabled=hw_on,
                     popup_enabled=popup_on, sender_email=sender.strip(), sender_password=pwd,
                     esp_ip=esp.strip(), model=model, threshold=thr, cooldown_s=int(cool),
                     confirm_window=int(win), confirm_hits=int(min(hits, win)),
                     recipients=[r.strip() for r in rec.splitlines() if "@" in r],
                     clip_enabled=clip_on, clip_threshold=clip_thr, fire_enabled=fire_on, fire_pixel_ratio=fpr, fire_frames_needed=int(ffr),
                     fire_flicker_min=ffl)
            config.save_settings(S)
            st.success("Saved. New settings apply the next time you press Start / Analyse.")

    st.subheader("Test the channels")
    out = []
    d = AlertDispatcher(S, source="settings test", on_status=out.append)
    c = st.columns(3)
    if c[0].button("Send test e-mail"):
        with st.spinner("Sending..."):
            d.send_email("✅ Test - Surveillance alert e-mail", "This is a test of the alert e-mail.", None)
    if c[1].button("Test NodeMCU buzzer"):
        d.send_hardware("Anomaly")
    if c[2].button("Test desktop popup"):
        d.show_popup("Test", "This is a test notification.")
    for line in out:
        st.write(line)


# ================================================
# PAGE: OVERVIEW (3D hero)
# ================================================
DETECTS = [  # icon, name, description, severity
    ("⚠️", "Anomaly activity", "Abuse, assault, burglary, robbery, stealing, shoplifting, arrest - learned from UCF-Crime.", "high"),
    ("🥊", "Fight", "People fighting, punching or beating someone.", "high"),
    ("🔫", "Weapon", "Gun or knife pointed at people - armed robbery or attack.", "crit"),
    ("🔨", "Vandalism", "Smashing cars, windows or property.", "med"),
    ("🔥", "Fire", "Flames or thick smoke - colour/flicker + scene check.", "crit"),
    ("💥", "Explosion", "Blast, gas cylinder or vehicle explosion.", "crit"),
    ("🚗", "Road accident", "Vehicle crash, bike hit, person down on the road.", "crit"),
    ("🚑", "Medical emergency", "Person collapsing, fainting or lying unconscious.", "crit"),
    ("🏃", "Stampede", "Crowd crush or a crowd surging through an entrance.", "crit"),
    ("🌊", "Flood", "Water rushing into the area.", "high"),
    ("🏚️", "Collapse", "Building or structure collapsing.", "crit"),
]


def go(page):
    ss.nav = page


def page_overview():
    import streamlit.components.v1 as components
    from studio_ui import hero_html
    stats = []
    b = os.path.join(BASE, "youtube_tests", "benchmark", "benchmark_summary.csv")
    if os.path.exists(b):
        r = pd.read_csv(b)
        r = r[(r.videos == "all") & r.system.str.startswith("New")].iloc[0]
        stats = [(f"{r['detection %']:.0f}%", "incidents detected"),
                 (f"{r['correct type %']:.0f}%", "correct type"),
                 (f"{r['false alarm %']:.0f}%", "false alarms")]
    stats.append(("11", "event types"))
    components.html(hero_html(stats), height=520)

    c = st.columns([1.25, 1.15, 1, 2.6])
    c[0].button("🎥 Start live monitor", type="primary", on_click=go, args=("🎥 Live monitor",),
                width="stretch")
    c[1].button("🔍 Analyse a video", on_click=go, args=("🔍 Analyse video",), width="stretch")
    c[2].button("📊 See results", on_click=go, args=("📊 Model results",), width="stretch")

    tag = {"crit": ("crit", "CRITICAL"), "high": ("high", "HIGH"), "med": ("", "MEDIUM")}
    cards = "".join(
        f'<div class="sx-card"><div class="sx-ico">{i}</div><div class="sx-title">{n}</div>'
        f'<div class="sx-text">{d}</div><span class="sx-tag {tag[s][0]}">{tag[s][1]}</span></div>'
        for i, n, d, s in DETECTS)
    st.markdown(f'<div class="sx-section">What it detects</div><div class="sx-grid">{cards}</div>',
                unsafe_allow_html=True)

    steps = [
        ("01", "📹", "Camera", "Webcam, IP camera (RTSP), video file or screen - sampled 3 times per second."),
        ("02", "🧠", "BiGRU", "MobileNetV2 features over a 10-second window: is the activity abnormal?"),
        ("03", "👁️", "Scene recogniser", "CLIP names the emergency - fire, fight, weapon, accident, collapse..."),
        ("04", "🔥", "Fire detector", "Flame colour + flicker on every frame, confirmed by the scene recogniser."),
        ("05", "🚨", "Alerts", "E-mail with snapshot, NodeMCU buzzer, desktop popup and alert log."),
    ]
    flow = "".join(
        f'<div class="sx-card"><div class="sx-step">Step {n}</div><div class="sx-ico" style="margin-top:8px">{i}</div>'
        f'<div class="sx-title">{t}</div><div class="sx-text">{d}</div></div>' for n, i, t, d in steps)
    st.markdown(f'<div class="sx-section">How it works</div><div class="sx-grid steps">{flow}</div>',
                unsafe_allow_html=True)


# ================================================
# NAVIGATION
# ================================================
PAGES = {"🏠 Overview": page_overview, "🎥 Live monitor": page_live, "🔍 Analyse video": page_analyse,
         "🚨 Alert log": page_log, "📊 Model results": page_results, "⚙️ Settings": page_settings}

from studio_ui import STUDIO_CSS   # noqa: E402  (studio look on every page)
st.markdown(STUDIO_CSS, unsafe_allow_html=True)

with st.sidebar:
    st.title("🚨 Public Safety Surveillance")
    st.caption("Real-time anomaly, fire, accident & emergency detection · BiGRU + CLIP")
    choice = st.radio("Page", list(PAGES), label_visibility="collapsed", key="nav")
    if choice != "🎥 Live monitor" and ss.get("running"):
        stop_live()
    st.divider()
    st.caption(f"Model: {S['model']}  \nLocation: {S['camera_location']}")

PAGES[choice]()
