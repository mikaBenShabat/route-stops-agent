import json
from tools import geocode, find_categories, find_stops


def show(title, obj):
    print(f"\n=== {title} ===")
    print(json.dumps(obj, ensure_ascii=False, indent=2))


show("geocode: Rosh HaAyin (English)", geocode("Rosh HaAyin"))
show("geocode: באר שבע (Hebrew)", geocode("באר שבע"))
show("categories containing 'meat'", find_categories("meat"))
show("categories containing 'butcher'", find_categories("butcher"))

result = find_stops("ראש העין", "באר שבע", ["butcher_shop", "meat_wholesaler"])
show("find_stops: Rosh HaAyin -> Be'er Sheva, butchers", result)