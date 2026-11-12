# TraceHub 开发命令入口，都在仓库根目录执行。
#
#   make setup   首次准备：起库 + 装依赖 + 建表并写入基线数据
#   make db      起数据库（PostgreSQL 16 + pgvector，宿主 55432）并等到 healthy
#   make api     起后端（http://127.0.0.1:18080）
#   make web     起前端（http://localhost:9527）
#   make help    列出全部命令
#
# 只是把官方命令包了一层，参数都写在目标里、不藏行为：想看某条实际执行什么，用 make -n <目标>。

SHELL := /bin/bash

BACKEND      := backend
FRONTEND     := frontend
COMPOSE      := docker compose
DB_CONTAINER := tracehub-postgres

# package.json 声明的是 pnpm@12.10.1；本机全局 pnpm 版本装出来的依赖图是错的。
# 非要改用本地 pnpm：make web PNPM=pnpm
PNPM ?= npx -y pnpm@12.10.1

.DEFAULT_GOAL := help

.PHONY: help setup install db db-stop db-reset migrate api library-worker web test lint structure-check

help:  ## 列出全部命令
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-9s\033[0m %s\n", $$1, $$2}'

setup: db install migrate  ## 首次准备：起库 + 装依赖 + 建表并写入基线数据

install:  ## 安装前后端依赖
	cd $(BACKEND) && uv sync
	cd $(FRONTEND) && $(PNPM) install

db:  ## 起数据库并等到 healthy（数据在具名卷 tracehub-postgres-data 里）
	@$(COMPOSE) up -d postgres
	@printf "PostgreSQL"
	@for _ in $$(seq 1 60); do \
		[ "$$(docker inspect -f '{{.State.Health.Status}}' $(DB_CONTAINER) 2>/dev/null)" = "healthy" ] && break; \
		printf "."; sleep 1; \
	done
	@docker inspect -f '{{.State.Health.Status}}' $(DB_CONTAINER) 2>/dev/null | grep -q healthy \
		|| { echo " 超时：60 秒内没就绪，看日志 $(COMPOSE) logs postgres"; exit 1; }
	@echo " 就绪：$$($(COMPOSE) port postgres 5432 | head -1)"

db-stop:  ## 停数据库（数据保留在具名卷里）
	$(COMPOSE) stop postgres

db-reset: db  ## 清空数据库 schema 并重新执行迁移（不动上传文件）
	$(COMPOSE) exec -T postgres sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"'
	cd $(BACKEND) && uv run alembic upgrade head

migrate: db  ## 建表 / 升级到最新迁移
	cd $(BACKEND) && uv run alembic upgrade head

api: db  ## 起后端（127.0.0.1:18080，带 --reload）
	cd $(BACKEND) && uv run uvicorn app.main:app --reload --port 18080

library-worker: db  ## 起资料库 Worker（生产模式；本地需要 LibreOffice / OCR）
	cd $(BACKEND) && uv run python -m app.workers.library.worker

web:  ## 起前端开发服务器（localhost:9527）
	cd $(FRONTEND) && $(PNPM) dev

test: db  ## 跑后端测试（测试库 tracehub_test 不存在会自动建）
	cd $(BACKEND) && uv run pytest

structure-check:  ## 检查前后端分层、命名、路由与页面样式规范
	python3 scripts/check_structure.py

lint: structure-check  ## 结构检查 + 后端 ruff 检查
	cd $(BACKEND) && uv run ruff check .
