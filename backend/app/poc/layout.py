"""POC corridor layout: Mumbai NH → Outer Parking (OP) → MSRTC shuttle → Inner Parking (IP) → pedestrian corridor →
Sadhugram holding areas → ghats (brief Map 1 / Map 2).

Indicative geometry (lon, lat) until the issued KML is loaded: the ghats, holding areas and Sadhugram sector are
twin zones on the real river banks (seed); the NH, parking lots, shuttle routes, junctions and walking corridor
are placed here. Every feature can be replaced by a KML placemark of the same role (see import_kml)."""
import math
import re

from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.ops import substring

from ..geo import to_xy, to_ll


def _rect(lon, lat, w_m, h_m, ang=0.0):
    x, y = to_xy(lon, lat)
    a = math.radians(ang)
    pts = []
    for dx, dy in ((-w_m / 2, -h_m / 2), (w_m / 2, -h_m / 2), (w_m / 2, h_m / 2), (-w_m / 2, h_m / 2)):
        rx, ry = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
        pts.append(to_ll(x + rx, y + ry))
    return Polygon(pts)


DEFAULT = {
    # role: (name, geometry (lon/lat), extra)
    "nh_approach": ("Mumbai NH approach (3 lanes)", LineString([(73.6650, 19.8950), (73.6860, 19.9090), (73.7050, 19.9230)]), {}),
    "op": ("Outer Parking (OP) – Mumbai NH", _rect(73.7110, 19.9275, 720, 460, 36), {}),
    "j0": ("J0 – OP exit junction", Point(73.7240, 19.9330), {}),
    "j1": ("J1 – Pathardi Phata junction (busy junction)", Point(73.7550, 19.9550), {}),
    "j2": ("J2 – Mumbai Naka junction", Point(73.7843, 19.9870), {}),
    "j3": ("J3 – Ambad link junction (alternate)", Point(73.7330, 19.9640), {}),
    "j4": ("J4 – Indira Nagar junction (alternate)", Point(73.7640, 19.9745), {}),
    "ip": ("Inner Parking (IP) – pedestrian zone begins", _rect(73.7805, 19.9935, 420, 300, 20), {}),
    "shuttle_main": ("MSRTC shuttle route OP → IP (main, via J1)", LineString([(73.7140, 19.9300), (73.7185, 19.9330), (73.7330, 19.9440),
                                                                            (73.7480, 19.9555), (73.7610, 19.9720), (73.7735, 19.9895), (73.7790, 19.9925)]), {}),
    "shuttle_alt": ("MSRTC alternate route OP → IP (via J3, J4)", LineString([(73.7140, 19.9300), (73.7185, 19.9330), (73.7250, 19.9480),
                                                                             (73.7330, 19.9640), (73.7480, 19.9700), (73.7640, 19.9745), (73.7720, 19.9850), (73.7790, 19.9925)]), {}),
    "walk_in": ("Pedestrian corridor IP → Sadhugram (one-way in)", LineString([(73.7825, 19.9945), (73.7920, 19.9958), (73.8008, 19.9966),
                                                                              (73.8030, 19.9988), (73.8035, 20.0006), (73.8036, 20.0030), (73.8015, 20.0046)]), {}),
    "walk_out": ("Egress corridor Sadhugram → IP (one-way out)", LineString([(73.7975, 20.0046), (73.7978, 20.0030), (73.7978, 20.0004),
                                                                            (73.7955, 19.9975), (73.7900, 19.9950), (73.7830, 19.9928)]), {}),
    "fob": ("FOB 1 / FOB 2 over the highway", Point(73.8008, 19.9966), {}),
    "bridge_in": ("River crossing (in) – highway bridge footway", Point(73.8035, 20.0018), {}),
    "bridge_out": ("River crossing (out) – temporary pontoon", Point(73.7978, 20.0017), {}),
    "holkar": ("Holkar Bridge gauge", Point(73.7895, 20.0080), {}),
    "gangapur": ("Gangapur dam (≈15 km upstream)", Point(73.6870, 20.0350), {}),
}

