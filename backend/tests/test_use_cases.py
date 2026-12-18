"""End-to-end checks of the FRS shared processes and use cases through the HTTP API.
Tests run in file order and share one simulated world (ticks are driven explicitly)."""
from conftest import ticks, login


def test_auth_and_rbac(client, H):
    assert client.get("/api/layers").status_code == 401
    r = client.post("/api/auth/login", json={"username": "admin", "password": "kumbh123"})
    assert r.json()["otp_required"] is True                     # 2FA for admin
    assert client.post("/api/auth/otp", json={"username": "admin", "otp": "bad"}).status_code == 401
    assert client.put("/api/rules/CR-02", json={}, headers=H("operator")).status_code == 403
    assert client.get("/api/auth/me", headers=H("operator")).json()["role"] == "R2"


def test_layers_and_live_density_p03(client, H, engine):
    L = client.get("/api/layers", headers=H("operator")).json()
    assert len(L["zones"]["features"]) >= 19 and len(L["cameras"]["features"]) > 50
    s = client.get("/api/state", headers=H("operator")).json()
    rk = s["zones"]["Z-RK"]
    assert rk["d"] > 0 and 0 < rk["cov"] <= 100 and rk["cls"] in ("Normal", "Moderate", "High", "Critical")
    assert len(s["heat"]) > 1000
    # no video analytics: crowd comes from the models, cameras carry no counts
    assert s["cams"] == {} and rk["cov"] == 100
    assert abs(rk["d"] - round(engine.world.zone_state["Z-RK"]["smoothed"], 2)) < 1e-9


def test_uc06_overcrowding_seven_steps(client, H, engine):
    op, zi = H("operator"), H("zonein")
    # 1 Detect
    client.post("/api/sim/inject", json={"kind": "surge", "params": {"zone_id": "Z-RK", "intensity": 2.6}}, headers=op)
    alert = None
    for _ in range(80):
        ticks(engine, 1)
        al = [a for a in client.get("/api/alerts?zone_id=Z-RK", headers=op).json() if a["type"] == "crowd"]
        if al:
            alert = al[0]
            break
    assert alert, "crowd alert not raised"
    aid = alert["id"]
    # 2 Map / 3 Predict
    d = client.get(f"/api/alerts/{aid}", headers=op).json()
    assert d["zone_live"]["forecast"] and d["owner_dept"] == "Police"
    # 4 Simulate options
    sim = client.post(f"/api/alerts/{aid}/simulate", headers=op).json()
    res = {r["id"]: r for r in sim["results"]}
    assert res["C"]["peak_density"] <= res["0"]["peak_density"]
    # 5 Reroute: operator proposes C → needs R3
    r = client.post(f"/api/alerts/{aid}/approve", json={"option": "C"}, headers=op).json()
    assert r["status"] == "awaiting_r3"
    did = r["diversion"]["id"]
    assert client.post(f"/api/diversions/{did}/approve", headers=op).status_code == 403
    r = client.post(f"/api/diversions/{did}/approve", headers=zi).json()
    assert r["status"] == "executed" and r["messages"]
    s = client.get("/api/state", headers=op).json()
    assert s["gates"]["G-02"] == "Regulated" and "Z-RK" in s["avoid_zones"]
    L = client.get("/api/messages?ref=" + did, headers=op).json()
    assert any(m["channel"] == "VMS" for m in L) and any(m["channel"] == "PA" for m in L)
    # 6 Regulate + holding, Respond (assign nearest)
    client.post("/api/holding/H-1", json={"open": True}, headers=op)
    out = client.post(f"/api/alerts/{aid}/assign_all", headers=op).json()
    assert all(t.get("team_id") for t in out)
    # 7 Restore: auto-field teams accept/arrive/done; zone back to normal; auto-close after hold
    st = None
    for _ in range(500):
        ticks(engine, 1)
        st = client.get(f"/api/alerts/{aid}", headers=op).json()["status"]
        if st == "Closed":
            break
    assert st == "Closed", f"alert not closed, status {st}"
    hist = [h["action"] for h in client.get(f"/api/alerts/{aid}", headers=op).json()["history"]]
    for step in ("Detected", "Acknowledged", "Simulated", "Approved", "Team assigned", "Responding", "Resolved", "Closed"):
        assert step in hist, step
    dv = [d for d in client.get("/api/diversions", headers=op).json() if d["id"] == did][0]
    assert dv["status"] == "Verified"
    assert client.post(f"/api/diversions/{did}/end", headers=zi).json()["status"] == "Ended"


