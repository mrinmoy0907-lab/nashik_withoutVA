# Real base data (bundled)

`aoi1.json.gz` (Ramkund / Panchavati, bbox 73.776–73.808 E, 19.995–20.021 N) and `aoi2.json.gz`
(Trimbakeshwar / Kushavarta, bbox 73.518–73.544 E, 19.922–19.944 N) are extracts of the
**Overture Maps** release `2026-09-23.1` (water, land use, infrastructure, road segments, buildings, places).

Refresh with `python tools/fetch_real_data.py [release]` (needs `pyarrow`, reads only the matching row groups from AWS Open Data).

Licences and attribution:
- © OpenStreetMap contributors – ODbL 1.0 (roads, paths, water, land use, places, part of the buildings)
- Overture Maps Foundation – ODbL / CDLA Permissive 2.0
- Google Open Buildings – CC BY 4.0 · Microsoft Global ML Building Footprints – ODbL

Zones, gates, steps, cameras, holding areas and the queue complex are drawn *indicatively* on this base by
`app/realgeo.py` until NTKMA shares the Mela sector plan, ghat survey and ICCC camera register.
Set `KDT_GEOMETRY=synthetic` to use the original fully synthetic demo frame.
