"""The 7 steps of the demo script, plus filters, scoring and validation."""
import tempfile
from pathlib import Path

import admin
import catalog
import clients
import db
import events
import recommend
import scoring

db.DB = Path(tempfile.mkdtemp()) / "events.db"  # keeps the real database clean
P = catalog.PRODUCTS
ME, OTHER = "cliente-um", "cliente-dois"


def ids(kind):
    return [i for i, p in P.items() if p["type"] == kind]


def do(action, product=None, client=ME, **extra):
    result = events.handle({"client": client, "action": action, "product": product, **extra})
    state = clients.CLIENTS.get(client) or clients.new_client()
    assert client in {c["id"] for c in result.pop("clients")}  # changes with every new client
    for name, items in result["blocks"].items():  # nothing filtered out shows up, everything has a reason
        for item in items:
            p = P[item["id"]]
            assert p["stock"] and p["id"] not in state["cart"] and p["type"] not in state["bought"], (name, p)
            assert item["reason"], (name, p)
    return result


def home(result):
    return [P[r["id"]] for r in result["blocks"]["home"]]


assert len(P) == 60 and len(catalog.CATEGORIES) == 5 and len(catalog.CATEGORY_OF) == 20

# 1. visitor: 2 popular products per category
first = do("open")
assert [sum(p["category"] == c for p in home(first)) for c in catalog.CATEGORIES] == [2] * 5

# 2. view 2 sneakers
for i in ids("tênis")[:2]:
    r = do("view", i)
assert r["interest"]["Esporte"] == 1 and home(r)[0]["type"] == "tênis" and len(home(r)) == 10
assert sum(p["category"] != "Esporte" for p in home(r)[8:]) == 2  # discovery

# 3. view 3 phones
for i in ids("celular"):
    r = do("view", i)
assert r["interest"]["Eletrônicos"] > r["interest"]["Esporte"]

# 4. phone in the cart
phone = ids("celular")[0]
r = do("add", phone)
assert {P[x["id"]]["type"] for x in r["blocks"]["with_cart"]} == {"capinha", "fone", "carregador"}

# removing undoes the addition
before = scoring.profile(clients.CLIENTS[ME]["history"])
do("add", ids("café")[0])
do("remove", ids("café")[0])
assert scoring.profile(clients.CLIENTS[ME]["history"]) == before

# 5. buy
r = do("buy")
assert not any(p["type"] == "celular" for p in home(r))
assert {p["type"] for p in home(r)[:8]} & {"capinha", "fone", "carregador"}
assert r["blocks"]["after_buy"] and r["total"] == 0

# 6. a second client does not inherit the profile
assert do("open", client=OTHER) == first

# the log rebuilds the profile (server restart)
saved = recommend.recommend(ME)
clients.CLIENTS.clear()
events.replay()
assert recommend.recommend(ME) == saved

# 7. reset
assert do("reset") == first

# product page and the limit of 4 per type
r = do("view", ids("fone")[0], current=ids("fone")[0])
assert r["blocks"]["similar"] and all(P[x["id"]]["type"] == "fone" for x in r["blocks"]["similar"])
assert max(sum(q["type"] == p["type"] for q in home(r)) for p in home(r)) <= 4

# formula: a single viewed product has T=C=M=P=1
points = scoring.profile(clients.CLIENTS[ME]["history"])
seen = P[ids("fone")[0]]
assert abs(scoring.score(seen, points, set()) - (7 + 0.5 * seen["pop"])) < 1e-9

# each client keeps one name, also used by the log filter
names = {c["id"]: c["name"] for c in db.list_clients()}
assert set(names) == {ME, OTHER} and all(names.values())
db.ensure_client(ME)
assert {c["id"]: c["name"] for c in db.list_clients()} == names
assert {r["client"] for r in db.read_logs(client=names[ME].lower())} >= {ME}

# word search: accent-insensitive, by prefix, brand or category
assert catalog.search("TENIS") == ids("tênis") and catalog.search("café") == ids("café")
assert catalog.search("tênis ágil") == [ids("tênis")[0]]
assert {P[i]["brand"] for i in catalog.search("nexa")} == {"Nexa"}
assert len(catalog.search("beleza")) == 12 and catalog.search("  ") == []
do("reset")
r = do("search", term="nexa")  # brand present in a single category
assert len(r["results"]) == 4 and r["interest"]["Eletrônicos"] == 1
do("reset")
r = do("search", term="c")  # several categories: each gets 2 points
assert sum(t["dim"] == "category" and t["points"] == 2 for t in r["points"]) > 1
# a single type (the "jaq" case): scores type and category
do("reset")
r = do("search", term="jaq")
assert {(t["dim"], t["value"], t["points"]) for t in r["points"]} == {("category", "Moda", 2), ("type", "jaqueta", 2)}

