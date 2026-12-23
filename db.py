"""Clients, products and event log in SQLite."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from faker import Faker


DB = Path(__file__).with_name("events.db")
fake = Faker("pt_BR")


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, client TEXT NOT NULL,
        action TEXT NOT NULL, status INTEGER NOT NULL, request TEXT NOT NULL, response TEXT NOT NULL)""")
    db.execute("CREATE TABLE IF NOT EXISTS clients (id TEXT PRIMARY KEY, name TEXT NOT NULL)")
    db.execute("""CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT NOT NULL,
        category TEXT NOT NULL, type TEXT NOT NULL, brand TEXT NOT NULL, price INTEGER NOT NULL,
        pop REAL NOT NULL, stock INTEGER NOT NULL)""")
    return db


def list_products():
    with closing(connect()) as db:
        return [dict(r) for r in db.execute("SELECT * FROM products ORDER BY id")]


def save_product_row(product):
    with closing(connect()) as db, db:
        db.execute("INSERT OR REPLACE INTO products VALUES (:id, :name, :category, :type, :brand, :price, :pop, :stock)",
                   product)


def client_activity():
    with closing(connect()) as db:
        rows = db.execute("SELECT client, count(*) AS events, sum(status != 200) AS failed, max(at) AS last "
                          "FROM events GROUP BY client")
        return {r["client"]: {k: r[k] for k in ("events", "failed", "last")} for r in rows}


def ensure_client(client):
    """Gives the client a random name the first time they show up."""
    with closing(connect()) as db, db:
        if not db.execute("SELECT 1 FROM clients WHERE id = ?", (client,)).fetchone():
            db.execute("INSERT OR IGNORE INTO clients (id, name) VALUES (?, ?)",
                       (client, f"{fake.first_name()} {fake.last_name()}"))


def list_clients():
    with closing(connect()) as db:
        return [dict(r) for r in db.execute("SELECT id, name FROM clients ORDER BY rowid")]


def write_log(client, action, status, request, response):
    with closing(connect()) as db, db:  # the second "db" commits
        db.execute("INSERT INTO events (at, client, action, status, request, response) VALUES (?, ?, ?, ?, ?, ?)",
                   (datetime.now(timezone.utc).isoformat(), str(client)[:40], str(action)[:20], status,
                    json.dumps(request, ensure_ascii=False), json.dumps(response, ensure_ascii=False)))


def read_logs(status=None, action=None, client=None, before=None, limit=50, exclude=()):
    """Events from newest to oldest; `before` paginates by id."""
    filters = [("status = ?", status), ("action = ?", action), ("events.id < ?", before),
               ("instr(lower(client || ' ' || coalesce(name, '')), lower(?)) > 0", client)]
    used = [(sql, value) for sql, value in filters if value not in (None, "")]
    clauses = [sql for sql, _ in used]
    if exclude:
        clauses.append(f"action NOT IN ({', '.join('?' * len(exclude))})")
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    with closing(connect()) as db:
        rows = db.execute(f"SELECT events.*, name FROM events LEFT JOIN clients ON clients.id = client "
                          f"{where} ORDER BY events.id DESC LIMIT ?",
                          [value for _, value in used] + list(exclude) + [limit]).fetchall()
    return [{**dict(r), "request": json.loads(r["request"]), "response": json.loads(r["response"])} for r in rows]
