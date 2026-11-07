# TraceHub E2E

前端端到端测试使用 Playwright。默认通过 `page.route` 拦截 `/proxy-default/**`，
使用固定项目、记录和登录数据，不依赖本地数据库或后端服务。

TraceHub 只有桌面 Web，没有移动端 App；这里的 390px 用例是桌面浏览器缩窄窗口的响应式检查。

## 命令

```bash
# 以下命令都在 frontend 目录执行
cd frontend

# 安装依赖（必须使用 package.json 声明的 pnpm 版本）
npx -y pnpm@12.10.1 install

# 首次运行需要安装 Chromium
pnpm exec playwright install chromium

# 运行全部默认用例
pnpm test:e2e
```

失败时的截图和 trace 写入 `test-results/`，不提交。

## 真实后端冒烟

默认用例全部使用 mock。需要额外验证真实登录和接口链路时：

```bash
# 终端 1：启动数据库和后端
make db
make api

# 终端 2：启动真实后端冒烟
pnpm test:e2e:real
```

真实链路会执行一次真实登录，建议只在开发或测试库运行，不要指向生产环境。

## 覆盖范围

- 未登录跳转、登录后进入工作台并继续打开台账
- 台账筛选、重置、分页
- 新建记录、编辑确认、列表刷新
- 项目卡片/紧凑表格切换、复选和分页
- 390px 窄屏横向溢出和弹窗滚动
- 每条用例自动检查浏览器控制台 0 error、0 warning
