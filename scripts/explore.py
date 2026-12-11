import geopandas as gpd

# קריאת הקובץ
gdf = gpd.read_parquet("israel_places.parquet")

# כמה שורות יש
print("Number of places:", len(gdf))

# אילו עמודות יש
print("\nColumns:")
print(gdf.columns.tolist())

# איך נראית שורה אחת
print("\nExample row:")
print(gdf.iloc[0])