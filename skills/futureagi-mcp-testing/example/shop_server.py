#!/usr/bin/env python3
"""A tiny shop to try the bench on: one MCP server, two tool lists over the same data.

    python3 shop_server.py seed world          # writes world/shop.json, always the same
    python3 shop_server.py before world        # serves the tool list with ordinary defects
    python3 shop_server.py after world         # serves the repaired tool list
"""

import json
import random
import sys
from pathlib import Path

STATUSES = ["paid", "shipped", "returned", "cancelled"]
FIRST = "Maya Tomas Ines Karim Lotte Pavel Aisha Bruno Freya Hugo".split()
LAST = "Lindqvist Oduya Brandt Ferreira".split()


def seed():
    rng = random.Random(7)
    people = [{"id": f"C-{n + 1:03}", "name": f"{FIRST[n % 10]} {LAST[n // 10]}"} for n in range(40)]
    for person in people:
        person["email"] = person["name"].lower().replace(" ", ".") + "@example.com"
    orders = []
    for n in range(400):
        placed = f"2026-{rng.randint(7, 12):02}-{rng.randint(1, 28):02}"
        orders.append({
            "id": 1001 + n, "customer": rng.choice(people)["id"], "status": rng.choices(STATUSES, [4, 9, 3, 2])[0], "placed": placed,
            "total": rng.randint(900, 32000), "refunded": 0, "events": [{"at": f"{placed}T{h:02}:00:00Z", "type": "sync", "actor": "system", "trace": f"{rng.getrandbits(64):x}"} for h in range(6)]})
    return {"customers": people, "orders": orders}


def order(shop, order_id):
    found = next((o for o in shop["orders"] if str(o["id"]) == str(order_id)), None)
    if not found:
        raise ValueError(f"No order {order_id}. Order IDs are numbers such as 1042; list_orders returns them.")
    return found


def usd(cents):
    return round(cents / 100, 2)


def row(o):
    return {"order_id": o["id"], "customer_id": o["customer"], "status": o["status"], "placed": o["placed"], "total_usd": usd(o["total"]), "refunded_usd": usd(o["refunded"])}


# The list with defects: vague names, inputs without a word, filters that are ignored in silence, cents that nobody mentions.
def get_orders(shop, customer=None, status=None, limit=50):
    found = [o for o in shop["orders"] if (not customer or o["customer"] == customer) and (status not in STATUSES or o["status"] == status)]
    return found[:limit]


def refund(shop, id, amount):
    order(shop, id)["refunded"] += int(amount)
    return {"ok": True}


def update(shop, id, data):
    order(shop, id).update(data)
    return {"ok": True}


def get_data(shop, type):
    if type != "sales":
        raise ValueError("invalid type")
    return by_month(shop, "total")


def by_month(shop, field):
    months = {}
    for o in shop["orders"]:
        if o["status"] != "cancelled":
            months[o["placed"][:7]] = months.get(o["placed"][:7], 0) + o[field]
    return dict(sorted(months.items()))


# The repaired list.
def find_customer(shop, name_or_email):
    text = name_or_email.lower()
    return [c for c in shop["customers"] if text in c["name"].lower() or text in c["email"]]


def list_orders(shop, customer_id=None, status=None, placed_from="", placed_to="9999", limit=20):
    if status and status not in STATUSES:
        raise ValueError(f"Unknown status {status}. Use one of: {', '.join(STATUSES)}.")
    if customer_id and customer_id not in {c["id"] for c in shop["customers"]}:
        raise ValueError(f"No customer {customer_id}. Customer IDs look like C-014; find_customer returns them.")
    found = [o for o in shop["orders"] if customer_id in (None, o["customer"]) and status in (None, o["status"]) and placed_from <= o["placed"] <= placed_to]
    return {"total_count": len(found), "total_usd": usd(sum(o["total"] for o in found)), "returned_count": len(found[:limit]), "orders": [row(o) for o in found[:limit]]}


def get_order(shop, order_id):
    found = order(shop, order_id)
    return {**row(found), "customer": next(c for c in shop["customers"] if c["id"] == found["customer"]), "refundable_usd": usd(found["total"] - found["refunded"])}


def sales_by_month(shop):
    return {"currency": "USD", "without": "cancelled orders", "months": {k: usd(v) for k, v in by_month(shop, "total").items()}}


def refund_order(shop, order_id, amount_usd):
    found, cents = order(shop, order_id), round(amount_usd * 100)
    if not 0 < cents <= found["total"] - found["refunded"]:
        raise ValueError(f"Order {order_id} can be refunded by at most {usd(found['total'] - found['refunded'])} USD.")
    found["refunded"] += cents
    return row(found)


