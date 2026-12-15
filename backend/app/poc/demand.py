"""Peak-day (Shahi Snan) demand: access chain, footfall flow, ghat demand build-up and the eight road corridors.

Plan figures (lakh pilgrims) follow the CMP route-share model with editable inputs; the corridor table scales with
the road demand routed to Nashik. Live numbers on the access chain come from the M0 chain model.
"""

DEFAULTS = {
    "total_l": 225.0,          # snan-seeking pilgrims (lakh), all routed to a ghat
    "stay_home_l": 14.0,       # not routed to ghats (outside the snan-seeking total)
    "emergency_l": 3.0,
    "local_l": 50.0,           # local population, direct walk-in
    "sadhugram_l": 6.0,        # direct at Ram Sangam (Nashik)
    "train_l": 6.0,            # station -> inner parking -> ghat
    "dropoff_pct": 5.0,        # share of road pilgrims dropped off / walking direct (bypasses parking)
    "nashik_pct": 67.0,        # share of local, train and road demand going to Nashik ghats (rest to Trimbak)
}
LIMITS = {"total_l": (50, 400), "stay_home_l": (0, 80), "emergency_l": (0, 30), "local_l": (0, 120), "sadhugram_l": (0, 30),
          "train_l": (0, 40), "dropoff_pct": (0, 30), "nashik_pct": (30, 90)}

# Peak-day route-wise incoming footfall to Nashik (base: 103.75 L road pilgrims via parking)
BASE_ROAD_NASHIK_L = 103.75
CORRIDORS = [
    # id, entry, road, lanes/dir, width m, share %, footfall, vehicles, bus, car, 2W, auto, bearing (deg from N), poc
    ("dhule", "Dhule", "NH", 3, 10.5, 17.0, 1763742, 172870, 19401, 88187, 40085, 25196, 40, False),
    ("sambhajinagar", "Ch. Sambhajinagar", "SH", 2, 7.0, 15.0, 1556243, 152532, 17119, 77812, 35369, 22232, 95, False),
    ("pune", "Pune", "NH", 3, 10.5, 20.0, 2074990, 203376, 22825, 103750, 47159, 29643, 150, False),
    ("mumbai", "Mumbai", "NH", 3, 10.5, 16.0, 1659992, 162701, 18260, 83000, 37727, 23714, 225, True),
    ("trimbak", "From Trimbak", "NH", 2, 7.0, 9.0, 933745, 91519, 10271, 46687, 21221, 13339, 262, False),
    ("gangapur", "Gangapur", "MDR", 1, 3.75, 5.0, 518747, 50844, 5706, 25937, 11790, 7411, 295, False),
    ("peth", "Peth", "SH", 1, 3.5, 8.0, 829996, 81350, 9130, 41500, 18864, 11857, 330, False),
    ("dindori", "Dindori", "SH", 1, 3.5, 10.0, 1037495, 101688, 11412, 51875, 23579, 14821, 0, False),
]

CHAIN = [
    {"id": "arrival", "name": "Arrival", "where": "Road corridors, 5 railway stations, airport, intercity buses",
     "rule": "Mumbai NH is the corridor modelled live", "dept": "Traffic Police"},
    {"id": "op", "name": "Outer Parking (OP)", "where": "Within or outside city limits; absorbs all incoming vehicles",
     "rule": "No private vehicles, taxis or other operators OP → IP on peak days", "dept": "Parking Cell"},
    {"id": "shuttle", "name": "MSRTC shuttle", "where": "Only mode OP → Inner Parking on peak days",
     "rule": "Dedicated corridor, drop-off bays, emergency lane", "dept": "MSRTC"},
    {"id": "ip", "name": "Inner Parking (IP)", "where": "Pedestrian zone begins; ~3–6 km walk to the main ghats",
     "rule": "Inside IP: pedestrians, golf carts / e-rickshaws (elderly, differently-abled, VIP), emergency and authorised vehicles only", "dept": "Police (crowd)"},
    {"id": "holding", "name": "Holding areas", "where": "Pilgrims wait after IP; released in managed batches to the ghats",
     "rule": "Rail arrivals move holding area → pickup; restricted to designated ghats on peak days", "dept": "Mela Administration"},
    {"id": "ghat", "name": "Ghat zone", "where": "Queues, bathing, egress",
     "rule": "Alternate ghats carry spare capacity for redistribution / evacuation", "dept": "Ghat Management"},
]
# high-churn interfaces between consecutive stages (index of the left stage)
CHURN = {1: "OP and the shuttle corridors to IP – continuous, very high demand",
         3: "IP drop-off → pedestrian transition points – very high density and churn",
         4: "Holding areas, tent city and accommodation – repeated daily trips to the ghats"}


def _clean(inp):
    out = dict(DEFAULTS)
    for k, x in (inp or {}).items():
        if k in DEFAULTS and x is not None:
            lo, hi = LIMITS[k]
            out[k] = max(lo, min(hi, float(x)))
    return out


