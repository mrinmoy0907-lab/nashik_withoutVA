"""Live video analytics connector: real video → people on the ground → P-03 density.

Drop a video (or an RTSP / HTTP stream address) into the video_feeds folder together with a small camera
file of the same name (`ramkund.mp4` + `ramkund.json`):

    {"name": "Ramkund east", "lon": 73.79205, "lat": 20.00721,
     "height_m": 8, "azimuth_deg": 210, "tilt_deg": 28, "hfov_deg": 70, "counting_range_m": 40}

Optional keys: "camera_id" (an existing twin camera whose simulated feed this video replaces – its surveyed
pose is used where the file leaves a value out), "video" (file name or rtsp://… / http://… address),
"interval_s" (seconds between analysed frames, default 2), "min_confidence" (default 0.35) and
"gcps" (≥ 6 surveyed points [{"px": [u, v], "ground": [lon, lat]}] for a P-09 homography instead of the
pinhole model from the camera pose).

Every interval the worker reads the current frame (files play in real time and loop), detects people
(YOLOX-S ONNX through OpenCV DNN, Apache-2.0, downloaded once into data/models; OpenCV HOG when the model
is not available), takes the foot point of each box, projects it to the ground with the camera's
homography, keeps the people inside the camera's monitored area and hands them to the same ingest code as
the VA webhook (ground_points). Density inside the view then follows where people actually stand.
"""
import glob
import json
import logging
import math
import os
import queue
import threading
import time
import urllib.request

import numpy as np
from shapely.geometry import Point, Polygon, mapping
from shapely.ops import unary_union

from ..config import BASE_DIR, DATA_DIR
from ..geo import from_gj, gj, sector, to_ll, to_xy
from . import calibration as calib

log = logging.getLogger("kdt.video")

VIDEO_DIR = os.environ.get("KDT_VIDEO_DIR", os.path.join(os.path.dirname(BASE_DIR), "video_feeds"))
MODEL_DIR = os.path.join(DATA_DIR, "models")
MODEL_PATH = os.path.join(MODEL_DIR, "yolox_s.onnx")
MODEL_URL = os.environ.get("KDT_VA_MODEL_URL", "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
                                               "object_detection_yolox/object_detection_yolox_2022nov.onnx")
DETECTOR = os.environ.get("KDT_VA_DETECTOR", "auto")          # auto | yolox | hog
VIDEO_EXT = (".mp4", ".avi", ".mov", ".mkv", ".m4v", ".mpg", ".mpeg", ".webm")

feeds = {}            # feed id -> status shown in the portal
_frames = {}          # camera id -> latest annotated JPEG
_results = queue.Queue()
_threads = {}
_stop = threading.Event()
_lock = threading.Lock()
_model = {"state": "not loaded", "net": None}


def detector_label():
    """What the portal shows about the detector (no file names or error text – those go to the server log)."""
    if _model["state"] == "ready" and DETECTOR != "hog":
        return "High-accuracy person detector"
    if _model["state"] in ("downloading", "not loaded"):
        return "Preparing the person detector"
    return "Standard person detector"


def available():
    try:
        import cv2  # noqa: F401
        return True
    except Exception:
        return False


# ------------------------------------------------------------------------------------------ detector
def _ensure_model():
    """Download the YOLOX-S model once (≈ 36 MB) in the background; HOG is used until it is ready."""
    import cv2
    if DETECTOR == "hog":
        _model["state"] = "HOG (configured)"
        return
    if not os.path.exists(MODEL_PATH):
        if os.environ.get("KDT_VA_DOWNLOAD", "on") == "off":
            _model["state"] = "missing"
            log.warning("YOLOX model not found at %s (download is off) – using OpenCV HOG", MODEL_PATH)
            return
        _model["state"] = "downloading"
        try:
            os.makedirs(MODEL_DIR, exist_ok=True)
            tmp = MODEL_PATH + ".part"
            urllib.request.urlretrieve(MODEL_URL, tmp)
            if os.path.getsize(tmp) < 5_000_000:
                raise ValueError("download too small – blocked by a proxy?")
            os.replace(tmp, MODEL_PATH)
        except Exception as e:
            _model["state"] = "download failed"
            log.warning("YOLOX download failed (%s) – using OpenCV HOG. Copy the model to %s to enable YOLOX.", e, MODEL_PATH)
            return
    try:
        _model["net"] = cv2.dnn.readNet(MODEL_PATH)
        _model["state"] = "ready"
    except Exception as e:
        _model["state"] = "load failed"
        log.warning("YOLOX model could not be loaded from %s: %s", MODEL_PATH, e)


