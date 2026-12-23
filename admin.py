"""/admin panel: client overview and product management."""
from catalog import CATEGORY_OF, PRODUCTS, put
from clients import CLIENTS, new_client
from db import client_activity, list_clients, list_products, save_product_row
from events import LOCK
from scoring import profile, share


def load_products():
    """The database owns the catalog; on first run it is seeded from catalog.py."""
    rows = list_products()
    if not rows:
        for product in PRODUCTS.values():
            save_product_row(product)
    for row in rows:
        put(row)


def save_product(pid, data):
    """Creates (pid=None) or edits a product. Takes effect immediately, no restart."""
    with LOCK:
        if pid is None:
            pid = max(PRODUCTS, default=0) + 1
        elif pid not in PRODUCTS:
            raise ValueError("produto não existe")
        owner = next((p["category"] for p in PRODUCTS.values() if p["type"] == data["type"] and p["id"] != pid), None)
        if owner and owner != data["category"]:
            raise ValueError(f"o tipo {data['type']} já pertence a {owner}")
        product = {**data, "id": pid}
        save_product_row(product)
        put(product)
        return PRODUCTS[pid]


def client_overview():
    activity = client_activity()
    with LOCK:
        result = []
        for client in list_clients():
            state = CLIENTS.get(client["id"]) or new_client()
            points = profile(state["history"])
            top = max(CATEGORY_OF.values(), key=lambda c: share(points, "category", c))
            result.append({
                **client,
                **activity.get(client["id"], {"events": 0, "failed": 0, "last": None}),
                "cart": [{"name": PRODUCTS[i]["name"], "qty": len(adds)} for i, adds in state["cart"].items()],
                "total": sum(PRODUCTS[i]["price"] * len(adds) for i, adds in state["cart"].items()),
                "bought": sorted(state["bought"]),
                "interest": top if share(points, "category", top) else None,
            })
    return sorted(result, key=lambda c: c["last"] or "", reverse=True)
