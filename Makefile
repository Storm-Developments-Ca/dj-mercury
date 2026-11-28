# One interpreter for every target: the repo's venv when there is one, else
# whatever `python` is (CI installs into the image's own).
PY ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python)

.PHONY: gates format lint types test test-postgres

# What CI runs, one target per step, in the order they red.
gates: format lint types test

format: ## Formatting, read-only: a hunk is a red, never a rewrite
	$(PY) -m ruff format --check .

lint: ## Every rule in pyproject.toml
	$(PY) -m ruff check .

types: ## mypy, strict
	$(PY) -m mypy dj_mercury

test: ## Mercury's own tests, on in-memory SQLite
	$(PY) -m django test --settings tests.settings

test-postgres: ## The same tests on PostgreSQL: set MERCURY_PG_HOST, _PORT, _USER, _PASSWORD
	$(PY) -m django test --settings tests.settings_postgres --noinput
