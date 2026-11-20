# TraceHub 开发命令入口，都在仓库根目录执行。
#
#   make setup     第一次准备：起库 + 装依赖 + 建表并写入基线数据
#   make db-start  起数据库（PostgreSQL 16 + pgvector，宿主 55432）并等到 healthy
#   make api       起后端（http://127.0.0.1:18080）
#   make web       起前端（http://localhost:9527）
#   make help      列出全部命令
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

.PHONY: help setup install db-start db-stop db-reset migrate api web test check-structure lint embed-md

##@ 查看帮助
help:  ## 列出全部命令
	@awk 'BEGIN {FS = ":.*?## "} /^##@ / {printf "\n\033[1m%s\033[0m\n", substr($$0, 5); next} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

##@ 首次准备
setup: db-start install migrate  ## 第一次拉代码后执行一次：起 PostgreSQL、装依赖、迁移

install:  ## 只重装前后端依赖，不启动数据库
	cd $(BACKEND) && uv sync
	cd $(FRONTEND) && $(PNPM) install

##@ 日常开发
db-start:  ## 只启动 PostgreSQL 容器并等待 healthy
	@$(COMPOSE) up -d postgres
	@printf "PostgreSQL"
	@for _ in $$(seq 1 60); do \
		[ "$$(docker inspect -f '{{.State.Health.Status}}' $(DB_CONTAINER) 2>/dev/null)" = "healthy" ] && break; \
		printf "."; sleep 1; \
	done
	@docker inspect -f '{{.State.Health.Status}}' $(DB_CONTAINER) 2>/dev/null | grep -q healthy \
		|| { echo " 超时：60 秒内没就绪，看日志 $(COMPOSE) logs postgres"; exit 1; }
	@echo " 就绪：$$($(COMPOSE) port postgres 5432 | head -1)"

db-stop:  ## 只停止 PostgreSQL 容器，保留具名卷里的数据
	$(COMPOSE) stop postgres

api: db-start  ## 确保 PostgreSQL 已启动，再在本机启动后端热更新
	cd $(BACKEND) && uv run uvicorn app.main:app --reload --port 18080

web:  ## 只启动前端开发服务器，不启动后端和数据库
	cd $(FRONTEND) && $(PNPM) dev

##@ 数据库与迁移
migrate: db-start  ## 确保 PostgreSQL 已启动，执行 Alembic 到最新
	cd $(BACKEND) && uv run alembic upgrade head

db-reset: db-start  ## 启动 PostgreSQL，清空本地 schema 后重新迁移（保留上传文件）
	$(COMPOSE) exec -T postgres sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"'
	cd $(BACKEND) && uv run alembic upgrade head

##@ 检查与测试
test: db-start  ## 确保 PostgreSQL 已启动，用 tracehub_test 跑后端 pytest
	cd $(BACKEND) && uv run pytest

##@ 工具
embed-md:  ## 把 Markdown 里的本地图片内嵌为 data URI：make embed-md FILE=原稿.md [OUT=输出.md]
	@test -n "$(FILE)" || { echo "用法：make embed-md FILE=原稿.md [OUT=输出.md]"; exit 1; }
	cd $(BACKEND) && uv run python -m app.embed_images $(if $(OUT),-o $(OUT),) "$(FILE)"

check-structure:  ## 只检查目录、命名、路由和样式位置，不启动数据库
	python3 scripts/check_structure.py

lint: check-structure  ## 只跑结构检查和后端 ruff，不启动数据库
	cd $(BACKEND) && uv run ruff check .