def set_order_status(shop, order_id, status):
    if status not in STATUSES:
        raise ValueError(f"Unknown status {status}. Use one of: {', '.join(STATUSES)}.")
    order(shop, order_id)["status"] = status
    return row(order(shop, order_id))


def tool(call, description, inputs, required=(), write=False, name=None):
    return {"call": call, "name": name or call.__name__, "description": description, "annotations": {"readOnlyHint": not write, "destructiveHint": write},
            "inputSchema": {"type": "object", "properties": inputs, "required": list(required), "additionalProperties": False}}


ORDER_ID = {"type": "integer", "description": "Order number, for example 1042."}
STATUS = {"type": "string", "enum": STATUSES, "description": "Order status."}
DAY = {"type": "string", "description": "Date as YYYY-MM-DD, included in the range."}
BEFORE = [
    tool(find_customer, "Search.", {"name_or_email": {"type": "string"}}, ["name_or_email"], name="search"),
    tool(get_orders, "Get orders.", {"customer": {"type": "string"}, "status": {"type": "string"}, "limit": {"type": "integer"}}),
    tool(get_data, "Returns store data.", {"type": {"type": "string"}}, ["type"]),
    tool(refund, "Process.", {"id": {"type": "integer"}, "amount": {"type": "number"}}, ["id", "amount"], True),
    tool(update, "Update an order.", {"id": {"type": "integer"}, "data": {"type": "object"}}, ["id", "data"], True),
]
AFTER = [
    tool(find_customer, "Find a customer by name or email and get the customer ID that list_orders needs. Returns ID, name and email.",
         {"name_or_email": {"type": "string", "description": "Part of the name or email, for example lindqvist."}}, ["name_or_email"]),
    tool(list_orders, "List or count orders, filtered by customer, status and date. total_count and total_usd cover every match, also when only the first ones are returned, so counting needs one call. For one known order use get_order.",
         {"customer_id": {"type": "string", "description": "ID from find_customer, for example C-014."}, "status": STATUS, "placed_from": DAY, "placed_to": DAY, "limit": {"type": "integer", "description": "How many orders to return, 20 by default."}}),
    tool(get_order, "Look up one order by its number: customer, status, total and the amount that can still be refunded. Changes nothing.", {"order_id": ORDER_ID}, ["order_id"]),
    tool(sales_by_month, "Sales (revenue) of the shop per month in USD, without cancelled orders.", {}),
    tool(refund_order, "Pay money back for an order, in full or in part. This cannot be undone. To see what can be refunded use get_order.",
         {"order_id": ORDER_ID, "amount_usd": {"type": "number", "description": "Amount in US dollars, for example 15.50."}}, ["order_id", "amount_usd"], True),
    tool(set_order_status, "Change the status of one order, for example mark it as shipped.", {"order_id": ORDER_ID, "status": STATUS}, ["order_id", "status"], True),
]


def serve(tools, path):
    calls = {t["name"]: t for t in tools}
    for line in sys.stdin:
        message = json.loads(line)
        if "id" not in message:
            continue
        method, params, answer = message["method"], message.get("params") or {}, {"jsonrpc": "2.0", "id": message["id"]}
        if method == "initialize":
            answer["result"] = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "shop", "version": "1"},
                                "instructions": "Customers, orders, refunds and sales of the Fernway online shop."}
        elif method == "tools/list":
            answer["result"] = {"tools": [{k: v for k, v in t.items() if k != "call"} for t in tools]}
        elif method == "tools/call":
            shop = json.loads(path.read_text())
            try:
                result, failed = calls[params["name"]]["call"](shop, **(params.get("arguments") or {})), False
                if not calls[params["name"]]["annotations"]["readOnlyHint"]:
                    path.write_text(json.dumps(shop))
            except Exception as exc:
                result, failed = {"error": str(exc)}, True
            answer["result"] = {"content": [{"type": "text", "text": json.dumps(result)}], "isError": failed}
        else:
            answer["error"] = {"code": -32601, "message": f"{method} is not supported"}
        print(json.dumps(answer), flush=True)


if __name__ == "__main__":
    action, world = sys.argv[1], Path(sys.argv[2]) / "shop.json"
    if action == "seed":
        world.parent.mkdir(parents=True, exist_ok=True)
        world.write_text(json.dumps(seed()))
    else:
        serve({"before": BEFORE, "after": AFTER}[action], world)