# Way-points for road-following lines (routed on the OSM road network, see roads.py). Junction and crossing points are
# snapped onto the routed lines so markers sit on the carriageway.
HW, PRI = {"trunk", "motorway"}, {"primary", "secondary", "trunk"}
OP_EXIT, IP_GATE = (73.7160, 19.9300), (73.7800, 19.9930)
ROUTED = {
    "nh_approach": ([(73.6933, 19.8860), (73.7090, 19.9150), (73.7150, 19.9235)], "vehicle", HW),
    "shuttle_main": ([OP_EXIT, (73.7240, 19.9330), (73.7550, 19.9550), (73.7843, 19.9870), IP_GATE], "bus", HW),
    "shuttle_alt": ([OP_EXIT, (73.7240, 19.9330), (73.7330, 19.9640), (73.7640, 19.9745), IP_GATE], "bus", PRI),
    "walk_in": ([(73.7825, 19.9945), (73.8008, 19.9966), (73.8035, 20.0018), (73.8015, 20.0046)], "walk", None),
    "walk_out": ([(73.7975, 20.0046), (73.7978, 20.0017), (73.7955, 19.9975), (73.7830, 19.9928)], "walk", None),
}
SNAP = {"j0": "shuttle_main", "j1": "shuttle_main", "j2": "shuttle_main", "j3": "shuttle_alt", "j4": "shuttle_alt",
        "fob": "walk_in", "bridge_in": "walk_in", "bridge_out": "walk_out"}
_ROUTED_CACHE = {}


def _routed():
    """Road-following geometry for the default lines and snapped junction points (cached; {} if no road data)."""
    if "v" in _ROUTED_CACHE:
        return _ROUTED_CACHE["v"]
    out = {}
    try:
        from . import roads
        for role, (wp, prof, pref) in ROUTED.items():
            g = roads.route(wp, prof, pref)
            if g is not None:
                out[role] = g
        for role, line in SNAP.items():
            if line in out:
                p = DEFAULT[role][1]
                q = out[line].interpolate(out[line].project(p))
                out[role] = Point(q.x, q.y)
    except Exception:
        out = {}
    _ROUTED_CACHE["v"] = out
    return out


# pedestrian cells along the inbound corridor: (id, name, length m, width m, anchor role for the map label)
WALK_CELLS = [("W1", "IP exit plaza", 300, 40), ("W2", "IP → Dwarka approach", 1100, 30), ("W3", "FOB 1 / 2 (highway crossing)", 120, 24),
              ("W4", "Dwarka → river crossing", 450, 26), ("W5", "River crossing footway", 260, 22), ("W6", "Sadhugram road", 380, 26)]
EGRESS_CELLS = [("E1", "Ghat egress road", 400, 26), ("E2", "Pontoon crossing", 250, 22), ("E3", "Takli road → IP", 1900, 26)]


def layout(world):
    """Current layout: defaults overridden by imported KML features (world.d['poc_layout'])."""
    R = _routed()
    out = {k: {"role": k, "name": n, "geom": R.get(k, g), **ex, **({"source": "road network"} if k in R else {})} for k, (n, g, ex) in DEFAULT.items()}
    for doc in world.d.get("poc_layout", {}).values():
        from shapely.geometry import shape
        out[doc["role"]] = {"role": doc["role"], "name": doc["name"], "geom": shape(doc["geometry"]), "source": doc.get("source", "KML"),
                            **({"file": doc["from_folder"]["file"]} if doc.get("from_folder") else {})}
    for v in out.values():
        v.setdefault("source", "indicative")
    return out


def length_m(geom):
    """Length in metres of a lon/lat line."""
    pts = [to_xy(x, y) for x, y in geom.coords]
    return LineString(pts).length