class Detector:
    def __init__(self):
        import cv2
        self.cv2 = cv2
        self.hog = None
        if hasattr(cv2, "HOGDescriptor"):
            self.hog = cv2.HOGDescriptor()
            self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

    @property
    def name(self):
        return "YOLOX-S (ONNX)" if _model["net"] is not None and DETECTOR != "hog" else "OpenCV HOG" if self.hog is not None else "none"

    def detect(self, img, conf=0.35):
        if _model["net"] is not None and DETECTOR != "hog":
            return self._yolox(img, conf)
        if self.hog is not None:
            h, w = img.shape[:2]
            s = min(1.0, 960 / max(w, 1))
            small = self.cv2.resize(img, (int(w * s), int(h * s))) if s < 1 else img
            rects, weights = self.hog.detectMultiScale(small, winStride=(8, 8), padding=(8, 8), scale=1.05)
            out = [(np.array(r, float) / s, float(wt)) for r, wt in zip(rects, np.ravel(weights)) if wt > 0.3]
            return [b for b, _ in out], [c for _, c in out]
        return [], []

    def _yolox(self, img, conf, size=640):
        cv2 = self.cv2
        h, w = img.shape[:2]
        r = min(size / h, size / w)
        pad = np.full((size, size, 3), 114, np.uint8)
        pad[:int(h * r), :int(w * r)] = cv2.resize(img, (int(w * r), int(h * r)))
        with _lock:                                    # one network shared by all feeds
            _model["net"].setInput(cv2.dnn.blobFromImage(pad))
            out = _model["net"].forward().reshape(-1, 85)
        grids, strides = [], []
        for s in (8, 16, 32):
            n = size // s
            yv, xv = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
            grids.append(np.stack([xv, yv], 2).reshape(-1, 2))
            strides.append(np.full((n * n, 1), s))
        g, st = np.concatenate(grids), np.concatenate(strides)
        xy = (out[:, :2] + g) * st
        wh = np.exp(out[:, 2:4]) * st
        score = out[:, 4] * out[:, 5]                  # objectness × class 0 (person)
        m = score > conf
        boxes = np.c_[xy[m] - wh[m] / 2, wh[m]] / r
        sc = score[m]
        keep = cv2.dnn.NMSBoxes(boxes.tolist(), sc.tolist(), conf, 0.45)
        idx = np.array(keep).flatten() if len(keep) else []
        return [boxes[i] for i in idx], [float(sc[i]) for i in idx]


