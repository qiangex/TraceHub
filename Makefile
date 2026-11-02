# TraceHub 开发命令入口，都在仓库根目录执行。
#
#   make setup   首次准备：起库 + 装依赖 + 建表 + 初始账号 + 演示数据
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

.PHONY: help setup install db db-stop migrate bootstrap seed api library-worker web test lint

help:  ## 列出全部命令
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-9s\033[0m %s\n", $$1, $$2}'

setup: db install migrate bootstrap seed  ## 首次准备：起库 + 装依赖 + 建表 + 初始账号 + 演示数据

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

migrate: db  ## 建表 / 升级到最新迁移
	cd $(BACKEND) && uv run alembic upgrade head

bootstrap: db  ## 按 BOOTSTRAP_ADMIN_* 创建首个账号和初始角色（可重复执行）
	cd $(BACKEND) && uv run python -m app.bootstrap

seed: db  ## 写入 4 条演示记录（可重复执行）
	cd $(BACKEND) && uv run python -m app.seed

api: db  ## 起后端（127.0.0.1:18080，带 --reload）
	cd $(BACKEND) && uv run uvicorn app.main:app --reload --port 18080

library-worker: db  ## 起资料库 Worker（生产模式；本地需要 LibreOffice / OCR）
	cd $(BACKEND) && uv run python -m app.workers.library_worker

web:  ## 起前端开发服务器（localhost:9527）
	cd $(FRONTEND) && $(PNPM) dev

test: db  ## 跑后端测试（测试库 tracehub_test 不存在会自动建）
	cd $(BACKEND) && uv run pytest

lint:  ## 后端 ruff 检查
	cd $(BACKEND) && uv run ruff check .
