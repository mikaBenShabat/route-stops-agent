import geopandas as gpd
from shapely.geometry import Point

gdf = gpd.read_parquet("israel_places.parquet")
if gdf.crs is None:
    gdf = gdf.set_crs(4326)

# Pull the detailed category out of the taxonomy dictionary
gdf["category"] = gdf["taxonomy"].apply(
    lambda t: t.get("primary") if t is not None else None
)

# Meat-related places by detailed category
meat = gdf[gdf["category"].fillna("").str.contains("butcher|meat")]
print("Meat-related places:", len(meat))
print("\nDetailed categories:")
print(meat["category"].value_counts())
print("\nWhich basic_category they fall under:")
print(meat["basic_category"].value_counts())

# Within 5 km of Rosh HaAyin
center = gpd.GeoSeries([Point(34.956, 32.095)], crs=4326).to_crs(2039).iloc[0]
meat_m = meat.to_crs(2039)
near = meat_m[meat_m.distance(center) <= 5000]
print("\nMeat places within 5 km of Rosh HaAyin:", len(near))
print(near[["category", "confidence"]])