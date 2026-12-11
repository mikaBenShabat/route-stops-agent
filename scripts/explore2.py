import geopandas as gpd
from shapely.geometry import Point

gdf = gpd.read_parquet("israel_places.parquet")
if gdf.crs is None:
    gdf = gdf.set_crs(4326)

# 1. Top 30 categories
print("Top 30 categories:")
print(gdf["basic_category"].value_counts().head(30))

# 2. Meat-related places
meat = gdf[gdf["basic_category"].fillna("").str.contains("butcher|meat")]
print("\nMeat-related places:", len(meat))
print(meat["basic_category"].value_counts())

# 3. Meat places within 5 km of Rosh HaAyin
# EPSG:2039 = Israeli grid, measured in meters
center = gpd.GeoSeries([Point(34.956, 32.095)], crs=4326).to_crs(2039).iloc[0]
meat_m = meat.to_crs(2039)
near = meat_m[meat_m.distance(center) <= 5000]
print("\nMeat places within 5 km of Rosh HaAyin:", len(near))

# 4. How confident is Overture?
print("\nConfidence summary:")
print(gdf["confidence"].describe())