# FYstore

Demo e-commerce with real-time recommendations based on rules and scoring (no machine learning).
FastAPI, SQLite, Jinja and vanilla JavaScript, with no login and no real payment. The UI is in Portuguese.

## Run

Requires Python 3.10 or newer.

```bash
make          # creates the venv, installs dependencies and starts the server
make test     # runs the tests
make clean    # removes the venv and caches
```

Use another port with `make PORT=8001`, or another interpreter with `make PYTHON=python3.13` (run `make clean` first if `.venv` already exists).

- Store: http://127.0.0.1:8000
- Event logs: http://127.0.0.1:8000/logs
- Admin (clients and products): http://127.0.0.1:8000/admin

The `events.db` database is created on first run, seeded with 60 products. Delete it with the server stopped to start over.

**`/logs` and `/admin` have no authentication.** Run locally only.

## Code

| File | Contents |
| --- | --- |
| `scoring.py` | Scoring algorithm: points per action, decay and weights |
| `recommend.py` | Recommendation blocks, filters and reasons |
| `catalog.py` | Initial catalog, complements and search |
| `clients.py` | Per-client state |
| `events.py` | Validation, logging and profile rebuilding |
| `db.py` | SQLite |
| `admin.py` | Product management and client overview |
| `app.py` | HTTP routes |
| `templates/`, `static/` | Frontend |
