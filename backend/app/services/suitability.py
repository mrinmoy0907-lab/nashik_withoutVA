"""UC-01 Site suitability of temporary infrastructure: weighted overlay (AHP-style weights) of factor
maps on a 20 m grid; distances to ghats / hospitals measured on the walking network; exclusions;
best-location search with minimum area and spacing."""
import math
import random

import networkx as nx
import numpy as np
import shapely
from shapely.geometry import Point, box
from shapely.ops import unary_union

from ..geo import gj, from_gj, to_ll

CELL = 20.0
PRESETS = {
    "medical_camp": {"slope": 15, "flood": 20, "road": 25, "ghat": 20, "hospital": 20},
    "holding_area": {"slope": 15, "flood": 15, "road": 10, "ghat": 40, "hospital": 20},
    "toilet_block": {"slope": 10, "flood": 25, "road": 15, "ghat": 40, "hospital": 10},
    "tent_city": {"slope": 25, "flood": 30, "road": 25, "ghat": 10, "hospital": 10},
}
FACTOR_LABELS = {"slope": "Flat ground (slope from DTM)", "flood": "Away from flood / river edge", "road": "Road access",
                 "ghat": "Walk distance to ghats", "hospital": "Walk time to hospital"}


def dtm(x, y):
    """Synthetic terrain (m above MSL) standing in for the drone DTM."""
    return 565 + 0.012 * np.abs(y) + 6 * np.sin(x / 180) * np.cos(y / 220) + 3 * np.sin(x / 70 + y / 90)


def private_parcels(world):
    rng = random.Random(99)
    out = []
    for _ in range(9):
        x, y = rng.uniform(-900, 900), rng.choice([1, -1]) * rng.uniform(250, 650)
        out.append(box(x - 80, y - 55, x + 80, y + 55))
    return out


def _grid(world, aoi):
    geoms = [g for zid, g in world.zone_geom.items() if world.d["zones"][zid]["aoi"] == aoi]
    minx, miny, maxx, maxy = unary_union(geoms).buffer(500).bounds
    xs = np.arange(minx, maxx, CELL) + CELL / 2
    ys = np.arange(miny, maxy, CELL) + CELL / 2
    return np.meshgrid(xs, ys)


