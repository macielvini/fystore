"""Scoring algorithm: everything that defines what each action and product is worth.

1. Each action gives points to product tags (POINTS); earlier points decay (DECAY).
2. The share of points per tag, plus popularity and complement, makes the score (WEIGHTS).
"""
from catalog import COMPLEMENTS

DECAY = 0.8  # on each new event, earlier points are multiplied by this
POINTS = {  # action: (points, tags that receive them)
    "view": (1, ("category", "type", "brand", "band")),
    "search": (2, ("category", "type")),
    "add": (3, ("category", "type", "brand", "band")),
    "buy": (5, ("category", "brand")),
}
WEIGHTS = {  # weight of each term in the product score
    "type": 3, "category": 2, "brand": 1, "band": 1,  # share of the client's interest, 0 to 1
    "pop": 0.5,  # product popularity
    "complement": 2,  # complements something already bought
}


def profile(history):
    """Points per tag: {("type", "tênis"): 1.8, ...}."""
    points = {}
    for event in history:
        for tag in points:
            points[tag] *= DECAY
        value, dims = POINTS[event["action"]]
        for dim in dims:
            found = event["tags"].get(dim, [])  # broad search: several categories and no type
            for name in found if isinstance(found, list) else [found]:
                points[(dim, name)] = points.get((dim, name), 0) + value
    return points


def share(points, dim, value):
    """Share (0 to 1) of a dimension's points that belongs to this value."""
    total = sum(v for (d, _), v in points.items() if d == dim)
    return points.get((dim, value), 0) / total if total else 0


def complements_of(kinds):
    return {c for k in kinds for c in COMPLEMENTS.get(k, [])}


def score(p, points, comp):
    """Score of product `p`; `comp` are the types that complement the purchases."""
    return (sum(WEIGHTS[dim] * share(points, dim, p[dim]) for dim in ("type", "category", "brand", "band"))
            + WEIGHTS["pop"] * p["pop"]
            + WEIGHTS["complement"] * (p["type"] in comp))
