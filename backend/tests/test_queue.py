"""Live video connector, whole-area density estimate and the darshan queue model."""
import json
import os
import time

import numpy as np
import pytest

from conftest import login


def _video(path, n=20, w=320, h=240):
    cv2 = pytest.importorskip("cv2")
    vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 10, (w, h))
    for i in range(n):
        f = np.full((h, w, 3), 90, np.uint8)
        cv2.putText(f, str(i), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        vw.write(f)
    vw.release()


def test_queue_holding_and_metering(client, H, engine):
    from app.engine import simulator
    w = engine.world
    op = H("operator")
    simulator.inject(w, "queue_overflow", {"mult": 6.0})
    for _ in range(80):
        engine.tick(broadcast=False)
    m = w.queue_metrics
    assert m["fill_pct"] >= 99 and (m["outside"] > 0 or w.queue_total >= m["capacity"] - 5)
    assert any("H-T1" in a["text"] or "Meter" in a["text"] for a in m["advice"])
    client.post("/api/holding/H-T1", json={"open": True}, headers=op)
    client.post("/api/gates/G-T2", json={"status": "Regulated"}, headers=op)
    out0 = m["outside"]
    for _ in range(10):
        engine.tick(broadcast=False)
    m = w.queue_metrics
    assert m["metered"] and m["admitted_pm"] <= m["darshan_pm"] + 0.5      # metering caps admission at the darshan rate
    assert m["holding"]["occ"] > 0 and m["outside"] <= out0                # people go to H-T1 instead of the street
    t = client.get("/api/trimbak", headers=op).json()
    assert t["metrics"]["holding"]["open"] and t["entry_gate"] == "Regulated"
    assert any(a["rule_id"] in ("Q-01", "Q-02") for a in w.d["alerts"].values())
    simulator.inject(w, "queue_normal")
    client.post("/api/holding/H-T1", json={"open": False}, headers=op)
    client.post("/api/gates/G-T2", json={"status": "Open"}, headers=op)


def test_two_hour_forecast_and_outlook(client, H, engine):
    from app.engine import dynamics
    from app.services import forecast
    w = engine.world
    op = H("operator")
    assert forecast.HORIZONS[-1] == 120
    engine.forecaster.run_all(w)
    fc = client.get("/api/forecast/Z-RK", headers=op).json()
    assert set(fc["horizons"]) >= {"60", "120"} and fc["simulated"] and len(fc["simulated"]) == 24   # 5-min points for 2 h
    o = client.get("/api/outlook?aoi=AOI-1", headers=op).json()
    r = next(z for z in o["zones"] if z["zone_id"] == "Z-RK")
    assert r["simulated"]["120"] is not None and r["sim_peak"] >= 0 and o["queue"]["points"]
    # a scheduled event raises the projected density for its zones around its start
    zones = {"Z-RK": {"base_peak": 1.0, "type": "ghat", "area": 1000}}
    base = {"surges": {}, "diverted": {}, "regulated": set(), "holding_open": set()}
    ev = dict(base, events=[{"t": w.tsec + 3600, "zones": ["Z-RK"], "amp": 0.6, "width_min": 50}])
    a = dynamics.project(zones, {"Z-RK": 1.0}, w.hour(), w.tsec, "shahi_snan", 1.0, base, {}, minutes=120, dt_s=60)
    b = dynamics.project(zones, {"Z-RK": 1.0}, w.hour(), w.tsec, "shahi_snan", 1.0, ev, {}, minutes=120, dt_s=60)
    assert b[59]["Z-RK"] > a[59]["Z-RK"] * 1.2
    # fallback follows the calendar too
    fb = engine.forecaster._horizons(w, "Z-RK", "trend")
    assert set(fb) == set(forecast.HORIZONS) and all(fb[h]["p10"] <= fb[h]["p50"] <= fb[h]["p90"] for h in fb)


def test_what_if_two_hours(client, H, engine):
    from app.engine import ops
    w = engine.world
    op = H("operator")
    a = ops.create_alert(w, "crowd", "Test crowd at Ramkund", "High", zone_id="Z-RK", rule_id="CR-01", playbook="PB-CROWD")
    r = client.post(f"/api/alerts/{a['id']}/simulate", json={"minutes": 120}, headers=op).json()
    assert r["minutes"] == 120 and all("peak_h1" in x and "peak_h2" in x for x in r["results"])


