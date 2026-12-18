#!/bin/sh
set -eu

case "${1:-serve}" in
    serve)
        shift
        # 仅 API 服务启动时自动补齐数据库结构；一次性运维命令直接执行。
        alembic upgrade head
        exec uvicorn app.main:app --host 0.0.0.0 --port 8000 "$@"
        ;;
    *)
        exec "$@"
        ;;
esac