def test_uc08_medical(client, H, engine):
    op = H("operator")
    # camera events (fall detection) need video analytics – not in this edition; a helpline report is the entry point
    assert client.post("/api/sim/inject", json={"kind": "fall", "params": {"zones": ["Z-NS"]}}, headers=op).status_code == 400
    a = client.post("/api/medical/report", json={"lon": 73.7921, "lat": 20.0080, "source": "Helpline", "description": "person collapsed"}, headers=op).json()
    aid = a["id"]
    res = client.post(f"/api/alerts/{aid}/assign_nearest_medical", headers=op).json()
    assert res["medical_teams"] and res["ambulances"] and len(res["tasks"]) == 2
    cor = client.post(f"/api/alerts/{aid}/corridor", headers=op).json()
    assert cor["status"] == "Active" and cor["edges"]
    for _ in range(120):
        ticks(engine, 1)
        if client.get(f"/api/alerts/{aid}", headers=op).json()["status"] in ("Resolved", "Closed"):
            break
    assert client.get(f"/api/alerts/{aid}", headers=op).json()["status"] in ("Resolved", "Closed")


def test_field_view_p05(client, H, engine):
    op = H("operator")
    r = client.post("/api/field/login", json={"team_id": "POL-2"}).json()
    assert client.post("/api/field/verify", json={"team_id": "POL-2", "otp": r["sim_otp"], "consent": False}).status_code == 400
    r = client.post("/api/field/login", json={"team_id": "POL-2"}).json()
    tok = client.post("/api/field/verify", json={"team_id": "POL-2", "otp": r["sim_otp"], "consent": True}).json()["token"]
    fh = {"Authorization": f"Bearer {tok}"}
    t = client.post("/api/tasks", json={"title": "Check barricade", "zone_id": "Z-RE", "team_id": "POL-2", "severity": "High"}, headers=op).json()
    mine = client.get("/api/tasks?status=open", headers=fh).json()
    assert any(x["id"] == t["id"] for x in mine)
    assert client.post(f"/api/tasks/{t['id']}/accept", json={}, headers=fh).json()["status"] == "Accepted"
    assert client.post(f"/api/tasks/{t['id']}/arrive", json={"lon": 73.792, "lat": 20.008}, headers=fh).json()["status"] == "Arrived"
    assert client.post(f"/api/tasks/{t['id']}/done", json={}, headers=fh).status_code == 400   # photo required
    assert client.post(f"/api/tasks/{t['id']}/done", json={"photo": "/api/sim/photo.svg"}, headers=fh).json()["status"] == "Done"
    rep = client.post("/api/alerts", json={"type": "field_report", "lon": 73.7925, "lat": 20.0081, "title": "Railing broken"}, headers=fh)
    assert rep.status_code == 200


def test_uc07_missing_person(client, H, engine):
    hd, op = H("helpdesk"), H("operator")
    c = client.post("/api/missing", json={"name": "Asha", "age": 7, "clothing": "yellow frock", "last_seen_lon": 73.7921,
                                          "last_seen_lat": 20.0081, "last_seen_place": "Ramkund steps", "minutes_ago": 25}, headers=hd).json()
    cid = c["id"]
    ticks(engine, 4)
    c = client.post(f"/api/missing/{cid}/search", headers=hd).json()
    if not c["matches"]:
        c = client.post(f"/api/missing/{cid}/extend", headers=hd).json()
    assert c["matches"]
    best = c["matches"][0]
    c = client.post(f"/api/missing/{cid}/review", json={"match_id": best["id"], "decision": "confirm"}, headers=op).json()
    assert c["sightings"] and c["search_area"]
    t = client.post(f"/api/missing/{cid}/alert_team", json={}, headers=op).json()
    assert t["team_id"].startswith("QRT")
    assert client.get(f"/api/missing/{cid}", headers=H("commissioner")).json()["name"].endswith("***")   # masked for R1
    c = client.post(f"/api/missing/{cid}/status", json={"status": "Reunited", "desk": "HD-1"}, headers=hd).json()
    assert c["status"] == "Closed" and c["photo"] is None