def run(world, facility="medical_camp", weights=None, exclusions=None, n_sites=5, min_area=2000, min_spacing=150, aoi="AOI-1"):
    w = dict(PRESETS.get(facility, PRESETS["medical_camp"]))
    if weights:
        w.update({k: float(v) for k, v in weights.items() if k in w})
    tot = sum(w.values()) or 1
    w = {k: v / tot for k, v in w.items()}
    exclusions = exclusions if exclusions is not None else ["river_buffer", "heritage", "private"]
    X, Y = _grid(world, aoi)
    xs, ys = X.ravel(), Y.ravel()
    pts = shapely.points(xs, ys)
    # factors (0..1, higher = better)
    from . import opendata
    terrain_src = "Synthetic DTM (SIM)"
    z = dtm(X, Y)
    if opendata.terrain_ready(world, aoi):
        zr = opendata.elevation_xy(X, Y)
        if np.isfinite(zr).all():
            z, terrain_src = zr, opendata.TERRAIN["name"]
    gy, gx = np.gradient(z, CELL)
    slope_pct = np.hypot(gx, gy).ravel() * 100
    f_slope = 1 - np.clip(slope_pct / 8, 0, 1)
    river = unary_union(world.water)
    d_river = shapely.distance(river, pts)
    f_flood = np.clip((d_river - 40) / 220, 0, 1)
    veh = unary_union([world.edge_line[e] for e, d in world.edges.items() if d.get("vehicle") and d["kind"] != "highway"])
    d_road = shapely.distance(veh, pts)
    f_road = 1 - np.clip(d_road / 300, 0, 1)
    # network distances (walking) from ghats and hospitals
    def net_dist(sources):
        dist = nx.multi_source_dijkstra_path_length(world.G, sources, weight="length")
        ids = [n for n in world.node_ids if n in dist]
        arr = np.array([world.node_point(n) for n in ids])
        dv = np.array([dist[n] for n in ids])
        # cell -> network: straight line to one of the 16 nearest network nodes, then along the network
        from scipy.spatial import cKDTree
        d, j = cKDTree(arr).query(np.column_stack([xs, ys]), k=min(16, len(ids)))
        out = (d + dv[j]).min(axis=1) if d.ndim == 2 else d + dv[j]
        return out
    ghat_nodes = set()
    for zid, zz in world.d["zones"].items():
        if zz["type"] == "ghat" and zz["aoi"] == aoi:
            c = world.zone_geom[zid].centroid
            ghat_nodes.add(world.nearest_node(c.x, c.y))
    hosp_nodes = set()
    for f in world.d["facilities"].values():
        if f["type"] == "hospital":
            p = from_gj(f["geometry"])
            hosp_nodes.add(world.nearest_node(p.x, p.y))
    d_ghat = net_dist(ghat_nodes)
    d_hosp = net_dist(hosp_nodes)
    f_ghat = 1 - np.clip(d_ghat / 1500, 0, 1)
    f_hosp = 1 - np.clip(d_hosp / 2500, 0, 1)
    factors = {"slope": f_slope, "flood": f_flood, "road": f_road, "ghat": f_ghat, "hospital": f_hosp}
    score = sum(w[k] * factors[k] for k in w)
    # eligibility: open land only, exclusions
    blocked = [river] + world.buildings
    blocked += [g for zid, g in world.zone_geom.items() if world.d["zones"][zid]["type"] in ("ghat", "plaza", "queue", "temple")]
    blocked += [from_gj(p["geometry"]) for p in world.d["parking"].values()]
    blocked += [from_gj(t["geometry"]) for t in world.d["temp_assets"].values() if t["type"] in ("camp",) or t.get("status") == "Planned"]
    blocked += [world.edge_line[e].buffer(max(d["width"] / 2, 2)) for e, d in world.edges.items() if d["kind"] != "highway"]
    excl_geoms = {}
    if "river_buffer" in exclusions:
        excl_geoms["river_buffer"] = river.buffer(60)
    if "heritage" in exclusions:
        excl_geoms["heritage"] = unary_union([from_gj(l["geometry"]).buffer(50) for l in world.d["layers"].values()
                                              if l["layer"] == "buildings" and l.get("use") == "temple"])
    if "private" in exclusions:
        excl_geoms["private"] = unary_union(private_parcels(world))
    tree = shapely.STRtree([g for g in blocked + list(excl_geoms.values()) if g is not None and not g.is_empty])
    hit = tree.query(shapely.box(xs - CELL / 2, ys - CELL / 2, xs + CELL / 2, ys + CELL / 2), predicate="intersects")[0]
    eligible = np.ones(len(xs), bool)
    eligible[hit] = False
    score = np.where(eligible, score, np.nan)
    S = score.reshape(X.shape)
    E = eligible.reshape(X.shape).astype(float)
    # window search (k × k cells covering min_area)
    k = max(1, int(math.ceil(math.sqrt(min_area) / CELL)))
    Sz = np.nan_to_num(S)
    cs = np.pad(Sz.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    ce = np.pad(E.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    H, W = S.shape
    cand = []
    for i in range(H - k + 1):
        for j in range(W - k + 1):
            ne = ce[i + k, j + k] - ce[i, j + k] - ce[i + k, j] + ce[i, j]
            if ne < k * k:
                continue
            m = (cs[i + k, j + k] - cs[i, j + k] - cs[i + k, j] + cs[i, j]) / (k * k)
            cand.append((m, i, j))
    cand.sort(reverse=True)
    sites = []
    for m, i, j in cand:
        cx = X[i, j] - CELL / 2 + k * CELL / 2
        cy = Y[i, j] - CELL / 2 + k * CELL / 2
        if any(math.hypot(cx - s["x"], cy - s["y"]) < min_spacing for s in sites):
            continue
        idx = (np.arange(i, i + k)[:, None] * W + np.arange(j, j + k)[None, :]).ravel()
        g = box(cx - k * CELL / 2, cy - k * CELL / 2, cx + k * CELL / 2, cy + k * CELL / 2)
        lon, lat = to_ll(cx, cy)
        sites.append({"rank": len(sites) + 1, "x": cx, "y": cy, "lon": lon, "lat": lat, "score": round(float(m) * 100, 1),
                      "area_m2": int(k * k * CELL * CELL), "geometry": gj(g),
                      "breakdown": {f: round(float(np.mean(factors[f][idx])) * 100, 0) for f in factors},
                      "dist_road_m": round(float(np.mean(d_road[idx])), 0), "walk_to_ghat_m": round(float(np.mean(d_ghat[idx])), 0),
                      "hospital_walk_min": round(float(np.mean(d_hosp[idx])) / 1.2 / 60, 1)})
        if len(sites) >= n_sites:
            break
    # classes for the suitability map (quantiles of eligible scores)
    valid = score[~np.isnan(score)]
    feats = []
    if len(valid):
        q1, q2 = np.quantile(valid, [0.4, 0.75])
        for cls, mask in (("High", score >= q2), ("Medium", (score >= q1) & (score < q2)), ("Low", score < q1)):
            mask = np.nan_to_num(mask, nan=0).astype(bool)
            if mask.any():
                g = unary_union(shapely.box(xs[mask] - CELL / 2, ys[mask] - CELL / 2, xs[mask] + CELL / 2, ys[mask] + CELL / 2)).simplify(2)
                feats.append({"type": "Feature", "geometry": gj(g), "properties": {"class": cls}})
    excl = [{"type": "Feature", "geometry": gj(g), "properties": {"exclusion": k}} for k, g in excl_geoms.items() if not g.is_empty]
    return {"terrain_source": terrain_src, "facility": facility, "weights_pct": {k: round(v * 100, 1) for k, v in w.items()}, "factor_labels": FACTOR_LABELS,
            "sites": sites, "map": {"type": "FeatureCollection", "features": feats},
            "exclusions": {"type": "FeatureCollection", "features": excl}, "cells": int(len(xs)), "eligible_cells": int(eligible.sum()),
            "network_distances": True}


def publish(world, facility, sites, valid_from, valid_to, user):
    out = []
    for s in sites:
        aid = world.next_id("TA-PLAN", 3)
        t = {"id": aid, "name": f"Planned {facility.replace('_', ' ')} #{s['rank']}", "type": facility, "geometry": s["geometry"],
             "valid_from": valid_from, "valid_to": valid_to, "status": "Planned", "decision": None, "restoration": None,
             "layer": "temporary", "score": s["score"], "history": [{"time": world.iso(), "text": f"Published as Planned by {user['id']}"}]}
        world.save("temp_assets", t)
        out.append(aid)
    return out
