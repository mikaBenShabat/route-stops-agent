import json
import requests
import pandas as pd
from sqlalchemy import create_engine, text

OSRM = "http://localhost:5000"
DB = "postgresql+psycopg2://postgres:postgres@127.0.0.1:5433/gis"

ORIGIN = (34.956, 32.095)   # Rosh HaAyin (lon, lat)
DEST = (34.791, 31.252)     # Be'er Sheva
CATEGORIES = ["butcher_shop", "meat_wholesaler"]
BUFFER_M = 1000             # search up to 1 km from the route


def get_route(points):
    """Ask OSRM for the fastest route through the given points."""
    coords = ";".join(f"{lon},{lat}" for lon, lat in points)
    resp = requests.get(
        f"{OSRM}/route/v1/driving/{coords}",
        params={"overview": "full", "geometries": "geojson"},
    )
    resp.raise_for_status()
    return resp.json()["routes"][0]


# 1. Direct route
direct = get_route([ORIGIN, DEST])
print(f"Direct route: {direct['duration'] / 60:.0f} min, {direct['distance'] / 1000:.1f} km")

# 2. Places near the route line
engine = create_engine(DB)
sql = text("""
    WITH route AS (
        SELECT ST_SetSRID(ST_GeomFromGeoJSON(:line), 4326) AS geom
    )
    SELECT p.name, p.category, p.confidence, p.phone, p.address,
           ST_X(p.geometry) AS lon, ST_Y(p.geometry) AS lat,
           ROUND(ST_Distance(p.geometry::geography, r.geom::geography)) AS dist_from_route_m
    FROM overture_places p, route r
    WHERE p.category = ANY(:cats)
      AND p.geometry && ST_Expand(r.geom, 0.02)
      AND ST_DWithin(p.geometry::geography, r.geom::geography, :buf)
""")
with engine.connect() as conn:
    candidates = pd.read_sql(sql, conn, params={
        "line": json.dumps(direct["geometry"]),
        "cats": CATEGORIES,
        "buf": BUFFER_M,
    })
print(f"Found {len(candidates)} places within {BUFFER_M} m of the route")

# 3. Detour time for each place
detours = []
for _, row in candidates.iterrows():
    via = get_route([ORIGIN, (row["lon"], row["lat"]), DEST])
    detours.append((via["duration"] - direct["duration"]) / 60)
candidates["detour_min"] = [round(d, 1) for d in detours]

# 4. Sort and save
result = candidates.sort_values("detour_min")
result.to_csv("stops.csv", index=False, encoding="utf-8-sig")
print("\nTop 10 by detour time:")
print(result[["category", "confidence", "dist_from_route_m", "detour_min"]].head(10))
print("\nSaved all results to stops.csv")