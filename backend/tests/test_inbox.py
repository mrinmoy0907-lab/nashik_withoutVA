"""Data folders: every kind of file is read (or listed with a plain reason) and reaches the twin."""
import importlib
import os

import pytest

from inbox_fixture import build


@pytest.fixture(scope="module")
def ib(tmp_path_factory):
    root = str(tmp_path_factory.mktemp("kumbh_data"))
    os.environ["KDT_INBOX"] = root
    from app.services import inbox
    importlib.reload(inbox)
    inbox.CACHE = str(tmp_path_factory.mktemp("cache"))
    inbox.ensure_folders()
    build(root)
    inbox.scan()
    return inbox


def test_folders_and_readmes(ib):
    for f in ib.FOLDERS:
        assert os.path.exists(os.path.join(ib.ROOT, f, "README.txt"))
    assert os.path.exists(os.path.join(ib.ROOT, "map_layers", "parking", "README.txt"))


def test_layers(ib):
    by = {m["name"]: m for m in ib.layers()}
    g = by["Sample Ghats"]
    assert g["n"] == 3 and g["purpose"] == "ghats_river" and g["geom"] == "polygon" and g["dataset"] == "D-06"
    fc = ib.layer(g["id"])
    assert fc["features"][0]["properties"]["capacity"] == "1000" and fc["features"][0]["properties"]["_c"] == "#ffff00"
    assert by["Sample Parking"]["n"] == 1 and by["Sample Parking"]["purpose"] == "parking"
    roads = by["Sample roads"]
    x0, y0, x1, y1 = roads["bbox"]          # UTM 43 N converted to longitude / latitude
    assert 73.78 < x0 < 73.80 and 20.0 < y0 < 20.02 and roads["geom"] == "line"
    assert "ROAD_NAME" in roads["columns"]


def test_problems_are_explained(ib):
    items = {i["file"]: i for i in ib.state["items"]}
    assert items["broken.shp"]["status"] == "error" and ".dbf" in items["broken.shp"]["reason"]
    assert items["readme sample.pdf"]["kind"] == "document"


def test_camera_list_and_tables(ib):
    cams = {c["name"]: c for c in ib.cameras()}
    assert set(cams) == {"Ramkund East", "Towards Panchavati Karanja", "Malegaon Stand"}
    assert abs(cams["Ramkund East"]["lon"] - 73.79205) < 1e-6 and abs(cams["Ramkund East"]["lat"] - 20.00721) < 1e-6
    assert abs(cams["Malegaon Stand"]["lat"] - 19.99667) < 1e-4          # degrees, minutes, seconds
    t = next(m for m in ib._tables.values() if m["name"] == "Sample toilets")
    assert t["sheets"][0]["points"] == 2
    rows = ib.table(t["id"])
    assert rows["total"] == 2 and rows["rows"][0]["_ll"] == [73.7915, 20.008]


def test_used_for(ib):
    u = ib.used_for()
    assert "D-06" in u and "D-18" in u and "D-11" in u and "D-13" not in u and "D-14" not in u      # no CCTV clips / VA counts


def test_api(ib, client, H):
    h = H("operator")
    ib.scan()
    s = client.get("/api/inbox", headers=h).json()
    assert s["totals"]["layers"] >= 5 and s["totals"]["videos"] == 0 and s["totals"]["cameras"] == 3
    assert all(i["status"] == "not used" for i in s["items"] if i["folder"] in ("videos", "va_counts"))     # no video analytics
    lid = next(m["id"] for m in client.get("/api/inbox/layers", headers=h).json()["layers"] if m["name"] == "Sample Ghats")
    assert len(client.get(f"/api/inbox/layers/{lid}", headers=h).json()["features"]) == 3
    assert client.get("/api/inbox/videos", headers=h).json()["videos"] == []
    ds = {d["id"]: d for d in client.get("/api/datasets", headers=h).json()["datasets"]}
    assert ds["D-06"]["route"] == "Department" and "Sample Ghats" in ds["D-06"]["status_now"]


def _kml(name, kind, coords):
    body = {"poly": f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{coords}</coordinates></LinearRing></outerBoundaryIs></Polygon>",
            "line": f"<LineString><coordinates>{coords}</coordinates></LineString>"}[kind]
    return f'<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark><name>{name}</name>{body}</Placemark></Document></kml>'


def test_map_layers_update_the_twin(ib, engine):
    """A file dropped later changes the corridor (M0) and a zone outline; removing it puts the originals back."""
    from shapely import affinity
    from shapely.geometry import shape
    w = engine.world
    hs1 = shape(w.d["zones"]["HA-S1"]["geometry"])
    small = affinity.scale(hs1, 0.8, 0.8)
    area0 = w.d["zones"]["HA-S1"]["net_area_m2"]
    op_c = " ".join(f"{x},{y}" for x, y in [(73.700, 19.920), (73.706, 19.920), (73.706, 19.924), (73.700, 19.924), (73.700, 19.920)])
    route = "73.7030,19.9220 73.7300,19.9450 73.7600,19.9700 73.7800,19.9925"
    files = {"map_layers/holding_areas/HA S1 surveyed.kml": _kml("Holding Area S1 (Tapovan maidan)", "poly", " ".join(f"{x},{y}" for x, y in small.exterior.coords)),
             "map_layers/parking/OP.kml": _kml("Outer Parking – surveyed", "poly", op_c),
             "map_layers/roads_routes/shuttle.kml": _kml("MSRTC shuttle route", "line", route),
             "map_layers/holding_areas/new area.kml": _kml("Holding Area S9 (new ground)", "poly", " ".join(f"{x},{y}" for x, y in affinity.translate(small, 0.004, 0.004).exterior.coords))}
    for rel, text in files.items():
        open(os.path.join(ib.ROOT, rel), "w").write(text)
    ib.scan()
    engine.tick(broadcast=False)                 # the engine applies the folders on its next tick
    rep = w.folder_twin
    assert {r["role"] for r in rep["corridor"]} >= {"op", "shuttle_main"}, rep
    assert any(r["id"] == "HA-S1" for r in rep["zones"]), rep
    assert w.d["zones"]["HA-S1"]["net_area_m2"] < area0 * 0.8
    assert w.d["poc_layout"]["op"]["source"] == "Data folder"
    from app.poc import layout as LY
    assert LY.layout(w)["op"]["geom"].bounds[0] == pytest.approx(73.700, abs=1e-4)
    assert w.poc_chain.area["HA-S1"] < area0 * 0.85 + w.d["zones"]["HA-S1"].get("step_area_m2", 0) + 1     # M0 rebuilt on the new outline
    assert min(w.poc_chain.ghat_cap.values()) > 5000          # ghat steps rebuilt after the zone change (not the 500 floor)
    drafts = [r for r in rep["drafts"] if r["name"].startswith("Holding Area S9")]
    assert drafts and w.d["zones"][drafts[0]["id"]]["status"] == "Draft"
    s = ib.summary()
    assert s["version"] if "version" in s else ib.state["version"]
    for rel in files:
        os.remove(os.path.join(ib.ROOT, rel))
    ib.scan()
    engine.tick(broadcast=False)
    assert "op" not in w.d.get("poc_layout", {})
    assert w.d["zones"]["HA-S1"]["net_area_m2"] == pytest.approx(area0, rel=1e-3)
    assert drafts[0]["id"] not in w.d["zones"]