# ------------------------------------------------------------------------------------------ feed specs
def scan():
    """Video feeds in the folder: (spec, problem). A video without a camera file is listed so it can be set up."""
    os.makedirs(VIDEO_DIR, exist_ok=True)
    out = {}
    for jf in sorted(glob.glob(os.path.join(VIDEO_DIR, "*.json"))):
        fid = os.path.splitext(os.path.basename(jf))[0]
        try:
            spec = json.load(open(jf, encoding="utf-8"))
        except Exception as e:
            log.warning("camera file %s unreadable: %s", jf, e)
            out[fid] = ({"id": fid}, "The camera settings for this video could not be read – open Edit camera and save them again")
            continue
        spec["id"] = fid
        src = spec.get("video")
        if not src:
            src = next((os.path.basename(p) for p in glob.glob(os.path.join(VIDEO_DIR, fid + ".*")) if p.lower().endswith(VIDEO_EXT)), None)
        if not src:
            out[fid] = (spec, "The video for these camera settings is missing – add it with Edit camera")
            continue
        spec["source"] = src if "://" in src else os.path.join(VIDEO_DIR, src)
        if "://" not in src and not os.path.exists(spec["source"]):
            out[fid] = (spec, "The video for these camera settings is missing – add it with Edit camera")
            continue
        out[fid] = (spec, None)
    for vf in sorted(glob.glob(os.path.join(VIDEO_DIR, "*"))):
        fid, ext = os.path.splitext(os.path.basename(vf))
        if ext.lower() in VIDEO_EXT and fid not in out:
            out[fid] = ({"id": fid, "source": vf}, "Camera settings missing – click Edit camera to place the camera on the map")
    return out


def _video_size(src):
    import cv2
    cap = cv2.VideoCapture(src)
    w, h, fps = int(cap.get(3)), int(cap.get(4)), cap.get(5)
    n = int(cap.get(7) or 0)
    cap.release()
    return w, h, (fps if fps and fps > 0 and fps < 240 else 25.0), n


