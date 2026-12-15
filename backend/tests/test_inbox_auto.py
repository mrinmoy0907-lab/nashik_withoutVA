"""A department folder used as it is (e.g. D:\\kubegis): every file is sorted by what it is and loaded."""
import os

from inbox_fixture import build_department


def test_department_folder_is_arranged(tmp_path):
    from app.services import inbox
    old, old_plan = inbox.ROOT, inbox._PLAN
    root = str(tmp_path / "kubegis")
    os.makedirs(root)
    build_department(root)
    inbox.ROOT = root
    try:
        assert not inbox.own_layout()
        inbox.scan()
        s = inbox.summary()
        assert s["auto_arranged"] and s["status"] == "ready", s.get("error")
        by = {i["path"]: i for i in s["items"]}
        assert by["GIS_Data/NMC GIS/Roads/Road_Network.shp"]["purpose"] == "roads_routes"
        assert by["GIS_Data/Mobility Planning/Parking Plan.kmz"]["purpose"] == "parking"
        assert by["GIS_Data/Ghat outlines.kml"]["purpose"] == "ghats_river"
        assert by["CCTV_Location_coordinates_58.xlsx"]["folder"] == "cameras"
        assert by["Reports/va export 31 aug.csv"]["folder"] == "va_counts"
        assert by["GIS_Data/Toilet blocks.csv"]["folder"] == "tables"
        assert by["Reports/Plan.pdf"]["folder"] == "documents"
        assert not any(p.endswith((".dbf", ".shx", ".prj", "Thumbs.db")) for p in by)
        assert all(i["status"] == "ready" for i in s["items"] if i["folder"] not in ("videos", "va_counts")), [i for i in s["items"] if i["status"] != "ready"]
        assert all(i["status"] == "not used" for i in s["items"] if i["folder"] in ("videos", "va_counts"))   # no video analytics
        assert len(inbox.cameras()) == 3 and inbox.videos() == []
        assert sorted(os.listdir(root)) == sorted(["GIS_Data", "Smart City CCTV videos_folderwise", "videos_distributed", "Reports",
                                                   "CCTV_Location_coordinates_58.xlsx", "Thumbs.db"])     # nothing written into it
    finally:
        inbox.ROOT, inbox._PLAN = old, old_plan
        inbox.scan()
