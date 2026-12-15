"""Video analytics – static sample (this edition has no live video analytics).

The portal shows one fixed file of alerts in the VA vendor's webhook format (`app/data/va_sample/
sandbox_webhook_alerts.json`, 100 alerts: crowd estimation and facial recognition from a sandbox). Nothing is
received, updated or simulated: the page reads the file once and shows it as it is.

Privacy: names of enrolled persons and camera network addresses are never shown – an enrolled match is shown as
"Watch-list match", an unknown face as "Not enrolled", and camera addresses are dropped when the file is read.
"""
import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone

FILE = os.environ.get("KDT_VA_SAMPLE", os.path.join(os.path.dirname(__file__), "..", "data", "va_sample", "sandbox_webhook_alerts.json"))
IST = timezone(timedelta(hours=5, minutes=30))
DROP = ("camUri", "taskId")                         # network addresses and vendor-internal ids
_cache = {"sig": None, "data": None}


def sanitize(a):
    """One webhook alert with no names of people and no camera addresses."""
    a = {k: v for k, v in a.items() if k not in DROP}
    fr = a.get("eventType") == "Facial Recognition"
    if fr:
        lab = str(a.get("objectLabel") or "")
        a["objectLabel"] = "Not enrolled" if lab.lower().replace(" ", "") in ("unenrolled", "notenrolled", "unknown", "") else "Watch-list match"
    for k in ("imageUrl", "frameUrl", "videoUrl"):              # pictures of people are not shown in the portal
        a.pop(k, None)
    attrs = dict(a.get("objectAttributes") or {})
    a["objectAttributes"] = attrs
    a["description"] = json.dumps(attrs)
    return a


def _time(ts):
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(IST)
    except Exception:
        return None


def load():
    try:
        sig = os.path.getmtime(FILE)
    except OSError:
        return {"alerts": [], "error": "The sample file is missing"}
    if _cache["sig"] == sig:
        return _cache["data"]
    raw = json.load(open(FILE, encoding="utf-8"))
    raw = raw if isinstance(raw, list) else raw.get("alerts", [])
    alerts = []
    for a in raw:
        s = sanitize(a)
        t = _time(s.get("timeStamp"))
        s["time_ist"] = t.isoformat(timespec="seconds") if t else None
        alerts.append(s)
    alerts.sort(key=lambda a: a.get("timeStamp") or "")
    _cache.update(sig=sig, data={"alerts": alerts})
    return _cache["data"]


def summary():
    d = load()
    al = d["alerts"]
    if not al:
        return {"total": 0, "alerts": [], "error": d.get("error")}
    cams = {}
    for a in al:
        c = cams.setdefault(a["cameraId"], {"id": a["cameraId"], "name": a.get("camName"), "type": a.get("eventType"),
                                             "lat": a.get("lat"), "lng": a.get("lng"), "site": a.get("location"), "alerts": 0,
                                             "first": a.get("time_ist"), "last": a.get("time_ist")})
        c["alerts"] += 1
        c["last"] = a.get("time_ist")
    crowd = {}
    for a in al:
        if a.get("eventType") == "Crowd Estimation":
            at = a.get("objectAttributes") or {}
            crowd.setdefault(a["cameraId"], []).append({"t": a.get("time_ist"), "estimate": at.get("crowdEstimate"),
                                                        "average": at.get("Average Crowd Count"), "region": at.get("Region Name"),
                                                        "status": (a.get("objectLabel") or "").split(":")[0].strip()})
    fr = [a for a in al if a.get("eventType") == "Facial Recognition"]
    repeats = Counter((a.get("cameraId"), a.get("objectLabel"), json.dumps(a.get("objectAttributes"), sort_keys=True)) for a in al)
    t0, t1 = al[0].get("time_ist"), al[-1].get("time_ist")
    return {
        "total": len(al), "first": t0, "last": t1,
        "by_type": dict(Counter(a.get("eventType") for a in al)),
        "by_priority": dict(Counter(a.get("priority") for a in al)),
        "cameras": list(cams.values()),
        "crowd": [{"camera": cams[k]["name"], "id": k, "points": v,
                   "peak": max((p["estimate"] or 0) for p in v), "low": min((p["estimate"] or 0) for p in v)} for k, v in crowd.items()],
        "faces": {"total": len(fr), "watchlist": sum(1 for a in fr if a["objectLabel"] == "Watch-list match"),
                  "not_enrolled": sum(1 for a in fr if a["objectLabel"] == "Not enrolled"),
                  "profiles": dict(Counter((a.get("objectAttributes") or {}).get("Face Profile") for a in fr)),
                  "avg_detection_conf": round(sum(float((a.get("objectAttributes") or {}).get("Detection Conf") or 0) for a in fr) / max(len(fr), 1), 1)},
        "repeats": sum(n - 1 for n in repeats.values() if n > 1),
        "alerts": [{"id": a["alertId"], "type": a.get("eventType"), "priority": a.get("priority"), "score": round(float(a.get("eventScore") or 0), 3),
                    "time": a.get("time_ist"), "camera": a.get("camName"), "label": a.get("objectLabel"),
                    "attributes": a.get("objectAttributes"), "box": a.get("objectCoords") or [], "frame": None,
                    "object": a.get("objectType")} for a in reversed(al)],
        "fields": sorted({k for a in al for k in a.keys() if k not in ("time_ist",)}),
        "source": "Static sample file – VA vendor sandbox webhook (100 alerts). Not live, not updated, not simulated.",
    }