def register(world, spec):
    """Create or update the twin camera for a feed (pose → homography → monitored area). Runs on the engine thread."""
    w_px, h_px, fps, nframes = _video_size(spec["source"])
    if not w_px:
        raise ValueError("The video could not be opened – use an MP4 / AVI file or check the stream address")
    base = world.d["cameras"].get(spec.get("camera_id") or "") or {}
    cid = spec.get("camera_id") or base.get("id") or f"CAM-VID-{spec['id'][:20].upper()}"
    if spec.get("lon") is not None and spec.get("lat") is not None:
        x, y = to_xy(float(spec["lon"]), float(spec["lat"]))
    elif base:
        p = from_gj(base["geometry"])
        x, y = p.x, p.y
    else:
        raise ValueError("Camera position (lon / lat) missing")

    def val(key, alt, default):
        return float(spec[key]) if spec.get(key) is not None else float(base.get(alt, default))
    hfov = val("hfov_deg", "fov_deg", 70)
    cam = dict(base)
    cam.update({"id": cid, "name": spec.get("name") or base.get("name") or f"Video camera {spec['id']}",
                "height_m": val("height_m", "height_m", 8), "azimuth": val("azimuth_deg", "azimuth", 0) % 360,
                "tilt_deg": val("tilt_deg", "tilt_deg", 25), "fov_deg": hfov,
                "vfov_deg": round(math.degrees(2 * math.atan(math.tan(math.radians(hfov) / 2) * h_px / w_px)), 1),
                "resolution_px": w_px, "resolution_h_px": h_px,
                "counting_range_m": float(spec.get("counting_range_m") or base.get("counting_range_m") or 40),
                "range_m": max(float(spec.get("counting_range_m") or 40) + 20, float(base.get("range_m", 60))),
                "type": base.get("type", "fixed"), "status": "online", "planned": False, "presets": base.get("presets", []),
                "on_preset": True, "priority": base.get("priority", True), "live_source": "video", "video_feed": spec["id"],
                "source": "VIDEO", "video_system_id": base.get("video_system_id", f"VIDEO-{spec['id']}")})
    zid = world.zone_at(x, y)
    cam["zone_id"] = base.get("zone_id") or zid
    z = world.d["zones"].get(cam["zone_id"] or "")
    cam["aoi"] = base.get("aoi") or (z["aoi"] if z else "AOI-1")
    cam["geometry"] = gj(Point(x, y))
    cam["coverage"] = gj(sector(x, y, cam["azimuth"], cam["fov_deg"], cam["range_m"]))
    cam["survey"] = {"position_src": "video connector file", "height_src": "video connector file", "azimuth_src": "video connector file"}
    cam["_x"], cam["_y"] = x, y
    # P-09: surveyed control points when given, otherwise the pinhole model of the camera pose
    if len(spec.get("gcps") or []) >= calib.MIN_POINTS:
        gcps = [{"px": g["px"], "ground": g["ground"], "xy": list(to_xy(*g["ground"]))} for g in spec["gcps"]]
        method = f"Surveyed reference points ({len(gcps)})"
    else:
        gcps = _pose_points(cam)
        method = "From camera position and angles (approximate)"
    walk = unary_union([g for zz, g in world.zone_walk.items() if world.d["zones"][zz]["aoi"] == cam["aoi"]])
    cal = world.d["calibrations"].get(cid) or {"id": cid, "versions": [], "active_version": None}
    ver = calib.build_version(cam, gcps, walk, len(cal["versions"]) + 1, "video connector", status="Approved")
    if not ver.get("H_img2ground"):
        raise ValueError("The camera position does not see any ground – check height, direction and tilt")
    ver["status"], ver["approved_by"], ver["accepted"] = "Approved", "video connector", True
    mon = from_gj(ver["monitored"]) if ver.get("monitored") else Polygon()
    in_walk = not mon.is_empty
    view = mon if in_walk else from_gj(ver["roi_ground"])
    if not in_walk and not view.is_empty:
        mon = view           # e.g. a city junction outside the twin zones: density = people ÷ the ground the camera sees
    cal["versions"] = [v for v in cal["versions"] if v.get("created_by") != "video connector"] + [ver]
    cal["active_version"] = ver["version"]
    cam.pop("_x", None)
    cam.pop("_y", None)
    cam["calib_status"] = "Calibrated"
    cam["monitored"] = gj(mon) if not mon.is_empty else None
    cam["monitored_area_m2"] = round(mon.area, 1)
    cam["zones_seen"] = [zz for zz, g in world.zone_walk.items() if not mon.is_empty and mon.intersection(g).area > 20]
    cam["homography_ref"] = f"calibration/{cid}/v{ver['version']}"
    world.d["cameras"][cid] = cam
    world.d["calibrations"][cid] = cal
    world.save("cameras", cam)
    world.save("calibrations", cal)
    world.cam_xy[cid] = Point(x, y)
    world.cam_cov[cid] = from_gj(cam["coverage"])
    world.cam_state.setdefault(cid, {"count": 0, "density": 0.0, "dir": 0.0, "spread": 0.2, "last": None, "msgs": 0})
    world.refresh_camera(cid)
    world.feeds.setdefault("VA-VIDEO", {"id": "VA-VIDEO", "name": "Live video analytics (real video)", "source": "Video connector",
                                        "transport": "Folder / RTSP", "expected_s": 30, "lineage": ["Heatmap", "Zone density", "Alert engine"],
                                        "last_tsec": None, "msgs": 0, "errors": 0, "status": "OK", "outage": False, "delay_s": 0,
                                        "history": [], "sim": False, "last_error": None})
    return {"camera_id": cid, "H": np.asarray(ver["H_img2ground"]), "view": view, "size": (w_px, h_px), "fps": fps, "frames": nframes,
            "calibration": method, "rmse_m": ver.get("rmse_m"), "monitored_m2": round(mon.area, 1), "in_walkable": in_walk}


def _pose_points(cam):
    """Exact pixel ↔ ground pairs from the pinhole model of the camera pose (no measurement noise)."""
    W, H = calib.image_size(cam)
    ox, oy = cam["_x"], cam["_y"]
    out = []
    for frac_d in (0.25, 0.5, 0.8):
        for frac_a in (-0.35, 0, 0.35):
            d_near, d_far = calib.near_far(cam)
            d = d_near + 1 + frac_d * (min(cam["counting_range_m"], d_far) - d_near - 1)
            a = math.radians(cam["azimuth"] + frac_a * cam["fov_deg"])
            gx, gy = ox + d * math.sin(a), oy + d * math.cos(a)
            p = calib.project(cam, gx, gy)
            if p and 0 <= p[0] <= W and 0 <= p[1] <= H:
                out.append({"px": [p[0], p[1]], "xy": [gx, gy], "ground": list(to_ll(gx, gy))})
    return out


