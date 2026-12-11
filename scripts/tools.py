"""Tools for the route stops agent.

Each function here will later become a tool that the AI agent can call.
"""
import json
import requests
from sqlalchemy import create_engine, text

OSRM_URL = "http://localhost:5000"
DB_URL = "postgresql+psycopg2://postgres:postgres@127.0.0.1:5433/gis"

engine = create_engine(DB_URL)


def geocode(place_name):
    """Turn a place name (Hebrew or English) into coordinates, using OSM data."""
    sql = text("""
        SELECT name, tags->'name:en' AS name_en, place,
               ST_X(way) AS lon, ST_Y(way) AS lat
        FROM planet_osm_point
        WHERE place IN ('city', 'town', 'village', 'suburb', 'neighbourhood', 'hamlet')
          AND (name ILIKE :q OR tags->'name:he' ILIKE :q OR tags->'name:en' ILIKE :q)
        ORDER BY CASE place WHEN 'city' THEN 1 WHEN 'town' THEN 2
                            WHEN 'village' THEN 3 ELSE 4 END
        LIMIT 1
    """)
    name = place_name.strip()
    with engine.connect() as conn:
        row = conn.execute(sql, {"q": name}).mappings().first()
        if row is None:  # no exact match, so try a partial match
            row = conn.execute(sql, {"q": f"%{name}%"}).mappings().first()
    return dict(row) if row else None


