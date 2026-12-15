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


def test_video_feed_registers_and_counts(client, H, engine):
    from app.services import videova
    from app.engine import pipeline
    ad = H("admin")
    os.makedirs(videova.VIDEO_DIR, exist_ok=True)
    _video(os.path.join(videova.VIDEO_DIR, "rk.avi"))
    json.dump({"name": "Ramkund test", "camera_id": "CAM-RK-01", "tilt_deg": 30, "hfov_deg": 60, "height_m": 10},
              open(os.path.join(videova.VIDEO_DIR, "rk.json"), "w"))
    r = client.post("/api/video/reload", headers=ad).json()
    f = next(x for x in r["feeds"] if x["id"] == "rk")
    assert f["camera_id"] == "CAM-RK-01" and f["status"] in ("starting", "running") and f["monitored_m2"] > 100
    w = engine.world
    cam = w.d["cameras"]["CAM-RK-01"]
    assert cam["live_source"] == "video" and cam["resolution_h_px"] == 240 and cam["calib_status"] == "Calibrated"
    # people standing inside the counting area → ground points → camera density follows them
    mon = w.cam_mon["CAM-RK-01"]
    c = mon.representative_point()
    from app.geo import to_ll
    pts = [list(to_ll(c.x + dx, c.y + dy)) for dx, dy in [(0, 0), (1, 1), (-1, 2), (2, -1)]]
    videova._results.put({"camera_id": "CAM-RK-01", "event_type": "crowd", "count": 4, "ground_points": pts, "source": "VIDEO"})
    videova.drain(w)
    st = w.cam_state["CAM-RK-01"]
    assert st["count"] == 4 and st["pts_xy"].shape == (4, 2)
    pipeline.aggregate(w)
    g = w.grid["Z-RK"]
    mask = next(m for cid, m in g["cover"] if cid == "CAM-RK-01")
    near = np.hypot(g["x"][mask] - c.x, g["y"][mask] - c.y) < 4
    far = np.hypot(g["x"][mask] - c.x, g["y"][mask] - c.y) > 15
    assert near.any() and pipeline._kde(g["x"][mask][near], g["y"][mask][near], st["pts_xy"]).mean() > \
        pipeline._kde(g["x"][mask][far], g["y"][mask][far], st["pts_xy"]).mean() if far.any() else True
    # frames need a signed-in user
    assert client.get("/api/video/frame/CAM-RK-01.jpg").status_code == 401
    videova.stop()
    os.remove(os.path.join(videova.VIDEO_DIR, "rk.json"))
    client.post("/api/video/reload", headers=ad)
    assert w.d["cameras"]["CAM-RK-01"]["status"] == "offline"     # stays off until a feed or the simulator brings it back
    w.d["cameras"]["CAM-RK-01"].pop("live_source")
    w.d["cameras"]["CAM-RK-01"]["status"] = "online"


def test_whole_area_estimate(client, H, engine):
    from app.engine import pipeline
    w = engine.world
    pipeline.aggregate(w)
    assert w.heat_est and all(len(h) == 4 and 0 <= h[3] <= 1 for h in w.heat_est[:50])
    for zid, zs in w.zone_state.items():
        if zs.get("est") and zs["coverage"] > 0:
            g = w.grid[zid]
            assert not np.isnan(g["est"]).any()                       # every walkable cell has a value
            assert np.all(g["conf"][~np.isnan(g["vals"])] == 1.0)    # measured cells keep full confidence
    s = client.get("/api/state", headers=H("operator")).json()
    assert "heat_est" in s and any(z.get("est") for z in s["zones"].values())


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


