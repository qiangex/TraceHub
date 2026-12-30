#!/usr/bin/env bash
# TraceHub 生产部署脚本，在仓库根目录执行。
#
#   scripts/deploy.sh                            # 部署当前检出的提交（api、doc-worker、web）
#   scripts/deploy.sh origin/main                # 先检出目标版本再部署
#   scripts/deploy.sh --services api doc-worker  # 只部署指定服务（宿主机 Nginx 托管前端时使用）
#   scripts/deploy.sh --allow-any-commit <提交>  # 跳过「必须来自 main」的校验（仅应急排障）
#
# 流程：检查工作区与 .env → 校验目标提交在 origin/main 上 → 读取上次部署提交
# → 按提交短哈希打镜像标签构建 → 启动服务 → 逐个校验实际部署的服务
# （api 探 /health，web 探首页，doc-worker 查运行状态和重启次数）。
# 构建、启动或校验失败时，自动检出上一次部署成功的提交重新构建启动。
# 数据库、上传目录和 .env 的备份需在停写窗口内提前完成，脚本不负责备份。
#
# 可选环境变量：
#   API_HEALTH_TIMEOUT  等待服务就绪的秒数，默认 180
#   API_STABILIZE_SECONDS  就绪后确认稳定的观察窗口，默认 10
#   TRACEHUB_API_PORT   覆盖 .env 中的 API 端口，默认 18080
#   TRACEHUB_WEB_PORT   覆盖 .env 中的 Web 端口，默认 18081

set -euo pipefail

cd "$(dirname "$0")/.."
REPO_ROOT=$(pwd)
STATE_FILE="$REPO_ROOT/.deploy-state"
HEALTH_TIMEOUT="${API_HEALTH_TIMEOUT:-180}"
STABILIZE_SECONDS="${API_STABILIZE_SECONDS:-10}"

