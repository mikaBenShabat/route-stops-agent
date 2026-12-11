import geopandas as gpd
from sqlalchemy import create_engine, text

# ---------- Extract ----------
gdf = gpd.read_parquet("israel_places.parquet")
if gdf.crs is None:
    gdf = gdf.set_crs(4326)
print("Read", len(gdf), "places")

# ---------- Transform ----------
def get(d, key):
    """Safe get from a dictionary (returns None if it's not a dict)."""
    return d.get(key) if isinstance(d, dict) else None

def first(x):
    """First item of a list, or None if empty/missing."""
    try:
        return x[0] if x is not None and len(x) > 0 else None
    except TypeError:
        return None

clean = gpd.GeoDataFrame({
    "id": gdf["id"],
    "name": gdf["names"].apply(lambda n: get(n, "primary")),
    "category": gdf["taxonomy"].apply(lambda t: get(t, "primary")),
    "basic_category": gdf["basic_category"],
    "confidence": gdf["confidence"],
    "phone": gdf["phones"].apply(first),
    "website": gdf["websites"].apply(first),
    "brand": gdf["brand"].apply(lambda b: get(get(b, "names"), "primary")),
    "address": gdf["addresses"].apply(lambda a: get(first(a), "freeform")),
    "operating_status": gdf["operating_status"],
}, geometry=gdf.geometry, crs=gdf.crs)
clean = clean.to_crs(4326)
print("Example after cleaning:")
print(clean.iloc[0])

# ---------- Load ----------
engine = create_engine("postgresql+psycopg2://postgres:postgres@127.0.0.1:5433/gis")
clean.to_postgis("overture_places", engine, if_exists="replace", index=False, chunksize=10000)

with engine.begin() as conn:
    conn.execute(text(
        "CREATE INDEX IF NOT EXISTS overture_places_geom_idx "
        "ON overture_places USING GIST (geometry);"
    ))

print("Done! Loaded", len(clean), "places into overture_places")