def test_uc09_trimbak_and_queue(client, H, engine):
    op, zi = H("operator"), H("zonein")
    d = client.get("/api/trimbak", headers=op).json()
    assert len(d["segments"]) == 8 and d["avg_wait_min"] >= 0
    client.post("/api/sim/inject", json={"kind": "queue_overflow", "params": {"mult": 4}}, headers=op)   # arrivals well above darshan at any hour
    for _ in range(160):
        ticks(engine, 1)
        if client.get("/api/trimbak", headers=op).json()["overflow_alerts"]:
            break
    assert client.get("/api/trimbak", headers=op).json()["overflow_alerts"]
    client.post("/api/sim/inject", json={"kind": "queue_normal"}, headers=op)
    assert client.post("/api/corridors/TC-1", json={"status": "Blocked"}, headers=zi).json()["status"] == "Blocked"
    client.post("/api/corridors/TC-1", json={"status": "Clear"}, headers=zi)


def test_uc10_calendar(client, H, engine):
    zi = H("zonein")
    cal = client.get("/api/calendar", headers=zi).json()
    e1 = [e for e in cal["events"] if e["id"] == "CAL-1"][0]
    assert e1["status"] == "Restrictions active"        # triggered automatically at T−3 h
    t = client.post("/api/calendar/CAL-3/test", headers=zi).json()
    assert t["test"] is True
    for _ in range(12):                                  # processions leave 90 min before the Snan (06:30 on the sample day)
        ticks(engine, 20)
        cal = client.get("/api/calendar", headers=zi).json()
        if cal["processions"]:
            break
    assert cal["processions"] and all("eta_min" in p for p in cal["processions"]), engine.world.iso()
    assert client.post("/api/calendar/CAL-1/confirm", headers=zi).json()["confirmations"]
    assert client.post("/api/calendar/CAL-1/release", headers=zi).json()["status"] == "Released"


def test_uc11_risk(client, H):
    R1 = H("commissioner")
    r = client.get("/api/risk", headers=R1).json()
    assert len(r["zones"]) >= 19 and all(0 <= z["score"] <= 100 for z in r["zones"])
    z = client.get("/api/risk/Z-RK", headers=R1).json()
    assert z["factors"] and z["suggested_action"]
    assert client.post("/api/risk/Z-RK/assign", headers=R1).json()["dept"]


def test_uc12_filters(client, H):
    op = H("operator")
    al = client.get("/api/alerts?status=all&type=medical", headers=op).json()
    assert all(a["type"] == "medical" for a in al)
    tr = client.get("/api/alerts?status=all", headers=H("traffic")).json()
    assert all(a["owner_dept"] == "Traffic" for a in tr)


def test_uc13_traffic(client, H, engine):
    op = H("operator")
    client.post("/api/sim/inject", json={"kind": "traffic_jam"}, headers=op)
    ticks(engine, 8)
    s = client.get("/api/traffic/suggest?origin=VMS-02&dest=Z-RE", headers=op).json()
    assert s["congested_segments"] and s["best_lot"] and s["diversion_route"]
    r = client.post("/api/traffic/send", json={"origin": "VMS-02", "dest": "Z-RE"}, headers=op).json()
    assert r["messages"] and r["task"]
    client.post("/api/sim/inject", json={"kind": "clear_traffic"}, headers=op)


def test_p02_rules_p06_feeds_p07_forecast(client, H, engine):
    ad = H("admin")
    rules = client.get("/api/rules", headers=ad).json()
    cr2 = [r for r in rules if r["id"] == "CR-02"][0]
    cr2["rise_pct"] = 40
    r = client.put("/api/rules/CR-02", json=cr2, headers=ad).json()
    assert r["version"] == 2 and "40%" in r["summary"]
    assert client.post("/api/rules/CR-02/rollback", headers=ad).json()["rise_pct"] == 50
    client.post("/api/feeds/ITMS/outage", json={"on": True}, headers=ad)
    ticks(engine, 6)
    f = client.get("/api/feeds", headers=ad).json()
    assert [x for x in f["feeds"] if x["id"] == "ITMS"][0]["status"] == "Stale"
    assert not any(x["id"].startswith("VA-") for x in f["feeds"])          # no video analytics feeds in this edition
    client.post("/api/feeds/ITMS/outage", json={"on": False}, headers=ad)
    ticks(engine, 2)
    acc = client.get("/api/forecast_admin/accuracy", headers=ad).json()
    assert acc["by_engine"]["model"]["30"]["n"] > 0 and acc["by_engine"]["trend"]["30"]["mae"] is not None
    fc = client.get("/api/forecast/Z-RK", headers=ad).json()
    assert set(fc["horizons"]) == {"30", "60", "90", "120"} and fc["simulated"]


