# Data folders

Copy real data into the sub-folders below (they are created on the first start). The portal reads them by itself on every
start, or when you click **Data ▸ Data Folders ▸ Read folders again**. Files are never changed or moved. Nothing in this
folder is committed to git.

```
kumbh_data/
  map_layers/
    boundaries/      Mela, city and sector boundaries
    ghats_river/     ghat outlines, steps, river edge
    holding_areas/   holding areas
    parking/         outer / inner parking
    roads_routes/    roads, shuttle and pilgrim routes
    utilities/       water, sewer, storm-water drains, electric, toilets
    flood/           flood lines
    buildings/       building footprints
    other/           any other map layer
  cameras/           camera lists: Excel / CSV with a name column + latitude / longitude
  videos/            CCTV clips; camera = file name before "_<date>" or the sub-folder name
  va_counts/         people counts from the VA vendor (CSV: camera, time, count [, area_m2 | density])
  tables/            any other Excel / CSV (rows with latitude / longitude also appear on the map)
  documents/         PDF, Word, images – listed for download
```

| What | Accepted | Notes |
|---|---|---|
| Map layers | KML, KMZ, Shapefile, GeoJSON, GeoPackage | Any coordinate system (converted to WGS 84). A shapefile needs its `.dbf`, `.shx` and `.prj` next to it; without `.prj`, UTM 43 N is assumed. KML colours are kept. CAD (DWG) must be exported to SHP / KML first. |
| Camera lists | .xlsx, .xls, .csv | Latitude / Longitude columns, or one column like `20.0063, 73.7911`; degrees-minutes-seconds also work. The header row is found automatically. |
| Videos | MP4, AVI, MKV, MOV, TS, DAV … | Matched to the camera list by name (or pick the camera / click the map on **CCTV Videos**). The first 4 located cameras are counted automatically (`KDT_AUTO_VIDEO_FEEDS`). Formats the browser cannot play are shown frame by frame. |
| VA counts | CSV / .xlsx | Replayed one row per camera every 30 s of twin time; counts ÷ ground seen = density on every map. |

**Map layers change the twin itself, not only the maps.** The portal checks the folders every 15 s (`KDT_INBOX_WATCH`);
a file added, changed or removed is picked up without a restart, and every open map refreshes. Shapes are matched by
their name (the KML placemark name, or a name column in a shapefile):

| Name of the shape | Folder | What changes |
|---|---|---|
| `Outer Parking`, `Inner Parking` | parking | M0 / M1 / M2 corridor (the chain model is rebuilt) |
| `MSRTC shuttle route`, `… alternate shuttle route`, `NH approach`, `Pedestrian / walking route`, `Egress route` | roads_routes | M0 corridor routes and bus travel times |
| `J0` … `J4`, `FOB`, `River crossing`, `Pontoon` (points) | roads_routes | M0 junctions and crossings |
| A twin zone's name or id, e.g. `Holding Area S1 (Tapovan maidan)`, `HA-S1`, `Kapila Sangam Ghat` | holding_areas, ghats_river | the zone outline → area, safe capacity, cameras, M0 / M1 |
| A parking lot's name, e.g. `Panchavati Parking` | parking | the parking lot outline |
| Any other name (polygon) | holding_areas, ghats_river | a new **Draft** zone; the zone in-charge confirms it in Zone Management |

Removing the file puts the original outline back. **Data Folders → Used in the twin** lists what was applied.

Where it is used: map layers appear in the **Layers** menu of every map and in the Overview GIS panel; counted videos and
VA counts drive the crowd density (heat map, zone density, alerts); **Data Sources** shows which twin datasets now come from
department data.

The folder location can be changed with the `KDT_INBOX` environment variable (e.g. `set KDT_INBOX=D:\kumbh_data` before
`run.bat`). With Docker, set `KDT_INBOX_HOST` to the folder on the host.