def test_people_flow_gates_and_reversal(client, H, engine):
    """Walkers from the gates feed the cameras; a closed gate sends people on; a turn-back raises FL-01."""
    from app.services import agents
    w = engine.world
    op = H("operator")
    r = client.post("/api/agents/start", json={"aoi": "AOI-1", "inflow_pm": 200, "scale": 20, "warm_min": 20}, headers=op).json()
    assert r["active"] and r["people"] > 1000
    cams = [c for c in w.d["cameras"].values() if c.get("live_source") == "agents"]
    assert cams and all(c["aoi"] == "AOI-1" for c in cams)
    for _ in range(8):
        engine.tick(broadcast=False)
    counted = sum(w.cam_state[c["id"]]["count"] for c in cams)
    assert counted > 0 and any(w.cam_state[c["id"]].get("pt_w") == 20 for c in cams)
    # close a gate: arrivals there go to the nearest open gate
    assert client.post("/api/gates/G-02", json={"status": "Closed"}, headers=op).json()["status"] == "Closed"
    for _ in range(4):
        engine.tick(broadcast=False)
    s = client.get("/api/agents?dots=false", headers=op).json()
    g2 = next(g for g in s["gates"] if g["id"] == "G-02")
    assert g2["redirected"] > 0 and g2["capacity_pm"] == 0
    client.post("/api/gates/G-02", json={"status": "Open"}, headers=op)
    # turn-back at Ramkund → flow reversal alert
    for _ in range(12):
        engine.tick(broadcast=False)
    assert "Turn-back" in client.post("/api/agents/scenario", json={"kind": "turn_back", "zone_id": "Z-RK"}, headers=op).json()["message"]
    for _ in range(6):
        engine.tick(broadcast=False)
        if any(a.get("rule_id") == "FL-01" for a in w.d["alerts"].values()):
            break
    assert any(a.get("rule_id") == "FL-01" and a["zone_id"] in ("Z-RK", "Z-RE") for a in w.d["alerts"].values())
    client.post("/api/agents/scenario", json={"kind": "calm"}, headers=op)
    client.post("/api/agents/stop", headers=op)
    assert not any(c.get("live_source") == "agents" for c in w.d["cameras"].values())


def test_hotspot_rule(client, H, engine):
    """CR-05: one camera view above Critical raises a crowd alert even when the zone average is lower."""
    from app.engine import pipeline, rules
    w = engine.world
    cam = next(c for c in w.d["cameras"].values() if c.get("zone_id") == "Z-NS" and (c.get("monitored_area_m2") or 0) >= 150)
    st = w.cam_state[cam["id"]]
    st.update(density=6.0, count=int(6 * cam["monitored_area_m2"]), last=w.tsec)
    pipeline.aggregate(w)
    assert w.zone_state["Z-NS"]["local_max"] >= 6.0 and w.zone_state["Z-NS"]["local_cam"] == cam["id"]
    for _ in range(3):
        w.advance()
        st.update(density=6.0, last=w.tsec)
        pipeline.aggregate(w)
        rules.evaluate(w)
    assert any(a["zone_id"] == "Z-NS" and "CR-05" in ([a.get("rule_id")] + a.get("rules_fired", [])) for a in w.d["alerts"].values())


def test_lanes_and_no_walking_through_buildings(client, H, engine):
    import shapely
    from app.services import agents
    from app.geo import to_ll
    w = engine.world
    pl, op = H("planner"), H("operator")
    g = shapely.get_coordinates(__import__("app.geo", fromlist=["from_gj"]).from_gj(w.d["gates"]["G-T3"]["geometry"]))[0]
    c = w.zone_geom["Z-KK"].centroid
    coords = [list(to_ll(g[0], g[1])), list(to_ll((g[0] + c.x) / 2, (g[1] + c.y) / 2)), list(to_ll(c.x, c.y))]
    lane = client.post("/api/lanes", json={"name": "test lane", "gate_id": "G-T3", "zone_id": "Z-KK", "direction": "in", "width_m": 4,
                                           "geometry": {"type": "LineString", "coordinates": coords}}, headers=pl).json()
    assert lane["id"].startswith("LN-") and lane["length_m"] > 0 and isinstance(lane["warnings"], list)
    assert client.post("/api/lanes", json={"gate_id": "G-T3", "zone_id": "Z-KK", "geometry": {"type": "LineString", "coordinates": [coords[0]]}}, headers=pl).status_code == 400
    s = client.post("/api/agents/start", json={"aoi": "AOI-2", "warm_min": 15}, headers=op).json()
    assert lane["id"] in client.get("/api/agents?dots=false", headers=op).json()["lanes_used"]
    for _ in range(4):
        engine.tick(broadcast=False)
    b = agents._bldg(w)["union"]
    assert shapely.contains_xy(b, agents.sim["x"], agents.sim["y"]).mean() < 0.005       # nobody inside a building
    d = client.get("/api/agents", headers=op).json()
    assert d["density"] and all(len(x) == 3 for x in d["density"][:10])
    client.post("/api/agents/stop", headers=op)
    assert client.delete(f"/api/lanes/{lane['id']}", headers=pl).json()["deleted"] == lane["id"]