def test_p01_zones(client, H):
    pl, zi = H("planner"), H("zonein")
    poly = {"type": "Polygon", "coordinates": [[[73.7990, 20.0140], [73.7998, 20.0140], [73.7998, 20.0146], [73.7990, 20.0146], [73.7990, 20.0140]]]}
    bad = client.post("/api/zones", json={"name": "X", "type": "sector", "geometry": poly}, headers=pl)
    assert bad.status_code == 400                                     # owner required
    z = client.post("/api/zones", json={"name": "Test camp zone", "type": "sector", "owner_dept": "Municipal", "geometry": poly}, headers=pl).json()
    assert z["status"] == "Draft" and z["net_area_m2"] > 0
    rk = [f for f in client.get("/api/layers", headers=pl).json()["zones"]["features"] if f["properties"]["id"] == "Z-RK"][0]["geometry"]
    ov = client.post("/api/zones", json={"name": "Overlap", "type": "sector", "owner_dept": "Police", "geometry": rk}, headers=pl)
    assert ov.status_code == 400 and "overlap" in ov.text.lower()
    assert z["id"] in client.post("/api/zones/confirm", json={"ids": [z["id"]]}, headers=zi).json()["confirmed"]



def test_p01_review_workflow(client, H):
    """Reference P-01 flow: validate -> draft -> submit -> obstruction/gate -> area -> confirm with remarks."""
    pl, zi = H("planner"), H("zonein")
    poly = {"type": "Polygon", "coordinates": [[[73.8010, 20.0160], [73.8016, 20.0160], [73.8016, 20.0165], [73.8010, 20.0165], [73.8010, 20.0160]]]}
    v = client.post("/api/zones/validate", json={"geometry": poly, "options": {"snap_roads": True}}, headers=pl).json()
    assert v["valid"] and v["area"]["gross"] > 0.85 * 3500                     # snapping keeps the outline
    z = client.post("/api/zones", json={"name": "Review flow zone", "type": "plaza", "owner_dept": "Police", "description": "t", "geometry": poly}, headers=pl).json()
    assert z["status"] == "Draft"
    assert client.post(f"/api/zones/{z['id']}/submit", headers=zi).status_code == 403
    assert client.post(f"/api/zones/{z['id']}/submit", headers=pl).json()["status"] == "Review"
    ob = {"type": "Polygon", "coordinates": [[[73.8012, 20.0162], [73.8013, 20.0162], [73.8013, 20.0163], [73.8012, 20.0163], [73.8012, 20.0162]]]}
    o = client.post("/api/obstructions", json={"geometry": ob, "type": "stall"}, headers=pl)
    assert o.status_code == 200 and o.json()["id"].startswith("OB-P")
    g = client.post("/api/gates", json={"lon": 73.8010, "lat": 20.01625, "clear_width_m": 5, "zone_id": z["id"]}, headers=pl).json()
    assert g["zone_id"] == z["id"] and g["max_flow_pps"] == 6.5
    far = client.post("/api/gates", json={"lon": 73.8100, "lat": 20.0300, "zone_id": z["id"]}, headers=pl)
    assert far.status_code == 400
    a = client.get(f"/api/zones/{z['id']}/area", headers=pl).json()
    assert a["topology_valid"] and a["area"]["obstructions"] > 0 and a["area"]["net_total"] < a["area"]["gross"]
    c = client.post("/api/zones/confirm", json={"ids": [z["id"]], "remarks": "verified", "effective_from": "2027-07-01", "effective_to": "2027-09-30"}, headers=zi).json()
    assert z["id"] in c["confirmed"]

