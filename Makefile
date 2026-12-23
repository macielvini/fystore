VENV := .venv
PORT ?= 8000

.PHONY: run install test clean

run: install ## starts the server with hot reload (default target)
	$(VENV)/bin/uvicorn app:app --reload --port $(PORT)

install: $(VENV)/.installed ## creates the venv and installs dependencies

# reinstalls only when requirements.txt changes
$(VENV)/.installed: requirements.txt
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install -q -r requirements.txt
	touch $@

test: install
	$(VENV)/bin/python test_app.py

clean: ## removes the venv and caches (events.db is kept)
	rm -rf $(VENV) __pycache__
