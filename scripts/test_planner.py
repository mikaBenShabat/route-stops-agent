import json
from tools import find_categories, plan_errands


def show(title, obj):
    print(f"\n=== {title} ===")
    print(json.dumps(obj, ensure_ascii=False, indent=2))


# First, check the exact category names
show("categories containing 'pharm'", find_categories("pharm"))
show("categories containing 'gas'", find_categories("gas"))

# Then plan: meat + pharmacy + gas, Rosh HaAyin -> Be'er Sheva
plan = plan_errands(
    "ראש העין",
    "באר שבע",
    [["butcher_shop", "meat_wholesaler"], ["pharmacy"], ["gas_station"]],
)
show("plan_errands", plan)