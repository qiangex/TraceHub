FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    LIBRARY_EMBEDDING_CACHE_DIR=/app/.cache/fastembed

# uv 官方安装方式：直接取官方镜像里的静态二进制
COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /uvx /bin/

WORKDIR /app

# 先装依赖，利用镜像层缓存
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# API 也负责把查询文本转成向量；模型进镜像，生产启动时不依赖外网。
ARG PRELOAD_EMBEDDING_MODEL=1
RUN if [ "$PRELOAD_EMBEDDING_MODEL" = "1" ]; then \
        /app/.venv/bin/python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-zh-v1.5', cache_dir='/app/.cache/fastembed')"; \
    fi

COPY . .

COPY docker-entrypoint.sh /usr/local/bin/tracehub-entrypoint
RUN chmod 755 /usr/local/bin/tracehub-entrypoint

ENV PATH="/app/.venv/bin:$PATH"

RUN useradd --create-home --uid 10001 tracehub \
    && mkdir -p /app/data/uploads /app/.cache/fastembed \
    && chown -R tracehub:tracehub /app/data /app/.cache

USER tracehub

EXPOSE 8000

ENTRYPOINT ["tracehub-entrypoint"]
CMD ["serve"]
