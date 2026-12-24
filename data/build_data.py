"""Cleans the raw Meridian files into the three tables this project protects.

Usage: python build_data.py <folder with the raw csv files>
The raw files come from the meridian-warehouse-tsql repository. All people in them are made up.
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

RAW, OUT = Path(sys.argv[1]), Path(__file__).parent
REGIONS = {"n": "North", "s": "South", "e": "East", "w": "West", "c": "Central", "m": "Central"}


def read(name):
    with open(RAW / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(name, header, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(header)
        out.writerows(rows)
    print(name, len(rows))


def day(text):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(text)


def number(text):
    return float(text.replace("£", "").replace("$", "").replace(",", "") or 0)


stores = {s["store_id"]: s for s in read("stores.csv")}
write("stores.csv", ["store_id", "store_name", "region"], [[s["store_id"], s["store_name"], s["region"]] for s in stores.values()])

customers = {}
for c in read("customers.csv"):
    if c["customer_id"] not in customers and c["email"].strip() and c["region"].strip():
        customers[c["customer_id"]] = [c["customer_id"], f"{c['first_name']} {c['last_name']}", c["email"].strip().lower(),
                                       # Numbers the UK regulator keeps free for fiction
                                       f"07700 900{int(c['customer_id'][1:]) % 1000:03d}", REGIONS[c["region"].strip()[0].lower()]]
write("customers.csv", ["customer_id", "full_name", "email", "phone", "region"], sorted(customers.values()))

cost = {p["product_id"]: number(p["unit_cost"]) for p in read("products.csv")}
orders = {o["order_id"]: o for o in read("orders_2025.csv") if o["customer_id"] in customers}
sales = {}
for x in read("order_lines.csv"):
    o, quantity = orders.get(x["order_id"]), int(x["quantity"] or 0)
    if not o or quantity <= 0 or x["product_id"] not in cost or not cost[x["product_id"]]:
        continue
    net = round(quantity * number(x["unit_price"]) * (1 - number(x["discount_pct"])), 2)
    sales[(x["order_id"], int(x["line_number"]))] = [
        x["order_id"], x["line_number"], day(o["order_date"]), o["store_id"], stores[o["store_id"]]["region"], o["customer_id"],
        x["product_id"], quantity, f"{net:.2f}", f"{quantity * cost[x['product_id']]:.2f}"]
write("sales.csv", ["order_id", "line_number", "order_date", "store_id", "region", "customer_id", "product_id", "quantity",
                    "net_sales", "cost_amount"], [sales[k] for k in sorted(sales)])
