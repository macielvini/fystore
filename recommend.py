"""Recommendation blocks and their reasons. Scoring lives in scoring.py."""
from catalog import CATEGORIES, COMPLEMENTS, PRODUCTS
from clients import CLIENTS, VERBS, new_client
from scoring import complements_of, profile, score, share


def reason(p, state, points):
    for source in sorted(state["bought"]):
        if p["type"] in COMPLEMENTS.get(source, []):
            return f"complemento de {source}, que você comprou"
    for event in reversed(state["history"]):
        if event["action"] in VERBS and event["tags"].get("type") == p["type"]:
            return f"porque você {VERBS[event['action']]} {p['type']}"
    if share(points, "category", p["category"]):
        return f"porque você se interessa por {p['category']}"
    if share(points, "brand", p["brand"]):
        return f"porque você gosta da marca {p['brand']}"
    if share(points, "band", p["band"]):
        return f"porque está na sua faixa de preço ({p['band']})"
    return f"popular em {p['category']}"


def rec(p, why):
    return {"id": p["id"], "reason": why}


def home(state, points, pool):
    popular = sorted(pool, key=lambda p: -p["pop"])
    if not state["history"]:
        return [rec(p, f"popular em {c}") for c in CATEGORIES
                for p in [p for p in popular if p["category"] == c][:2]]

    comp = complements_of(state["bought"])
    chosen, per_type = [], {}

    def take(p):
        if p in chosen or per_type.get(p["type"], 0) >= 4:
            return False
        per_type[p["type"]] = per_type.get(p["type"], 0) + 1
        chosen.append(p)
        return True

    for p in sorted(popular, key=lambda p: -score(p, points, comp)):
        if len(chosen) < 8:
            take(p)
    best = len(chosen)

    # discovery: unseen categories or, if none, the least interesting ones
    targets = [c for c in CATEGORIES if not share(points, "category", c)]
    targets = targets or sorted(CATEGORIES, key=lambda c: share(points, "category", c))
    queues = [[p for p in popular if p["category"] == c] for c in targets]
    queues.sort(key=lambda q: -q[0]["pop"] if q else 0)
    discovery = [q[i] for i in range(max(map(len, queues), default=0)) for q in queues if i < len(q)]  # alternates categories
    for p in discovery:
        if len(chosen) < best + 2:
            take(p)

    return [rec(p, reason(p, state, points) if i < best else f"descoberta: popular em {p['category']}")
            for i, p in enumerate(chosen)]


def complement_block(sources, pool, points, limit, why):
    """Complements of the types in `sources`, alternating between complement types."""
    queues = []
    for source in sorted(sources):
        for kind in COMPLEMENTS.get(source, []):
            queue = sorted((p for p in pool if p["type"] == kind), key=lambda p: -score(p, points, set()))
            queues.append([rec(p, why.format(source)) for p in queue])
    found = {}
    for i in range(max(map(len, queues), default=0)):
        for queue in queues:
            if i < len(queue):
                found.setdefault(queue[i]["id"], queue[i])
    return list(found.values())[:limit]


def recommend(client, current=None):
    state = CLIENTS.get(client) or new_client()
    points = profile(state["history"])
    pool = [p for p in PRODUCTS.values()
            if p["stock"] and p["id"] not in state["cart"] and p["type"] not in state["bought"]]
    in_cart = {PRODUCTS[i]["type"] for i in state["cart"]}
    blocks = {
        "home": home(state, points, pool),
        "with_cart": complement_block(in_cart, pool, points, 3, "combina com {} no seu carrinho"),
        "after_buy": complement_block(state["bought"], pool, points, 5, "complemento de {}, que você comprou"),
        "similar": [], "goes_with": [],
    }
    if current in PRODUCTS:
        seen = PRODUCTS[current]
        similar = sorted((p for p in pool if p["type"] == seen["type"] and p["id"] != current),
                         key=lambda p: abs(p["price"] - seen["price"]))
        blocks["similar"] = [rec(p, f"parecido com {seen['name']}") for p in similar]
        blocks["goes_with"] = complement_block([seen["type"]], pool, points, 5, "combina com {}, que você está vendo")

    cart = [{"id": i, "qty": len(adds)} for i, adds in state["cart"].items()]
    return {
        "blocks": blocks,
        "cart": cart,
        "total": sum(PRODUCTS[i["id"]]["price"] * i["qty"] for i in cart),
        "interest": {c: share(points, "category", c) for c in CATEGORIES},
        "points": [{"dim": d, "value": v, "points": round(n, 2)}
                   for (d, v), n in sorted(points.items(), key=lambda kv: -kv[1])],
    }
