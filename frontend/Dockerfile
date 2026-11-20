# 前端生产镜像：Node 构建静态产物，Nginx 托管并反向代理 /api/。
#
#   docker build -f frontend/Dockerfile -t tracehub-web frontend
#
# 构建目录是 frontend/，所以 Docker 上下文里只包含前端源码。

FROM node:22-slim AS build

RUN corepack enable

WORKDIR /app

# 依赖文件先拷入，命中缓存时跳过重装。
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml .npmrc ./
COPY packages ./packages

# 与 package.json 的 packageManager 保持一致，避免解析出错误的依赖图。
RUN corepack prepare pnpm@12.10.1 --activate \
    && pnpm install --frozen-lockfile

COPY . .

# .env.prod 里请求前缀是 /api/v1，由下面的 Nginx 转发到 api 服务。
RUN pnpm build

FROM nginx:1.27-alpine

# 运行时反向代理目标，compose 里覆盖成 api:8000。
ENV API_UPSTREAM=http://api:8000

COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=3s --retries=6 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