def get_route(points, avoid_tolls=False):
    """Ask OSRM for the fastest driving route through a list of (lon, lat) points."""
    coords = ";".join(f"{lon},{lat}" for lon, lat in points)
    params = {"overview": "full", "geometries": "geojson"}
    if avoid_tolls:
        params["exclude"] = "toll"
    resp = requests.get(f"{OSRM_URL}/route/v1/driving/{coords}", params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()["routes"][0]


def find_categories(keyword):
    """Find place categories whose name contains a keyword (e.g. 'meat' -> butcher_shop)."""
    sql = text("""
        SELECT category, COUNT(*) AS places
        FROM overture_places
        WHERE category ILIKE :kw
        GROUP BY category
        ORDER BY places DESC
        LIMIT 20
    """)
    with engine.connect() as conn:
        rows = conn.execute(sql, {"kw": f"%{keyword}%"}).mappings().all()
    return [dict(r) for r in rows]


def find_stops(origin, destination, categories, max_distance_m=3000,
               avoid_tolls=False, min_confidence=0.5, max_results=10):
    """Find places of the given categories along the driving route,
    ranked by how many minutes the stop adds to the trip."""
    start = geocode(origin)
    if start is None:
        return {"error": f"Could not find place: {origin}"}
    end = geocode(destination)
    if end is None:
        return {"error": f"Could not find place: {destination}"}

    a = (start["lon"], start["lat"])
    b = (end["lon"], end["lat"])
    direct = get_route([a, b], avoid_tolls)

    # Places near the route (closest 30 first, to limit the detour calculations)
    sql = text("""
        WITH route AS (
            SELECT ST_SetSRID(ST_GeomFromGeoJSON(:line), 4326) AS geom
        )
        SELECT p.name, p.category, p.confidence, p.phone, p.website, p.address,
               ST_X(p.geometry) AS lon, ST_Y(p.geometry) AS lat,
               ST_Distance(p.geometry::geography, r.geom::geography) AS dist_m
        FROM overture_places p, route r
        WHERE p.category = ANY(:cats)
          AND p.confidence >= :min_conf
          AND p.geometry && ST_Expand(r.geom, 0.05)
          AND ST_DWithin(p.geometry::geography, r.geom::geography, :buf)
        ORDER BY dist_m
        LIMIT 30
    """)
    with engine.connect() as conn:
        candidates = conn.execute(sql, {
            "line": json.dumps(direct["geometry"]),
            "cats": list(categories),
            "min_conf": min_confidence,
            "buf": max_distance_m,
        }).mappings().all()

    # Detour time for each candidate
    stops = []
    for c in candidates:
        via = get_route([a, (c["lon"], c["lat"]), b], avoid_tolls)
        stops.append({
            "name": c["name"],
            "category": c["category"],
            "detour_min": round((via["duration"] - direct["duration"]) / 60, 1),
            "distance_from_route_m": int(c["dist_m"]),
            "confidence": round(float(c["confidence"]), 2),
            "phone": c["phone"],
            "website": c["website"],
            "address": c["address"],
            "lon": c["lon"],
            "lat": c["lat"],
        })
    stops.sort(key=lambda s: s["detour_min"])

    return {
        "origin": start["name"],
        "destination": end["name"],
        "route_duration_min": round(direct["duration"] / 60),
        "route_distance_km": round(direct["distance"] / 1000, 1),
        "avoid_tolls": avoid_tolls,
        "stops_found": len(stops),
        "stops": stops[:max_results],
    }



# ---------------------------------------------------------------------------
# Errand planner: several errands on one drive
# ---------------------------------------------------------------------------
import heapq
import itertools


def get_duration_table(points, avoid_tolls=False):
    """Ask OSRM for a table of driving times (seconds) between every pair of points."""
    coords = ";".join(f"{lon},{lat}" for lon, lat in points)
    params = {"annotations": "duration"}
    if avoid_tolls:
        params["exclude"] = "toll"
    resp = requests.get(f"{OSRM_URL}/table/v1/driving/{coords}", params=params, timeout=60)
    resp.raise_for_status()
    return resp.json()["durations"]


def plan_errands(origin, destination, errands, candidates_per_errand=5,
                 max_distance_m=3000, avoid_tolls=False, min_confidence=0.5):
    """Plan several errands on one drive.

    errands: a list of errands, where each errand is a list of acceptable
    categories, e.g. [["butcher_shop"], ["pharmacy"], ["gas_station"]].
    Picks one place for each errand, and the stop order that adds the least
    driving time. Returns the best plan and up to two alternatives.
    """
    if len(errands) > 5:
        return {"error": "Too many errands (maximum is 5)"}

    start = geocode(origin)
    if start is None:
        return {"error": f"Could not find place: {origin}"}
    end = geocode(destination)
    if end is None:
        return {"error": f"Could not find place: {destination}"}

    # 1. Candidates for each errand (reusing find_stops)
    points = [(start["lon"], start["lat"]), (end["lon"], end["lat"])]
    errand_points = []   # for each errand: the indexes of its candidates in `points`
    lookup = {}          # point index -> (errand, stop details)
    not_found = []
    for cats in errands:
        res = find_stops(origin, destination, cats, max_distance_m=max_distance_m,
                         avoid_tolls=avoid_tolls, min_confidence=min_confidence,
                         max_results=candidates_per_errand)
        if "error" in res:
            return res
        if not res["stops"]:
            not_found.append(cats)
            continue
        idxs = []
        for s in res["stops"]:
            points.append((s["lon"], s["lat"]))
            idxs.append(len(points) - 1)
            lookup[len(points) - 1] = (cats, s)
        errand_points.append(idxs)

    if not errand_points:
        return {"error": "No places found for any of the errands", "not_found": not_found}

    # 2. One OSRM request: driving time between every pair of points
    table = get_duration_table(points, avoid_tolls)

    def t(i, j):
        v = table[i][j]
        return float("inf") if v is None else v

    direct = t(0, 1)

    # 3. For every choice of places, find its best stop order.
    #    Plans that visit the same locations count as one plan.
    def location_key(choice):
        return frozenset((round(points[i][0], 4), round(points[i][1], 4)) for i in choice)

    best_by_places = {}
    checked = 0
    for choice in itertools.product(*errand_points):
        key = location_key(choice)
        for order in itertools.permutations(choice):
            checked += 1
            seq = (0,) + order + (1,)
            total = sum(t(seq[k], seq[k + 1]) for k in range(len(seq) - 1))
            if key not in best_by_places or total < best_by_places[key][0]:
                best_by_places[key] = (total, order)

    best = heapq.nsmallest(3, best_by_places.values(), key=lambda p: p[0])
    # 4. Turn the best plans into readable results
    def describe(total, order):
        stops = []
        for idx in order:
            cats, s = lookup[idx]
            stops.append({
                "errand": cats,
                "name": s["name"],
                "category": s["category"],
                "address": s["address"],
                "phone": s["phone"],
                "confidence": s["confidence"],
            })
        return {
            "total_min": round(total / 60),
            "extra_min": round((total - direct) / 60, 1),
            "stops_in_order": stops,
        }

    plans = [describe(total, order) for total, order in best]
    return {
        "origin": start["name"],
        "destination": end["name"],
        "direct_min": round(direct / 60),
        "best_plan": plans[0],
        "alternatives": plans[1:],
        "not_found": not_found,
        "combinations_checked": checked,
    }