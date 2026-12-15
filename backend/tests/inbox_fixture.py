"""Builds a small sample data folder (same layout as kumbh_data/) for tests and screen checks. All values are made up."""
import csv
import os
import sys
import zipfile

KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>{name}</name>
<Style id="s1"><LineStyle><color>ff0000ff</color></LineStyle><PolyStyle><color>7f00ffff</color></PolyStyle></Style>
<Folder><name>Sample</name>{marks}</Folder></Document></kml>"""
PM = """<Placemark><name>{n}</name><styleUrl>#s1</styleUrl><ExtendedData><Data name="capacity"><value>{cap}</value></Data></ExtendedData>
<Polygon><outerBoundaryIs><LinearRing><coordinates>{c}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>"""


def square(lon, lat, d=0.0008):
    pts = [(lon, lat), (lon + d, lat), (lon + d, lat + d), (lon, lat + d), (lon, lat)]
    return " ".join(f"{x},{y},0" for x, y in pts)


def build(root):
    for d in ("map_layers/ghats_river", "map_layers/parking", "map_layers/roads_routes", "map_layers/holding_areas", "cameras", "videos/Ramkund East",
              "va_counts", "tables", "documents"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    marks = "".join(PM.format(n=f"Sample ghat {i}", cap=1000 * i, c=square(73.7905 + i * 0.001, 20.0068)) for i in range(1, 4))
    open(os.path.join(root, "map_layers/ghats_river/Sample_Ghats.kml"), "w").write(KML.format(name="Ghats", marks=marks))
    with zipfile.ZipFile(os.path.join(root, "map_layers/parking/Sample Parking.kmz"), "w") as z:
        z.writestr("doc.kml", KML.format(name="Parking", marks=PM.format(n="Sample parking", cap=500, c=square(73.795, 20.012, 0.002))))
    # shapefile in UTM 43N with a .prj
    import shapefile
    from pyproj import CRS, Transformer
    tr = Transformer.from_crs(4326, 32643, always_xy=True)
    w = shapefile.Writer(os.path.join(root, "map_layers/roads_routes/sample_roads"), shapeType=shapefile.POLYLINE)
    w.field("ROAD_NAME", "C")
    w.field("WIDTH_M", "N", decimal=1)
    for i in range(3):
        line = [tr.transform(73.788 + j * 0.002, 20.004 + i * 0.002) for j in range(4)]
        w.line([line])
        w.record(f"Sample road {i + 1}", 7.5 + i)
    w.close()
    open(os.path.join(root, "map_layers/roads_routes/sample_roads.prj"), "w").write(CRS.from_epsg(32643).to_wkt(version="WKT1_ESRI"))
    # shapefile without .dbf → listed as an error, never a crash
    open(os.path.join(root, "map_layers/holding_areas/broken.shp"), "wb").write(b"\x00" * 120)
    # camera list (Excel) with one combined "Lat Long" column
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Sample camera list"])
    ws.append(["Sr No", "Camera Name", "Lat Long", "Type"])
    ws.append([1, "Ramkund East", "20.00721, 73.79205", "PTZ"])
    ws.append([2, "Towards Panchavati Karanja", "20.0105, 73.7940", "Fixed"])
    ws.append([3, "Malegaon Stand", "19°59'48\"N, 73°47'12\"E", "Fixed"])
    wb.save(os.path.join(root, "cameras/Sample CCTV Locations.xlsx"))
    with open(os.path.join(root, "tables/sample_toilets.csv"), "w", newline="") as f:
        c = csv.writer(f)
        c.writerow(["Name", "Latitude", "Longitude", "Seats"])
        c.writerow(["Toilet block A", 20.0080, 73.7915, 20])
        c.writerow(["Toilet block B", 20.0090, 73.7925, 12])
    with open(os.path.join(root, "va_counts/sample_counts.csv"), "w", newline="") as f:
        c = csv.writer(f)
        c.writerow(["camera", "time", "count", "area_m2"])
        for t in range(5):
            c.writerow(["Towards Panchavati Karanja", f"2027-08-31 06:0{t}:00", 120 + t * 10, 400])
    open(os.path.join(root, "documents/readme sample.pdf"), "wb").write(b"%PDF-1.4\n%sample\n")
    open(os.path.join(root, "map_layers/other/drawing.dwg"), "wb").write(b"AC1027") if os.path.isdir(os.path.join(root, "map_layers/other")) else None
    # short clips: one in a camera sub-folder, one named <camera>_<start>_<end>
    import cv2
    import numpy as np
    for p in ("videos/Ramkund East/clip1.mp4", "videos/Towards Panchavati Karanja_20240724-105947_20240724-110947.mp4"):
        vw = cv2.VideoWriter(os.path.join(root, p), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
        for i in range(30):
            img = np.full((240, 320, 3), 90, np.uint8)
            cv2.circle(img, (20 + i * 9, 120), 12, (40, 200, 240), -1)
            vw.write(img)
        vw.release()
    return root


if __name__ == "__main__":
    print(build(sys.argv[1]))


def build_department(root):
    """A department folder used as it is (no portal sub-folders): GIS data, camera list and CCTV videos mixed together."""
    import shutil
    tmp = root + "_std"
    build(tmp)
    j = os.path.join
    for d in ("GIS_Data/NMC GIS/Roads", "GIS_Data/Mobility Planning", "Smart City CCTV videos_folderwise/Ramkund East", "videos_distributed", "Reports"):
        os.makedirs(j(root, d), exist_ok=True)
    for e in (".shp", ".dbf", ".shx", ".prj"):
        shutil.copy(j(tmp, "map_layers/roads_routes/sample_roads" + e), j(root, "GIS_Data/NMC GIS/Roads/Road_Network" + e))
    shutil.copy(j(tmp, "map_layers/parking/Sample Parking.kmz"), j(root, "GIS_Data/Mobility Planning/Parking Plan.kmz"))
    shutil.copy(j(tmp, "map_layers/ghats_river/Sample_Ghats.kml"), j(root, "GIS_Data/Ghat outlines.kml"))
    shutil.copy(j(tmp, "cameras/Sample CCTV Locations.xlsx"), j(root, "CCTV_Location_coordinates_58.xlsx"))
    shutil.copy(j(tmp, "tables/sample_toilets.csv"), j(root, "GIS_Data/Toilet blocks.csv"))
    shutil.copy(j(tmp, "va_counts/sample_counts.csv"), j(root, "Reports/va export 31 aug.csv"))
    shutil.copy(j(tmp, "documents/readme sample.pdf"), j(root, "Reports/Plan.pdf"))
    shutil.copy(j(tmp, "videos/Ramkund East/clip1.mp4"), j(root, "Smart City CCTV videos_folderwise/Ramkund East/clip1.mp4"))
    shutil.copy(j(tmp, "videos/Towards Panchavati Karanja_20240724-105947_20240724-110947.mp4"),
                j(root, "videos_distributed/Towards Panchavati Karanja_20240724-105947_20240724-110947.mp4"))
    open(j(root, "Thumbs.db"), "wb").write(b"x")
    shutil.rmtree(tmp)
    return root
