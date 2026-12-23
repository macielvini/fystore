"""Per-client state (history, cart, purchases). Scoring lives in scoring.py."""
from catalog import CATEGORY_OF, PRODUCTS, search


VERBS = {"view": "viu", "search": "buscou", "add": "pôs no carrinho"}
CLIENTS = {}


def new_client():
    return {"history": [], "cart": {}, "bought": set()}


def apply(client, action, pid=None, term=None, replaying=False):
    """Applies an event to the client state. Validates everything before changing it."""
    state = CLIENTS.get(client) or new_client()
    if action in ("view", "add", "remove") and pid not in PRODUCTS:
        raise ValueError("produto inválido")

    if action == "view":
        state["history"].append({"action": action, "tags": PRODUCTS[pid]})
    elif action == "search":
        if not (term or "").strip():
            raise ValueError("busca vazia")
        kinds = {PRODUCTS[i]["type"] for i in search(term)}
        tags = {"category": sorted({CATEGORY_OF[k] for k in kinds})}  # scores every category found
        if len(kinds) == 1:
            tags["type"] = next(iter(kinds))
        if kinds:  # no results, no points
            state["history"].append({"action": action, "tags": tags})
    elif action == "add":
        # today's stock does not apply on replay: the event already happened
        if not replaying and not PRODUCTS[pid]["stock"]:
            raise ValueError("produto sem estoque")
        entry = {"action": action, "tags": PRODUCTS[pid]}
        state["history"].append(entry)
        state["cart"].setdefault(pid, []).append(entry)  # quantity = number of additions
    elif action == "remove":
        if pid not in state["cart"]:
            raise ValueError("produto não está no carrinho")
        undone = {id(e) for e in state["cart"].pop(pid)}
        state["history"] = [e for e in state["history"] if id(e) not in undone]
    elif action == "buy":
        if not state["cart"]:
            raise ValueError("carrinho vazio")
        missing = [PRODUCTS[i]["name"] for i in state["cart"] if not PRODUCTS[i]["stock"]]
        if missing and not replaying:
            raise ValueError(f"sem estoque: {', '.join(missing)}")
        for item in state["cart"]:
            state["history"].append({"action": action, "tags": PRODUCTS[item]})
            state["bought"].add(PRODUCTS[item]["type"])
        state["cart"] = {}
    elif action == "reset":
        state = new_client()
    else:
        raise ValueError("ação inválida")
    CLIENTS[client] = state
