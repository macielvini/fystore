"""HTTP routes. Run with: uvicorn app:app --reload"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field

import catalog
from admin import client_overview, load_products, save_product
from catalog import CATEGORIES, CATEGORY_OF, PRODUCTS
from db import read_logs
from events import handle, replay


ROOT = Path(__file__).parent
STATIC = ROOT / "static"
TEMPLATES = ROOT / "templates"
ACTIONS = ("open", "view", "search", "add", "remove", "buy", "reset")
templates = Jinja2Templates(directory=TEMPLATES)


def hide_polling(record):
    """The pages' automatic polling would flood the terminal."""
    return not record.args[2].startswith(("/api/version", "/api/logs"))


logging.getLogger("uvicorn.access").addFilter(hide_polling)


@asynccontextmanager
async def lifespan(_):
    load_products()
    replay()
    yield


app = FastAPI(title="FYstore", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if int(request.headers.get("content-length", 0)) > 10_000:
        return JSONResponse({"error": "tamanho inválido"}, status_code=413)
    return await call_next(request)


@app.get("/")
def index(request: Request):
    return templates.TemplateResponse(request, "shop.html", {"types": CATEGORY_OF})


@app.get("/logs")
def logs_page(request: Request):
    return templates.TemplateResponse(request, "logs.html", {"actions": ACTIONS})


@app.get("/api/logs")
def logs(status: int | None = None, action: str | None = None, client: str | None = None,
         before: int | None = None, limit: int = Query(50, ge=1, le=200),
         exclude: list[str] = Query([], max_length=len(ACTIONS))):
    return read_logs(status, action, client, before, limit, exclude)


@app.get("/api/version")
def version():
    """Pages reload when this value changes (code, template or static file edited)."""
    files = [*ROOT.glob("*.py"), *STATIC.iterdir(), *TEMPLATES.iterdir()]
    return max(f.stat().st_mtime for f in files)


@app.get("/api/catalog")
def get_catalog():
    return {"categories": CATEGORIES, "products": list(PRODUCTS.values()), "revision": catalog.revision}


@app.post("/api/event")
def event(body: dict):
    try:
        return handle(body)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


# ---------- admin ----------
class ProductIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=60)
    category: Literal[tuple(CATEGORIES)]
    type: str = Field(min_length=1, max_length=30)
    brand: str = Field(min_length=1, max_length=30)
    price: int = Field(ge=1, le=100_000_000)  # cents
    pop: float = Field(ge=0, le=1)
    stock: bool


def save(pid, product):
    try:
        return save_product(pid, {**product.model_dump(), "type": product.type.lower()})
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@app.get("/admin")
def admin_page(request: Request):
    return templates.TemplateResponse(request, "admin.html", {"categories": CATEGORIES})


@app.get("/api/admin/clients")
def admin_clients():
    return client_overview()


@app.post("/api/admin/products")
def create_product(product: ProductIn):
    return save(None, product)


@app.put("/api/admin/products/{pid}")
def update_product(pid: int, product: ProductIn):
    return save(pid, product)