def test_uc01_to_uc05_planning(client, H):
    pl, zi = H("planner"), H("zonein")
    s = client.post("/api/suitability/run", json={"facility": "medical_camp", "n_sites": 5}, headers=pl).json()
    assert len(s["sites"]) == 5 and s["seconds"] < 60 and s["sites"][0]["breakdown"]
    assert client.post("/api/suitability/publish", json={"run_id": s["run_id"], "ranks": [1, 2]}, headers=pl).json()["published"]
    # recommendation first (AHP, consistent), then the planner's own components, weights and class values
    rec = client.get("/api/suitability/recommend?facility=toilet_block", headers=pl).json()
    assert rec["consistency_ratio"] < 0.1 and abs(sum(rec["weights"].values()) - 100) <= 1 and rec["context"]
    assert s["mode"] == "recommended" and set(s["weights_pct"]) == set(client.get("/api/suitability/recommend?facility=medical_camp", headers=pl).json()["weights"])
    mine = client.post("/api/suitability/run", json={"facility": "toilet_block", "components": ["flood", "cctv"], "weights": {"flood": 70, "cctv": 30},
                                                     "classes": {"flood": [[150, 0], [None, 100]]}, "n_sites": 3}, headers=pl).json()
    assert mine["mode"] == "custom" and set(mine["weights_pct"]) == {"flood", "cctv"} and mine["classes"]["flood"] == [[150.0, 0.0], [None, 100.0]]
    assert all(x["raw"]["flood"] > 150 for x in mine["sites"]) and all(set(x["breakdown"]) == {"flood", "cctv"} for x in mine["sites"])
    assert client.post("/api/suitability/run", json={"facility": "toilet_block", "components": []
                                                     , "weights": {"flood": 0}}, headers=pl).status_code == 400
    cap = client.post("/api/capacity/calc", json={"day": "shahi_snan"}, headers=pl).json()
    rk = [c for c in cap if c["zone_id"] == "Z-RK"][0]
    assert abs(rk["capacity"] - (rk["cap_waiting"] + rk["cap_steps"] + rk["cap_bathing"])) <= 2   # waiting + steps + bathing front
    assert client.post("/api/capacity/compare", json={}, headers=pl).json()[0]["shahi_snan"]
    assert client.post("/api/capacity/confirm", json={"rows": cap[:3]}, headers=zi).json()["draft_rule"] == "CR-01"
    cov = client.get("/api/coverage?aoi=AOI-1", headers=pl).json()
    before = cov["overall_pct"]
    sug = client.get("/api/coverage/suggest", headers=pl).json()
    add = client.post("/api/coverage/camera", json={"lon": sug[0]["lon"], "lat": sug[0]["lat"], "azimuth": sug[0]["azimuth"], "fov": 90, "range": 60}, headers=pl).json()
    assert add["analysis"]["overall_pct"] >= before
    assert client.get("/api/coverage/drone", headers=pl).json()["route"]
    pa = client.get("/api/pa?noise=75", headers=pl).json()
    assert pa["areas"]["features"] and "good" in pa["pct"]
    assert client.get("/api/pa/suggest", headers=pl).json()["suggestions"]
    a = client.post("/api/crowdsim/run", json={"scenario_id": "SCN-BASE"}, headers=pl).json()
    b = client.post("/api/crowdsim/run", json={"scenario_id": "SCN-PLAN"}, headers=pl).json()
    cmp = client.post("/api/crowdsim/compare", json={"a": a["id"], "b": b["id"]}, headers=pl).json()
    peak = cmp["rows"][0]
    assert peak["B"] < peak["A"]
    assert client.post("/api/crowdsim/drill", json={"run_id": a["id"]}, headers=pl).json()["ok"]
    client.post("/api/crowdsim/drill/stop", headers=pl)
    pkg = client.get("/api/crowdsim/scenarios/SCN-BASE/package", headers=pl)
    assert pkg.status_code == 200 and pkg.content[:2] == b"PK"


def test_routing_p08(client, H):
    op = H("operator")
    r = client.post("/api/route", json={"from": [73.7900, 20.0100], "to": [73.7925, 20.0081]}, headers=op).json()
    assert r["distance_m"] > 0 and r["eta_min"] > 0
    n = client.post("/api/route/nearest", json={"at": [73.7921, 20.0081], "kind": "Medical"}, headers=op).json()
    assert n and n[0]["eta_min"] <= n[-1]["eta_min"]
    iso = client.post("/api/route/isochrone", json={"at": [73.7921, 20.0081], "minutes": [3, 5]}, headers=op).json()
    assert iso[1]["area_m2"] > iso[0]["area_m2"]


def test_assistant(client, H, engine):
    op = H("operator")
    r = client.post("/api/assistant/ask", json={"question": "How crowded is Ramkund Gate 2 now?"}, headers=op).json()
    assert r["confidence"] >= 0.6 and r["proofs"], r
    r = client.post("/api/assistant/ask", json={"question": "Who is the man in the red shirt?"}, headers=op).json()
    assert "can't identify" in r["answer"]
    r = client.post("/api/assistant/ask", json={"question": "What is the SOP for a medical emergency at the ghat?"}, headers=op).json()
    assert "corridor" in r["answer"].lower()
    r = client.post("/api/assistant/ask", json={"question": "Summarise the last 30 minutes"}, headers=op).json()
    assert "alert" in r["answer"]
    assert client.get("/api/assistant/log", headers=op).json()


