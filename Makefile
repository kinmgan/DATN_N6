SHELL := /bin/bash
.DEFAULT_GOAL := help

COMPOSE     := docker compose --env-file backend/.env -f deploy/docker-compose.yml
COMPOSE_DEV := $(COMPOSE) -f deploy/docker-compose.dev.yml
PY          ?= $(shell if [ -x backend/.venv/Scripts/python.exe ]; then echo "$(CURDIR)/backend/.venv/Scripts/python.exe"; elif [ -x backend/.venv/bin/python ]; then echo "$(CURDIR)/backend/.venv/bin/python"; elif [ -x .venv/Scripts/python.exe ]; then echo "$(CURDIR)/.venv/Scripts/python.exe"; elif [ -x .venv/bin/python ]; then echo "$(CURDIR)/.venv/bin/python"; else echo python; fi)
BACKEND     := cd backend &&

help: ## Liệt kê lệnh
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# ---------------- Thiết lập ----------------
env: ## Tạo backend/.env từ .env.example (nếu chưa có)
	@test -f backend/.env || cp backend/.env.example backend/.env && echo "backend/.env sẵn sàng"

install: ## Cài dependency backend (cần venv đang bật, Python >= 3.12)
	$(BACKEND) $(PY) -m pip install -e ".[dev]"

fe-install: ## Cài toàn bộ dependency cho cả User FE và Admin FE (từ lockfile)
	cd frontend/user-app && npm ci
	cd frontend/admin-app && npm ci

# ---------------- Chạy local (hạ tầng chạy bằng docker) ----------------
infra: env ## Chỉ bật hạ tầng (postgres, redis, minio, langfuse) để chạy api/worker trên máy
	$(COMPOSE) -f deploy/docker-compose.dev.yml up -d postgres redis minio langfuse-db langfuse

run-api: ## API với hot reload (cổng 8000)
	$(BACKEND) $(PY) -m uvicorn app.run_api:app --reload --port 8000

run-worker: ## ARQ worker
	$(BACKEND) $(PY) -m app.run_worker

run-user: ## Chạy giao diện User Portal với hot reload (cổng 5173)
	cd frontend/user-app && npm run dev

run-admin: ## Chạy giao diện Admin Portal với hot reload (cổng 5174)
	cd frontend/admin-app && npm run dev

# ---------------- Backup / Smoke (SEC-04, SEC-06) ----------------
backup: ## Backup Postgres + MinIO vào backups/<timestamp>/ (prod: COMPOSE_FILES="-f deploy/docker-compose.prod.yml")
	bash scripts/backup.sh

restore: ## Khôi phục từ backup:  make restore d=backups/20260101-120000
	@test -n "$(d)" || (echo 'Thiếu d=backups/<timestamp>'; exit 1)
	bash scripts/restore.sh $(d)

smoke: ## Smoke test sau deploy:  make smoke url=https://domain  (cần SMOKE_ADMIN_PASSWORD, SMOKE_ANALYST_PASSWORD)
	@test -n "$(url)" || (echo 'Thiếu url=https://...'; exit 1)
	$(PY) scripts/smoke_test.py --base-url $(url)

# ---------------- Database ----------------
migrate: ## Áp dụng migration (alembic upgrade head)
	$(BACKEND) $(PY) -m alembic upgrade head

migrate-down: ## Lùi 1 migration
	$(BACKEND) $(PY) -m alembic downgrade -1

migration: ## Tạo migration mới từ thay đổi model:  make migration m="mo ta"
	@test -n "$(m)" || (echo 'Thiếu m="mô tả"'; exit 1)
	$(BACKEND) $(PY) -m alembic revision --autogenerate -m "$(m)"

db-check: ## Kiểm tra model còn khớp DB không (không có thay đổi => OK)
	$(BACKEND) $(PY) -m alembic check

seed: ## [Cả nhóm] Nạp dữ liệu nền + hồ sơ vay từ seed/los/applications.json vào PostgreSQL (không cần DATA/ hay R2)
	$(BACKEND) $(PY) ../scripts/seed.py

seed-demo: ## [Cả nhóm] Như seed, tạo kèm sẵn Workspace READY + phân công cho analyst
	$(BACKEND) $(PY) ../scripts/seed.py --demo

publish-r2: ## [Maintainer] Đẩy DATA/ lên Cloudflare R2 + xuất seed/los/applications.json + nạp DB (hỗ trợ: c=ANV force=1)
	$(BACKEND) $(PY) ../scripts/publish_r2.py $(if $(c),--company $(c),) $(if $(force),--overwrite-r2,)

# ---------------- Chất lượng ----------------
test: ## Chạy toàn bộ test
	$(BACKEND) $(PY) -m pytest -q

test-unit: ## Chỉ unit test (không cần DB)
	$(BACKEND) $(PY) -m pytest -q tests/unit

lint: ## Ruff lint
	$(BACKEND) $(PY) -m ruff check .

fmt: ## Ruff format + fix import
	$(BACKEND) $(PY) -m ruff check --fix . && $(PY) -m ruff format .

# ---------------- Docker ----------------
build: env ## Build image backend
	$(COMPOSE) build

up: env ## Bật toàn bộ hệ thống backend + hạ tầng (không frontend)
	$(COMPOSE) up -d

up-dev: env ## Bật bản dev (hot reload, mock nguồn ngoài, mở cổng hạ tầng)
	$(COMPOSE_DEV) up -d --build

up-all: env ## Bật tất cả kể cả profile frontend
	$(COMPOSE) --profile frontend up -d --build

down: ## Tắt (giữ dữ liệu)
	$(COMPOSE) --profile frontend down

nuke: ## Tắt và XOÁ dữ liệu (volume)
	$(COMPOSE) --profile frontend down -v

logs: ## Xem log:  make logs s=api
	$(COMPOSE) logs -f --tail=100 $(s)

ps: ## Trạng thái service
	$(COMPOSE) ps

psql: ## Mở psql vào DB chính
	$(COMPOSE) exec postgres psql -U $${POSTGRES_USER:-credit} -d $${POSTGRES_DB:-credit}

redis-cli: ## Mở redis-cli
	$(COMPOSE) exec redis redis-cli

clean: ## Xoá cache Python
	find backend -name __pycache__ -type d -prune -exec rm -rf {} + ; rm -rf backend/.pytest_cache backend/.ruff_cache

.PHONY: backup restore smoke help env install fe-install infra run-api run-worker run-user run-admin migrate migrate-down migration db-check seed seed-demo publish-r2 test test-unit lint fmt build up up-dev up-all down nuke logs ps psql redis-cli clean
