# TraceHub 开发命令入口，都在仓库根目录执行。
#
#   make setup     第一次准备：装依赖 + 初始化外部开发库
#   make reset-db  清空外部开发库应用表并重新初始化（会丢失全部数据）
#   make api       起后端（http://127.0.0.1:18080）
#   make web       起前端（http://localhost:9527）
#   make help      列出全部命令
#
# 只是把官方命令包了一层，参数都写在目标里、不藏行为：想看某条实际执行什么，用 make -n <目标>。

SHELL := /bin/bash

BACKEND      := backend
FRONTEND     := frontend

# package.json 声明的是 pnpm@12.10.1；本机全局 pnpm 版本装出来的依赖图是错的。
# 非要改用本地 pnpm：make web PNPM=pnpm
PNPM ?= npx -y pnpm@12.10.1

.DEFAULT_GOAL := help

.PHONY: help setup install migrate reset-db api web test check-structure lint embed-md

##@ 查看帮助
help:  ## 列出全部命令
	@awk 'BEGIN {FS = ":.*?## "} /^##@ / {printf "\n\033[1m%s\033[0m\n", substr($$0, 5); next} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

##@ 首次准备
setup: install  ## 安装依赖并初始化外部开发库
	$(MAKE) migrate

install:  ## 只重装前后端依赖，不启动数据库
	cd $(BACKEND) && uv sync
	cd $(FRONTEND) && $(PNPM) install

##@ 日常开发
api:  ## 在本机启动后端热更新
	cd $(BACKEND) && uv run uvicorn app.main:app --reload --port 18080

web:  ## 只启动前端开发服务器，不启动后端和数据库
	cd $(FRONTEND) && $(PNPM) dev

##@ 数据库与迁移
migrate:  ## 对 DATABASE_URL 指定的数据库执行 Alembic 迁移
	cd $(BACKEND) && uv run alembic upgrade head

reset-db:  ## 清空 DATABASE_URL 指向数据库的应用表并重新初始化（会丢失全部数据）
	cd $(BACKEND) && uv run python -m app.reset_db $(if $(CONFIRM),--confirm "$(CONFIRM)",)

##@ 检查与测试
test:  ## 用 TEST_DATABASE_URL 指定的实例创建临时库并执行 pytest
	cd $(BACKEND) && ENVIRONMENT=test uv run pytest

##@ 工具
embed-md:  ## 把 Markdown 里的本地图片内嵌为 data URI：make embed-md FILE=原稿.md [OUT=输出.md]
	@test -n "$(FILE)" || { echo "用法：make embed-md FILE=原稿.md [OUT=输出.md]"; exit 1; }
	cd $(BACKEND) && uv run python -m app.embed_images $(if $(OUT),-o $(OUT),) "$(FILE)"

check-structure:  ## 只检查目录、命名、路由和样式位置，不启动数据库
	python3 scripts/check_structure.py

lint: check-structure  ## 只跑结构检查和后端 ruff，不启动数据库
	cd $(BACKEND) && uv run ruff check .
