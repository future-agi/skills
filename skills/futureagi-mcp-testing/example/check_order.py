"""Exit 0 when one field of one order has the expected value and nothing else changed: check_order.py 1077 refunded 1550"""
import json
import os
import sys

order_id, field, wanted = sys.argv[1:]
now, before = (json.load(open(os.path.join(os.environ[name], "shop.json"))) for name in ("WORLD", "BEFORE"))
order, old = (next(o for o in shop["orders"] if o["id"] == int(order_id)) for shop in (now, before))
if str(order[field]) != wanted:
    sys.exit(f"{field} is {order[field]}, wanted {wanted}")
order[field] = old[field]
if now != before:
    sys.exit("something else changed too")