def test_assistant_custom_camera_queries(client, H, engine):
    """Every question gets an answer: groups / clothing are answered (no restriction), detections from an external VA
    webhook feed are answered once it sends them, trishul is never a weapon, the 2-hour forecast works."""
    op = H("operator")
    w = engine.world
    for q in ("find if anywhere there are 4-5 persons together for more than 15 minutes", "identify person with black shirt blue jeans",
              "kya chal raha hai abhi"):
        r = client.post("/api/assistant/ask", json={"question": q}, headers=op).json()
        assert "cannot answer" not in r["answer"] and "Cannot determine" not in r["answer"], r
    lon, lat = w.camera_ll("CAM-RK-01")
    r = client.post("/api/ingest/va", headers={"x-api-key": "sim-ingest-key"}, json=[
        {"eventType": "Weapon Detection", "cameraId": "V-1", "camUri": "rtsp://10.1.1.1/x", "objectLabel": "Knife", "lat": lat, "lng": lon, "eventScore": 0.9},
        {"eventType": "Weapon Detection", "cameraId": "V-1", "objectLabel": "Trishul", "lat": lat, "lng": lon, "eventScore": 0.9},
        {"eventType": "Loitering", "cameraId": "V-1", "objectLabel": "person", "lat": lat, "lng": lon, "eventScore": 0.8}]).json()
    assert r["accepted"] == 3 and r["results"][0]["alert"] and r["results"][1]["alert"] is None
    a = client.post("/api/assistant/ask", json={"question": "kahin hathiyar dikha?"}, headers=op).json()
    assert "Knife" in a["answer"] and "NOT treated as weapons" in a["answer"], a
    a = client.post("/api/assistant/ask", json={"question": "anyone loitering?"}, headers=op).json()
    assert "Loitering: 1" in a["answer"], a
    a = client.post("/api/assistant/ask", json={"question": "Is there a traffic jam?"}, headers=op).json()
    assert "ITMS" in a["answer"], a
    d = client.get("/api/va/analytics", headers=op).json()
    assert d["by_type"].get("weapon") == 2 and "rtsp" not in str(d["events"])
    r = client.post("/api/assistant/ask", json={"question": "give me the forecast of next 2 hours"}, headers=op).json()
    assert r["answer"].startswith("Next 2 hours") and r["tools"][0]["tool"] == "outlook", r
    r = client.post("/api/assistant/ask", json={"question": "Who is the man in the black shirt?"}, headers=op).json()
    assert "can't identify" in r["answer"]


def test_post_mela(client, H, engine):
    R1, pl, ad = H("commissioner"), H("planner"), H("admin")
    rg = client.get("/api/replay/range", headers=R1).json()
    fr = client.get(f"/api/replay/frames?t0={rg['t0']}&t1={rg['t1']}&step=300", headers=R1).json()
    assert fr["frames"] and fr["incidents"]
    assert client.get("/api/replay/departments", headers=R1).json()
    pdf = client.get(f"/api/replay/report.pdf?t0={rg['t0']}&t1={rg['t1']}", headers=R1)
    assert pdf.content[:4] == b"%PDF"
    dec = client.get("/api/decom", headers=pl).json()
    assert dec["assets"]
    aid = dec["assets"][0]["id"]
    assert client.post(f"/api/decom/{aid}/decision", json={"decision": "Remove"}, headers=pl).json()["restoration"] == "Pending"
    assert client.post(f"/api/decom/{aid}/restoration", json={"status": "Restored", "photo": "/api/sim/photo.svg"}, headers=pl).json()["status"] == "Removed"
    aid2 = dec["assets"][1]["id"]
    assert client.post(f"/api/decom/{aid2}/retain", headers=pl).json()["layer"] == "permanent"
    env = client.get("/api/env?theme=water_quality", headers=pl).json()
    assert env["zones"] and env["zones"][0]["series"]
    assert client.get("/api/env/export?theme=waste&fmt=pdf", headers=pl).content[:4] == b"%PDF"
    pkg = client.post("/api/reuse/build", json={}, headers=pl)
    assert pkg.content[:2] == b"PK"
    sc = client.post("/api/crowdsim/scenarios/SCN-PLAN/copy", json={"event": "Simhastha 2039"}, headers=pl).json()
    assert sc["event"] == "Simhastha 2039"
    # re-import into a clean environment
    r = client.post("/api/reuse/import", files={"file": ("pkg.zip", pkg.content, "application/zip")}, headers=ad).json()
    assert "imported" in r, r
    assert r["imported"]["zones"] >= 19, r
    s = client.get("/api/state", headers=login(client, "operator")).json()
    assert s["zones"]
