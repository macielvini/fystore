"""Event intake: validates, applies, logs and rebuilds profiles."""
import json
import re
import threading
from contextlib import closing

import catalog
from catalog import PRODUCTS, search
from clients import CLIENTS, apply, new_client
from db import connect, ensure_client, list_clients, write_log
from recommend import recommend
from scoring import DECAY, profile


FIELDS = ("product", "current", "term", "position", "origin")
LOCK = threading.Lock()


def replay():
    """Rebuilds profiles from the log (survives restarts and hot reload)."""
    with closing(connect()) as db:
        rows = db.execute("SELECT client, action, request FROM events "
                          "WHERE status = 200 AND action != 'open' ORDER BY id").fetchall()
    for row in rows:
        ensure_client(row["client"])  # events older than client names
        try:
            request = json.loads(row["request"])
            apply(row["client"], row["action"], request.get("product"),
                  request.get("term") or request.get("type"),  # "type": old searches
                  replaying=True)
        except ValueError:
            continue  # event from an older catalog


def validate(client, request):
    if not isinstance(client, str) or not re.fullmatch(r"[a-z0-9-]{8,40}", client):
        raise ValueError("cliente inválido")
    if any(type(request[k]) is not int for k in ("product", "current", "position") if k in request):
        raise ValueError("número inválido")
    if any(not isinstance(request[k], str) or len(request[k]) > 30 for k in ("term", "origin") if k in request):
        raise ValueError("texto inválido")


def history_of(client):
    return (CLIENTS.get(client) or new_client())["history"]


def points_diff(old_history, new_history):
    """What the action did to the points, for the log. `gain` is what it added, net of the decay of earlier points."""
    before, after = profile(old_history), profile(new_history)
    added = max(len(new_history) - len(old_history), 0)  # scoring events; remove/reset add none
    changes = [{"dim": d, "value": v, "before": round(before.get((d, v), 0), 2), "after": round(after.get((d, v), 0), 2),
                "gain": round(after.get((d, v), 0) - before.get((d, v), 0) * DECAY ** added, 2) if added else 0}
               for d, v in before.keys() | after.keys()]
    return sorted((c for c in changes if c["gain"] > 0 or c["before"] != c["after"]),
                  key=lambda c: (-c["gain"], c["dim"], c["value"]))


def handle(body):
    """API entry point: validates, applies, logs and returns the storefront."""
    client, action = body.get("client"), body.get("action")
    request = {k: body[k] for k in FIELDS if body.get(k) is not None}
    with LOCK:
        try:
            validate(client, request)
            before = list(history_of(client))  # copy: apply mutates the list
            if action != "open":
                apply(client, action, request.get("product"), request.get("term"))
        except ValueError as e:
            write_log(client, action, 400, request, {"error": str(e)})
            raise
        ensure_client(client)
        result = recommend(client, request.get("current"))
        if action == "search":
            result["results"] = search(request["term"])
        write_log(client, action, 200, request, {"points": points_diff(before, history_of(client)), "shown": [
            {"block": block, "position": i, "product": item["id"], "name": PRODUCTS[item["id"]]["name"]}
            for block, items in result["blocks"].items() for i, item in enumerate(items)]})
    return {**result, "clients": list_clients(), "revision": catalog.revision}