def geojson(world):
    L = layout(world)
    feats = []
    for k, v in L.items():
        feats.append({"type": "Feature", "geometry": mapping(v["geom"]), "properties": {"role": k, "name": v["name"], "source": v["source"], **({"file": v["file"]} if v.get("file") else {})}})
    # walking cells as segments of the corridor lines (so each cell can be drawn, coloured and located on the map)
    for role, cells in (("walk_in", WALK_CELLS), ("walk_out", EGRESS_CELLS)):
        line = LineString([to_xy(x, y) for x, y in L[role]["geom"].coords])
        tot = sum(c[2] for c in cells)
        a = 0.0
        for cid, name, ln, wd in cells:
            seg = substring(line, a / tot * line.length, (a + ln) / tot * line.length)
            a += ln
            feats.append({"type": "Feature", "geometry": mapping(LineString([to_ll(x, y) for x, y in seg.coords])),
                          "properties": {"role": "cell", "id": cid, "name": name, "width_m": wd}})
    r = river_ll()
    if r is not None:
        feats.append({"type": "Feature", "geometry": mapping(r), "properties": {"role": "river", "name": "Godavari (flow direction)"}})
    return {"type": "FeatureCollection", "features": feats}


def river_ll():
    """River centreline (lon/lat) from Gangapur side (west) downstream past the Sadhugram ghats, or None."""
    try:
        from ..realgeo import frame
        F = frame()
        return LineString([to_ll(x, y) for x, y in F.smooth.simplify(5).coords])
    except Exception:
        return None


def chainage(line_ll, lon, lat):
    """Metres along a lon/lat line to the point nearest (lon, lat); also the snapped point."""
    line = LineString([to_xy(x, y) for x, y in line_ll.coords])
    p = Point(to_xy(lon, lat))
    s = line.project(p)
    q = line.interpolate(s)
    return s, to_ll(q.x, q.y), p.distance(q)


ROLE_PATTERNS = [("op", r"outer\s*park|\bop\b"), ("ip", r"inner\s*park|\bip\b"), ("shuttle_main", r"shuttle|msrtc"), ("nh_approach", r"\bnh\b|mumbai.*(road|highway)"),
                 ("walk_in", r"pedestrian|walk"), ("j1", r"junction")]


def import_kml(text):
    """Placemarks from the issued KML: role by name (Outer Parking, Inner Parking, shuttle route, NH, pedestrian, junction).
    Holding areas / ghats are imported as zone outlines for comparison. Returns [(role, name, geometry)]."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(text)
    ns = {"k": root.tag.split("}")[0].strip("{")} if root.tag.startswith("{") else {}
    q = (lambda t: f"k:{t}") if ns else (lambda t: t)
    out = []
    for pm in root.iter(("{%s}Placemark" % ns["k"]) if ns else "Placemark"):
        name_el = pm.find(q("name"), ns)
        name = (name_el.text or "").strip() if name_el is not None else ""
        geom = None
        for tag, kind in (("Polygon", "poly"), ("LineString", "line"), ("Point", "pt")):
            el = next(pm.iter(("{%s}%s" % (ns["k"], tag)) if ns else tag), None)
            if el is None:
                continue
            c = next(el.iter(("{%s}coordinates" % ns["k"]) if ns else "coordinates"), None)
            if c is None or not c.text:
                continue
            pts = [tuple(map(float, p.split(",")[:2])) for p in c.text.split()]
            geom = Polygon(pts) if kind == "poly" and len(pts) >= 3 else LineString(pts) if kind == "line" and len(pts) >= 2 else Point(pts[0])
            break
        if geom is None:
            continue
        role = next((r for r, pat in ROLE_PATTERNS if re.search(pat, name, re.I)), None)
        if re.search(r"holding", name, re.I):
            role = "holding"
        elif re.search(r"ghat", name, re.I):
            role = "ghat"
        elif re.search(r"sadhugram", name, re.I):
            role = "sadhugram"
        out.append((role, name, geom))
    return out
