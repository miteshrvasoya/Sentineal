.PHONY: dev dev-check backend frontend test seed lint install tour-check chart-check migrate db-up db-down db-reset db-psql db-import openrouter-check refresh-symbols swing-install swing-login swing-collect swing-test ipo-check ipo-test
install:
	cd backend && uv sync
	cd frontend && npm install --no-audit --no-fund
backend:
	cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
frontend:
	cd frontend && npm run dev
dev:
	node scripts/dev.cjs
dev-check:
	node scripts/dev-check.cjs
test:
	cd backend && uv run pytest -q
	cd frontend && npx tsc --noEmit
lint:
	cd backend && uv run ruff check .
seed:
	cd backend && uv run python scripts/seed.py

tour-check:
	cd frontend && node e2e/tour-check.cjs

migrate:
	cd backend && uv run alembic upgrade head

# ---- database in Docker (only the database; backend and frontend run locally) ----
db-up:
	docker compose up -d --wait db
	@echo "PostgreSQL is ready. Put this in .env:  DATABASE_URL=postgresql+psycopg://quantlens:quantlens@127.0.0.1:5432/quantlens"
db-down:
	docker compose stop db
db-reset:
	docker compose down -v
db-psql:
	docker compose exec db psql -U quantlens -d quantlens
db-import:
	cd backend && uv run python scripts/sqlite_to_postgres.py

openrouter-check:
	cd backend && uv run python scripts/openrouter_best_free.py

refresh-symbols:
	cd backend && uv run python scripts/refresh_symbols.py

chart-check:
	cd frontend && node e2e/chart-check.cjs

# ---- swing module: logged-in browser collector (read-only; see docs/SWING_PLAN.md) ----
swing-install:
	cd tools/swing-collector && npm install --no-audit --no-fund
swing-login:
	cd tools/swing-collector && node collector.cjs login --profile ../../data/browser-profile
swing-collect:
	curl -s -X POST http://127.0.0.1:8000/swing/collector/run
swing-test:
	cd backend && uv run pytest tests/test_swing_extract_ingest.py tests/test_swing_events_stats.py tests/test_swing_api.py tests/test_swing_collector.py -q

# ---- IPO module (see Guide, Phase 14) ----
ipo-check:
	curl -s http://127.0.0.1:8000/ipo/sources/check | python3 -m json.tool
ipo-test:
	cd backend && uv run pytest tests/test_ipo.py -q