def compute(inp=None):
    p = _clean(inp)
    ns = p["nashik_pct"] / 100
    routed = p["total_l"]  # snan-seeking pilgrims all reach a ghat; stay-home / emergency are counted outside this total
    road = max(routed - p["local_l"] - p["sadhugram_l"] - p["train_l"], 0.0)
    drop = road * p["dropoff_pct"] / 100
    via_park = road - drop
    ch = {
        "local": {"total": p["local_l"], "nashik": p["local_l"] * ns, "trimbak": p["local_l"] * (1 - ns), "path": "Direct ghat load (walk-in)"},
        "sadhugram": {"total": p["sadhugram_l"], "nashik": p["sadhugram_l"], "trimbak": 0.0, "path": "Direct ghat load at Ram Sangam"},
        "train": {"total": p["train_l"], "nashik": p["train_l"] * ns, "trimbak": p["train_l"] * (1 - ns), "path": "Station → inner parking → ghat"},
        "road": {"total": road, "nashik": via_park * ns, "trimbak": via_park * (1 - ns), "path": "Outer → inner parking",
                 "dropoff": drop, "dropoff_nashik": drop * ns, "dropoff_trimbak": drop * (1 - ns)},
    }
    r = lambda x: round(x, 2)
    build = {}
    for node, key in (("Nashik", "nashik"), ("Trimbak", "trimbak")):
        parts = [{"id": "road", "label": "Road via parking", "value": r(ch["road"][key])},
                 {"id": "local", "label": "Local population", "value": r(ch["local"][key])},
                 {"id": "sadhugram", "label": "Sadhugram", "value": r(ch["sadhugram"][key])},
                 {"id": "train", "label": "Train", "value": r(ch["train"][key])},
                 {"id": "dropoff", "label": "Drop-off / walk", "value": r(ch["road"]["dropoff_" + key])}]
        tot = sum(x["value"] for x in parts)
        # Nashik rail arrivals are picked up at inner parking; Trimbak rail arrivals walk from the station
        through = ch["road"][key] + (ch["train"][key] if key == "nashik" else 0)
        build[node] = {"parts": parts, "total": r(tot), "via_parking": r(through), "via_parking_pct": round(through / tot * 100, 1) if tot else 0}
    scale = round(ch["road"]["nashik"], 2) / BASE_ROAD_NASHIK_L
    cors = []
    for (cid, name, road_t, lanes, width, share, foot, veh, bus, car, tw, auto, brg, poc) in CORRIDORS:
        vv = veh * scale
        cors.append({"id": cid, "entry": name, "road": road_t, "lanes": lanes, "width_m": width, "share_pct": share,
                     "footfall": round(foot * scale), "vehicles": round(vv), "bus": round(bus * scale), "car": round(car * scale),
                     "two_wheeler": round(tw * scale), "auto": round(auto * scale), "per_lane": round(vv / lanes), "bearing": brg, "poc": poc})
    tot = {k: sum(c[k] for c in cors) for k in ("footfall", "vehicles", "bus", "car", "two_wheeler", "auto")}
    worst = max(cors, key=lambda c: c["per_lane"])
    return {
        "inputs": p, "defaults": DEFAULTS, "limits": LIMITS,
        "flow": {"total": r(p["total_l"]), "not_routed": {"stay_home": r(p["stay_home_l"]), "emergency": r(p["emergency_l"])},
                 "routed": r(routed), "channels": {k: {kk: (r(x) if isinstance(x, float) else x) for kk, x in c.items()} for k, c in ch.items()}},
        "build": build, "corridors": cors, "corridor_total": tot, "scale": round(scale, 3),
        "car_share_pct": round(tot["car"] / tot["vehicles"] * 100, 1) if tot["vehicles"] else 0,
        "worst_lane": {"entry": worst["entry"], "per_lane": worst["per_lane"]},
        "chain": CHAIN, "churn": CHURN,
    }


def live_chain(snap):
    """Live load at each access-chain stage on the POC corridor (from the M0 chain model)."""
    hold = snap["holding"]
    gh = snap["ghats"]
    hp = sum(h["people"] for h in hold.values())
    hc = sum(h["capacity"] for h in hold.values()) or 1
    gp = sum(g["people"] for g in gh.values())
    gc = sum(g["capacity"] for g in gh.values()) or 1
    sh = snap["shuttle"]
    return {
        "arrival": {"value": f"{snap['nh']['vehicles']:,} vehicles on the NH", "sub": f"queue {snap['nh']['queue_veh']:,} · {snap['nh']['queue_km']} km", "pct": None},
        "op": {"value": f"{snap['op']['total']:,} vehicles parked", "sub": f"{snap['op']['pilgrims_waiting']:,} pilgrims waiting to board", "pct": snap["op"]["pct"]},
        "shuttle": {"value": f"{sh['to_ip'] + sh['to_op']:,} of {sh['fleet']} buses running", "sub": f"{sh['pilgrims_on_board']:,} pilgrims on board", "pct": None},
        "ip": {"value": f"{snap['ip']['exiting']:,} leaving IP on foot", "sub": f"{snap['ip']['waiting_return']:,} waiting for a return shuttle", "pct": None},
        "holding": {"value": f"{hp:,} waiting", "sub": f"{len(hold)} areas", "pct": round(hp / hc * 100, 1)},
        "ghat": {"value": f"{gp:,} on the ghats", "sub": f"{len(gh)} ghats", "pct": round(gp / gc * 100, 1)},
    }