# ------------------------------------------------------------------------------------------ workers
def _worker(fid, spec, reg):
    import cv2
    det = Detector()
    st = feeds[fid]
    src = spec["source"]
    interval = float(spec.get("interval_s", 2))
    conf = float(spec.get("min_confidence", 0.35))
    is_file = "://" not in src
    cap = cv2.VideoCapture(src)
    H = reg["H"]
    view = reg["view"]
    last = time.time()
    while not _stop.is_set() and _threads.get(fid, {}).get("run"):
        t0 = time.time()
        ok, frame = cap.read()
        if not ok:
            if is_file:
                cap.release()
                cap = cv2.VideoCapture(src)
                st["loops"] = st.get("loops", 0) + 1
                continue
            st["status"], st["error"] = "reconnecting", "The camera stream is not reachable – retrying"
            time.sleep(3)
            cap.release()
            cap = cv2.VideoCapture(src)
            continue
        try:
            boxes, scores = det.detect(frame, conf)
        except Exception as e:  # pragma: no cover
            log.warning("detector error on %s: %s", fid, e)
            st["status"], st["error"] = "error", "Detection paused on this frame – retrying"
            time.sleep(interval)
            continue
        feet = np.array([[b[0] + b[2] / 2, b[1] + b[3]] for b in boxes]) if boxes else np.zeros((0, 2))
        ground = calib.apply(H, feet) if len(feet) else np.zeros((0, 2))
        inside = [bool(view.contains(Point(gx, gy))) for gx, gy in ground] if len(ground) else []
        pts = [list(to_ll(gx, gy)) for (gx, gy), ok_ in zip(ground, inside) if ok_]
        pts = [[round(p[0], 7), round(p[1], 7)] for p in pts]
        # annotated frame for the portal: green = counted (inside the monitored area), grey = outside
        vis = frame.copy()
        for b, ok_, s in zip(boxes, inside, scores):
            x, y, w_, h_ = (int(v) for v in b)
            col = (60, 200, 60) if ok_ else (150, 150, 150)
            cv2.rectangle(vis, (x, y), (x + w_, y + h_), col, 2)
            cv2.circle(vis, (int(x + w_ / 2), y + h_), 3, col, -1)
        cv2.rectangle(vis, (0, 0), (vis.shape[1], 26), (20, 30, 50), -1)
        cv2.putText(vis, f"{reg['camera_id']}   people counted {len(pts)}   (detected {len(boxes)})", (8, 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        okj, jpg = cv2.imencode(".jpg", vis, [cv2.IMWRITE_JPEG_QUALITY, 72])
        if okj:
            _frames[reg["camera_id"]] = jpg.tobytes()
        _results.put({"camera_id": reg["camera_id"], "event_type": "crowd", "count": len(pts), "ground_points": pts,
                      "confidence": round(float(np.mean([s for s, ok_ in zip(scores, inside) if ok_])), 2) if pts else None,
                      "source": "VIDEO", "detected": len(boxes)})
        st.update({"status": "running", "error": None, "frames": st.get("frames", 0) + 1, "count": len(pts),
                   "detected": len(boxes), "proc_ms": int((time.time() - t0) * 1000), "updated": time.time(), "model": detector_label()})
        # real-time playback: skip the frames that passed while we worked / waited
        wait = interval - (time.time() - t0)
        if wait > 0:
            _stop.wait(wait)
        if is_file:
            for _ in range(max(0, int(round((time.time() - last) * reg["fps"])) - 1)):
                cap.grab()
        last = time.time()
    cap.release()


def start(world):
    """Register every complete feed in the folder and start its worker. Safe to call again (reload)."""
    if not available():
        feeds.clear()
        log.warning("OpenCV is not installed (pip install opencv-python-headless) – video analytics is off")
        feeds["_"] = {"id": "_", "status": "unavailable", "error": "Video analytics is not available on this server yet"}
        return feeds
    stop()
    _stop.clear()
    feeds.clear()
    for c in world.d["cameras"].values():          # cameras of removed feeds stop counting (stale) until re-added
        if c.get("live_source") == "video":
            c["status"] = "offline"
    if _model["state"] in ("not loaded", "download failed", "load failed"):
        threading.Thread(target=_ensure_model, daemon=True).start()
    for fid, (spec, problem) in scan().items():
        st = {"id": fid, "source": os.path.basename(spec.get("source", "")) if "://" not in spec.get("source", "") else spec.get("source"),
              "spec": {k: v for k, v in spec.items() if k not in ("source", "gcps")}, "status": "setup needed" if problem else "starting",
              "error": problem, "frames": 0, "count": None}
        feeds[fid] = st
        if problem:
            continue
        try:
            reg = register(world, spec)
        except Exception as e:
            log.warning("video feed %s could not start: %s", fid, e)
            st["status"], st["error"] = "error", (str(e) if isinstance(e, ValueError) else "The video could not be started – check the file and the camera settings")
            continue
        st.update({k: reg[k] for k in ("camera_id", "fps", "calibration", "rmse_m", "monitored_m2", "in_walkable")})
        st["video_frames"] = reg.pop("frames")
        st["size"] = list(reg["size"])
        if not reg["in_walkable"]:
            st["warning"] = "Outside the twin's ghat zones: people ÷ the ground the camera sees gives its density at the camera; it is not added to a zone."
        _threads[fid] = {"run": True}
        t = threading.Thread(target=_worker, args=(fid, spec, reg), daemon=True, name=f"video-{fid}")
        _threads[fid]["thread"] = t
        t.start()
    return feeds


def stop():
    _stop.set()
    for v in _threads.values():
        v["run"] = False
    for v in list(_threads.values()):
        if v.get("thread"):
            v["thread"].join(timeout=5)
    _threads.clear()


def drain(world):
    """Engine thread: hand the newest result per camera to the P-03 pipeline (same path as the VA webhook)."""
    from ..engine import pipeline, simulator
    latest = {}
    while True:
        try:
            r = _results.get_nowait()
        except queue.Empty:
            break
        latest[r["camera_id"]] = r
    for cid, r in latest.items():
        if cid not in world.d["cameras"]:
            continue
        world.d["cameras"][cid]["status"] = "online"
        msg = dict(r, time=world.iso())
        has_feed = "VA-VIDEO" in world.feeds        # missing right after a twin reload, until the feeds are registered again
        try:
            pipeline.ingest_crowd(world, msg)
            if has_feed:
                simulator.feed_msg(world, "VA-VIDEO", f"{cid}: {r['count']} people")
        except Exception as e:  # pragma: no cover
            if has_feed:
                simulator.feed_error(world, "VA-VIDEO", str(e))


def frame(cid):
    return _frames.get(cid)


def save_feed(fid, spec):
    """Write / update a feed's camera file from the portal form."""
    os.makedirs(VIDEO_DIR, exist_ok=True)
    keep = {k: spec[k] for k in ("camera_id", "name", "video", "lon", "lat", "height_m", "azimuth_deg", "tilt_deg", "hfov_deg",
                                 "counting_range_m", "interval_s", "min_confidence", "gcps") if spec.get(k) not in (None, "")}
    with open(os.path.join(VIDEO_DIR, f"{fid}.json"), "w", encoding="utf-8") as f:
        json.dump(keep, f, indent=2)
    return keep


def view_geojson(world, cid):
    c = world.d["cameras"].get(cid)
    return c.get("monitored") if c else None
