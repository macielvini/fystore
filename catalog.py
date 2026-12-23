"""Catalog: products, types and complements. Prices in cents."""
import time
import unicodedata

TYPES = {  # category: (brands, {type: base price})
    "Eletrônicos": (("Nexa", "Orbi", "Volt"), {"celular": 150000, "fone": 19000, "capinha": 4000, "carregador": 7000}),
    "Esporte": (("Ágil", "Trilha", "Pulso"), {"tênis": 28000, "meia": 2500, "garrafa": 6000, "mochila": 16000}),
    "Moda": (("Linha", "Urbe", "Algodoa"), {"camiseta": 6000, "calça": 14000, "jaqueta": 26000, "boné": 5000}),
    "Casa": (("Lume", "Barro", "Ninho"), {"cafeteira": 32000, "café": 3500, "caneca": 4000, "liquidificador": 18000}),
    "Beleza": (("Flora", "Brisa", "Aura"), {"shampoo": 3000, "condicionador": 3200, "perfume": 19000, "hidratante": 4500}),
}
COMPLEMENTS = {
    "celular": ["capinha", "fone", "carregador"],
    "tênis": ["meia", "garrafa"],
    "calça": ["camiseta"],
    "cafeteira": ["café", "caneca"],
    "shampoo": ["condicionador"],
}
OUT_OF_STOCK = {6, 29}
CATEGORIES = list(TYPES)


def price_band(price):
    return "baixo" if price < 10_000 else "médio" if price < 50_000 else "alto"


PRODUCTS = {}
for category, (brands, types) in TYPES.items():
    for kind, base in types.items():
        for brand, percent in zip(brands, (70, 100, 170)):
            pid = len(PRODUCTS) + 1
            price = base * percent // 100
            PRODUCTS[pid] = {
                "id": pid, "name": f"{kind.capitalize()} {brand}", "category": category, "type": kind,
                "brand": brand, "price": price, "band": price_band(price),
                "pop": pid * 37 % 100 / 100, "stock": pid not in OUT_OF_STOCK,
            }
CATEGORY_OF = {p["type"]: p["category"] for p in PRODUCTS.values()}
revision = time.time()  # changes when the catalog is edited; the store then reloads it


def put(data):
    """Stores a product in memory, mutating the same dict that client histories reference."""
    global revision
    product = PRODUCTS.setdefault(data["id"], {})
    product.update(data, stock=bool(data["stock"]), band=price_band(data["price"]))
    CATEGORY_OF.clear()
    CATEGORY_OF.update({p["type"]: p["category"] for p in PRODUCTS.values() if p})
    revision = time.time()


def normalize(text):
    """Lowercase, without accents: "Tênis" -> "tenis"."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def search(term):
    """Ids of products where every searched word starts some word of the name, type, category or brand."""
    term = normalize(term or "").strip()
    if not term:
        return []
    exact = [i for i, p in PRODUCTS.items() if normalize(p["type"]) == term]  # "café" (coffee) must not match "cafeteira" (coffee maker)
    if exact:
        return exact
    return [i for i, p in PRODUCTS.items()
            if all(any(w.startswith(q) for w in normalize(f"{p['name']} {p['type']} {p['category']} {p['brand']}").split())
                   for q in term.split())]