# search with no results: empty response, profile untouched
before = do("open")["points"]
r = do("search", term="xyz")
assert r["results"] == [] and r["points"] == before

# the log records how each action changed the points
do("reset")
do("search", term="jaq")
assert db.read_logs(limit=1)[0]["response"]["points"] == [
    {"dim": d, "value": v, "before": 0, "after": 2, "gain": 2} for d, v in (("category", "Moda"), ("type", "jaqueta"))]
do("open")
assert db.read_logs(limit=1)[0]["response"]["points"] == []
for _ in range(40):  # saturated: the total stays, but the action still gives points
    do("view", ids("fone")[0])
top = db.read_logs(limit=1)[0]["response"]["points"][0]
assert top["gain"] == 1 and top["before"] == top["after"] == 5

# invalid input
for bad in ({"action": "add", "product": 999}, {"action": "add", "product": 6}, {"action": "add", "product": "1"},
            {"action": "add", "product": True}, {"action": "buy"}, {"action": "search", "term": "  "},
            {"action": "search", "term": []}, {"action": "hack"}, {"action": "open", "client": "../x"}):
    try:
        events.handle({"client": "cliente-ruim", **bad})
    except ValueError:
        continue
    raise AssertionError(f"aceitou {bad!r}")

# logs screen: order, filters, pagination and rejections
rows = db.read_logs(limit=200)
assert [r["id"] for r in rows] == sorted((r["id"] for r in rows), reverse=True)
failed = db.read_logs(status=400)
assert len(failed) == 9 and all(r["response"]["error"] for r in failed)
assert all(r["action"] == "buy" for r in db.read_logs(action="buy"))
assert {r["client"] for r in db.read_logs(client="dois")} == {OTHER}
assert db.read_logs(before=rows[0]["id"], limit=1)[0]["id"] == rows[1]["id"]
assert db.read_logs(client="' OR 1=1 --") == []
kept = {r["action"] for r in db.read_logs(limit=200, exclude=["open", "view"])}
assert kept and not kept & {"open", "view"}
assert all(r["action"] == "buy" and r["status"] == 400 for r in db.read_logs(status=400, action="buy", exclude=["open"]))

# admin: seeds the database, edits, creates and survives a restart
admin.load_products()
assert len(db.list_products()) == 60
do("reset")
shoe = ids("tênis")[0]
do("add", shoe)
fields = ("name", "category", "type", "brand", "price", "pop", "stock")
data = {k: P[shoe][k] for k in fields}
admin.save_product(shoe, {**data, "price": 100, "stock": False})
assert P[shoe]["band"] == "baixo" and not P[shoe]["stock"]
try:
    do("buy")
    raise AssertionError("comprou sem estoque")
except ValueError:
    pass
clients.CLIENTS.clear()
events.replay()
assert shoe in clients.CLIENTS[ME]["cart"]  # going out of stock does not erase what already happened
do("remove", shoe)
new = admin.save_product(None, {**data, "name": "Skate X", "type": "skate", "pop": 1.0})
assert new["id"] == 61 and catalog.CATEGORY_OF["skate"] == "Esporte" and catalog.search("skate") == [61]
for bad_id, bad in ((None, {**data, "category": "Casa"}), (999, data)):
    try:
        admin.save_product(bad_id, bad)
        raise AssertionError(f"aceitou {bad_id}")
    except ValueError:
        pass
for i in range(4):  # more than 3 per type make it into complements
    sock = P[ids("meia")[0]]
    admin.save_product(None, {**{k: sock[k] for k in fields}, "name": f"Meia {i}"})
assert len(do("view", new["id"], current=ids("tênis")[1])["blocks"]["goes_with"]) == 5
P.pop(61)
admin.load_products()
assert P[61]["name"] == "Skate X"
assert next(c for c in admin.client_overview() if c["id"] == ME)["events"] > 0

print("ok")