read_dotenv() {
  local key=$1 file="$REPO_ROOT/.env" value
  [[ -f "$file" ]] || return 0
  value=$(grep -E "^${key}=" "$file" | tail -n 1 | cut -d= -f2-)
  value=${value%$'\r'}
  [[ "$value" == \"*\" ]] && value=${value:1:${#value}-2}
  [[ "$value" == \'*\' ]] && value=${value:1:${#value}-2}
  printf '%s' "$value"
}

usage() {
  awk 'NR>1 && /^#/ { sub(/^# ?/, ""); print; next } NR>1 { exit }' "$0"
  exit "${1:-1}"
}

SERVICES=(api doc-worker web)
TARGET=""
ALLOW_ANY_COMMIT=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --services)
      shift
      SERVICES=()
      while [[ $# -gt 0 && "$1" != --* ]]; do
        SERVICES+=("$1")
        shift
      done
      [[ ${#SERVICES[@]} -gt 0 ]] || { echo "错误：--services 需要至少一个服务名" >&2; exit 1; }
      ;;
    --allow-any-commit)
      ALLOW_ANY_COMMIT=1
      shift
      ;;
    -h|--help)
      usage 0
      ;;
    -*)
      echo "错误：未知参数 $1" >&2
      usage 1
      ;;
    *)
      [[ -z "$TARGET" ]] || { echo "错误：只接受一个目标版本" >&2; exit 1; }
      TARGET="$1"
      shift
      ;;
  esac
done

cd "$REPO_ROOT"

[[ -f .env ]] || { echo "错误：缺少 .env，先按 docs/guide.md 的首次部署准备生产配置" >&2; exit 1; }
[[ -z "$(git status --porcelain)" ]] || { echo "错误：工作区有未提交的修改，先处理后再部署" >&2; exit 1; }

API_PORT="${TRACEHUB_API_PORT:-$(read_dotenv TRACEHUB_API_PORT)}"
API_PORT=${API_PORT:-18080}
WEB_PORT="${TRACEHUB_WEB_PORT:-$(read_dotenv TRACEHUB_WEB_PORT)}"
WEB_PORT=${WEB_PORT:-18081}
API_HEALTH_URL="http://127.0.0.1:${API_PORT}/health"
WEB_HEALTH_URL="http://127.0.0.1:${WEB_PORT}/"

if [[ -n "$TARGET" ]]; then
  git fetch origin
  git checkout --detach "$TARGET"
fi

if (( ALLOW_ANY_COMMIT )); then
  echo "！！警告：已跳过「提交必须来自 origin/main」的校验（--allow-any-commit），当前 HEAD：$(git rev-parse --short=12 HEAD)；这不是常规操作。" >&2
elif ! git fetch --quiet origin main; then
  echo "错误：无法从 origin 获取 main 分支，检查远程配置和网络后再部署。" >&2
  exit 1
elif ! git merge-base --is-ancestor HEAD origin/main; then
  echo "错误：$(git rev-parse --short=12 HEAD) 不在 origin/main 上，生产只部署已合并到 main 的提交；应急排障时显式加 --allow-any-commit。" >&2
  exit 1
fi

TARGET_SHA=$(git rev-parse HEAD)
TARGET_TAG=${TARGET_SHA:0:12}

PREVIOUS_SHA=""
if [[ -f "$STATE_FILE" ]]; then
  PREVIOUS_SHA=$(tr -d '[:space:]' < "$STATE_FILE")
fi
if [[ -n "$PREVIOUS_SHA" && "$PREVIOUS_SHA" == "$TARGET_SHA" ]]; then
  echo "提示：目标版本 $TARGET_TAG 与上一次部署相同，仍继续重建"
fi

build_and_start() {
  local tag=$1
  echo "→ 构建镜像：docker compose build ${SERVICES[*]}（tag=${tag}）"
  TRACEHUB_IMAGE_TAG="$tag" docker compose build "${SERVICES[@]}"
  echo "→ 启动服务：docker compose up -d ${SERVICES[*]}（tag=${tag}）"
  TRACEHUB_IMAGE_TAG="$tag" docker compose up -d "${SERVICES[@]}"
}

container_running() {
  [[ "$(docker inspect -f '{{.State.Running}}' "tracehub-$1" 2>/dev/null)" == "true" ]]
}

container_restarts() {
  docker inspect -f '{{.RestartCount}}' "tracehub-$1" 2>/dev/null || printf 'unknown'
}

container_id() {
  docker inspect -f '{{.Id}}' "tracehub-$1" 2>/dev/null || true
}

# 只校验本次实际部署的服务，避免「api 健康即整体成功」的假成功。
check_service() {
  local service=$1
  if ! container_running "$service"; then
    REASON="$service 容器未在运行"
    return 1
  fi
  case "$service" in
    api)
      curl -fsS --max-time 3 "$API_HEALTH_URL" >/dev/null 2>&1 \
        || { REASON="api 未通过 $API_HEALTH_URL"; return 1; }
      ;;
    web)
      curl -fsS --max-time 3 "$WEB_HEALTH_URL" >/dev/null 2>&1 \
        || { REASON="web 未通过 $WEB_HEALTH_URL"; return 1; }
      ;;
    doc-worker)
      [[ "$(container_restarts "$service")" == "$WORKER_RESTARTS_BASE" ]] \
        || { REASON="doc-worker 正在反复重启"; return 1; }
      ;;
  esac
  return 0
}

all_services_ready() {
  local service
  for service in "${SERVICES[@]}"; do
    check_service "$service" || return 1
  done
  return 0
}

wait_services() {
  local deadline=$((SECONDS + HEALTH_TIMEOUT))
  # 构建前记下的旧容器状态：容器被重建时重启次数从 0 起算，否则沿用旧容器已有次数，
  # 这样启动阶段就崩溃重启的容器也会被算进观察窗口。
  if [[ "$(container_id doc-worker)" != "$WORKER_ID_BASE" ]]; then
    WORKER_RESTARTS_BASE=0
  else
    WORKER_RESTARTS_BASE=$WORKER_RESTARTS_BEFORE
  fi
  REASON=""
  while (( SECONDS < deadline )); do
    if all_services_ready; then
      # 就绪后再观察一个稳定窗口，避免刚启动就崩溃重启的容器被当成成功
      sleep "$STABILIZE_SECONDS"
      all_services_ready && return 0
    fi
    sleep 3
  done
  return 1
}

deploy_once() {
  local tag=$1
  build_and_start "$tag" && wait_services
}

WORKER_ID_BASE=$(container_id doc-worker)
WORKER_RESTARTS_BEFORE=$(container_restarts doc-worker)

echo "部署版本：$TARGET_SHA（${SERVICES[*]}）"
echo "提醒：请确认已在停写窗口内备份 PostgreSQL、上传目录和 .env。"

if deploy_once "$TARGET_TAG"; then
  printf '%s\n' "$TARGET_SHA" > "$STATE_FILE"
  echo "✓ 部署成功：$TARGET_TAG（已校验 ${SERVICES[*]}）"
  docker compose ps
  if ! git symbolic-ref --quiet HEAD >/dev/null; then
    echo "提示：仓库当前处于游离状态（部署的是 $TARGET_TAG），下次更新前先切回 main：git switch main"
  fi
  exit 0
fi

echo "✗ 部署失败：${REASON:-服务在 ${HEALTH_TIMEOUT}s 内未就绪}" >&2
docker compose logs --tail=50 "${SERVICES[@]}" >&2 || true

if [[ -z "$PREVIOUS_SHA" ]]; then
  echo "没有上一次部署成功记录，无法自动回滚，请人工检查现场。" >&2
  exit 1
fi

PREVIOUS_TAG=${PREVIOUS_SHA:0:12}
echo "回滚到上一次部署成功的版本：$PREVIOUS_TAG" >&2
git checkout --detach "$PREVIOUS_SHA"
if deploy_once "$PREVIOUS_TAG"; then
  echo "已回滚到 $PREVIOUS_TAG；.deploy-state 仍记录该版本。" >&2
else
  echo "回滚后校验仍失败，请立即人工介入。" >&2
fi
exit 1
