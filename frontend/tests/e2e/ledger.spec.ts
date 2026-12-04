import { expect, test } from './fixtures';

test('台账支持筛选、重置和分页', async ({ appPage }) => {
  await appPage.goto('/ledger/items');

  const rows = appPage.locator('.n-data-table-tbody .n-data-table-tr');
  await expect(rows).toHaveCount(10);

  await appPage.getByPlaceholder('搜索标题、记录内容或录入原文').fill('验收');
  await expect(rows).toHaveCount(1);
  await expect(appPage.getByText('客户验收问题')).toBeVisible();

  await appPage.getByRole('button', { name: '重置筛选' }).click();
  await expect(rows).toHaveCount(10);

  await appPage.locator('.n-pagination-item').filter({ hasText: /^2$/ }).click();
  await expect(rows).toHaveCount(2);
  await expect(appPage.getByText('看板拖拽体验')).toBeVisible();
});

test('首屏请求未完成时输入的筛选生效，旧结果不会覆盖筛选结果', async ({ appPage }) => {
  let releaseInitial!: () => void;
  const initialDelay = new Promise<void>(resolve => {
    releaseInitial = resolve;
  });
  await appPage.route('**/proxy-default/ledger/items?**', async route => {
    if (!new URL(route.request().url()).searchParams.has('keyword')) await initialDelay;
    await route.fallback();
  });

  const initialRequest = appPage.waitForRequest(request => request.url().includes('/ledger/items?'));
  await appPage.goto('/ledger/items');
  await initialRequest;
  const rows = appPage.locator('.n-data-table-tbody .n-data-table-tr');
  try {
    await appPage.getByPlaceholder('搜索标题、记录内容或录入原文').fill('验收');
    await expect(rows).toHaveCount(1);
    await expect(rows.first()).toContainText('客户验收问题');
  } finally {
    releaseInitial();
  }
  await expect(rows).toHaveCount(1);
});

test('刷新后保留台账快捷视图', async ({ appPage }) => {
  await appPage.goto('/ledger/items');
  await appPage.locator('.n-radio-button').filter({ hasText: '我负责的' }).click();
  await expect(appPage).toHaveURL(/view=mine/);

  await appPage.reload();
  await expect(appPage.getByRole('radio', { name: '我负责的' })).toBeChecked();

  await appPage.locator('.n-radio-button').filter({ hasText: '回收站' }).click();
  await expect(appPage).toHaveURL(/view=trash/);

  await appPage.reload();
  await expect(appPage.getByRole('radio', { name: '回收站' })).toBeChecked();
});

test('刷新后保留记录详情右侧标签', async ({ appPage }) => {
  await appPage.goto('/ledger/items/1');
  const tabs = appPage.locator('.item-rail__tabs');

  await tabs.getByRole('button', { name: /工时/ }).click();
  await expect(appPage).toHaveURL(/tab=worklog/);
  await expect(tabs.getByRole('button', { name: /工时/ })).toHaveAttribute('aria-selected', 'true');

  await appPage.reload();
  await expect(tabs.getByRole('button', { name: /工时/ })).toHaveAttribute('aria-selected', 'true');
});

test('记录详情的附件点击后在线预览而不是下载', async ({ appPage }) => {
  await appPage.goto('/ledger/items/1?tab=attachment');

  const row = appPage.locator('.attachment-row').filter({ hasText: '排查记录.md' });
  await expect(row).toBeVisible();
  await row.locator('.attachment-row__main').click();

  const dialog = appPage.getByRole('dialog').filter({ hasText: '排查记录.md' });
  await expect(dialog).toBeVisible();
  await expect(dialog.locator('.md-body')).toContainText('接口返回 500');
  await expect(appPage).toHaveURL(/\/ledger\/items\/1/);
});

test('可以从台账新建记录并刷新列表', async ({ appPage, apiMock }) => {
  await appPage.goto('/ledger/items');
  await appPage.getByRole('button', { name: /新建记录/ }).click();

  const dialog = appPage.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await appPage.getByPlaceholder('一句话说清问题、需求或要跟进的事项').fill('E2E 新建记录');
  await appPage.getByRole('button', { name: '创建记录' }).click();

  await expect(appPage.getByText('E2E 新建记录')).toBeVisible();
  expect(apiMock.createdItems[0]?.title).toBe('E2E 新建记录');
});

test('编辑记录需要确认后再保存', async ({ appPage, apiMock }) => {
  await appPage.goto('/ledger/items');
  await appPage.locator('.n-data-table-tbody button[title="编辑"]').first().click();

  const titleInput = appPage.getByPlaceholder('一句话说清问题、需求或要跟进的事项');
  await expect(titleInput).toHaveValue('客户验收问题');
  await titleInput.fill('客户验收问题（已更新）');
  await appPage.getByRole('button', { name: '保存', exact: true }).click();

  await expect(appPage.getByText('确认保存修改')).toBeVisible();
  await appPage.getByRole('button', { name: '确认保存' }).click();

  await expect(appPage.locator('.item-form-dialog')).toBeHidden();
  await expect(
    appPage
      .locator('.n-data-table-tbody')
      .getByRole('button', { name: '客户验收问题（已更新）' })
  ).toBeVisible();
  expect(apiMock.updatedItems[0]?.payload.title).toBe('客户验收问题（已更新）');
});

test('编辑详情加载失败时禁止保存并支持重试', async ({ appPage, apiMock }) => {
  test.info().annotations.push({ type: 'allow-console', description: 'the server responded with a status of 500' });
  await appPage.goto('/ledger/items');
  let failDetail = true;
  await appPage.route('**/ledger/items/1', async route => {
    if (route.request().method() === 'GET' && failDetail) {
      await route.fulfill({ status: 500, json: { detail: '模拟详情失败' } });
      return;
    }
    await route.fallback();
  });

  await appPage.locator('.n-data-table-tbody button[title="编辑"]').first().click();
  await expect(appPage.getByText('详情加载失败', { exact: true })).toBeVisible();
  const form = appPage.locator('.item-form-dialog');
  await expect(form.getByRole('button', { name: '保存', exact: true })).toBeDisabled();

  failDetail = false;
  await form.getByRole('button', { name: '重试', exact: true }).click();
  await expect(form.getByRole('button', { name: '保存', exact: true })).toBeEnabled();
  await expect(form.getByPlaceholder('补充背景、现状或期望结果，支持 Markdown')).toHaveValue(
    '验收发现的问题，需要确认整改范围。'
  );
  expect(apiMock.updatedItems).toHaveLength(0);
});

test('工时超过一页时小结使用后端全量统计并可翻页', async ({ appPage, apiMock }) => {
  await appPage.route('**/ledger/items/1', async route => {
    if (route.request().method() !== 'GET') {
      await route.fallback();
      return;
    }
    const item = apiMock.items.find(entry => entry.id === 1);
    if (!item) throw new Error('E2E mock 缺少记录 1');
    await route.fulfill({
      json: {
        ...item,
        description: '验收发现的问题，需要确认整改范围。',
        source: null,
        raw_text: null,
        reporter: null,
        completed_at: null,
        ai_meta: null,
        actual_days: 60,
        worklog_count: 60,
        logs: [],
        attachments: []
      }
    });
  });
  await appPage.route('**/ledger/worklogs?**', async route => {
    const url = new URL(route.request().url());
    const page = Number(url.searchParams.get('page') ?? 1);
    const person = { id: 1, username: 'admin', display_name: '管理员', is_active: true };
    await route.fulfill({
      json: {
        items: Array.from({ length: 20 }, (_, index) => ({
          id: (page - 1) * 20 + index + 1,
          item_id: 1,
          item_code: 'TH-1',
          item_title: '客户验收问题',
          title: '工时',
          content: '工作内容',
          dept_id: 1,
          user: person,
          days: 1,
          kind: 'actual',
          work_date: '2026-11-20',
          created_at: '2026-11-20T00:00:00',
          note: null
        })),
        total: 60,
        page,
        pageSize: 20
      }
    });
  });

  await appPage.goto('/ledger/items/1?tab=worklog');
  const panel = appPage.locator('.worklog-panel');
  await expect(panel).toContainText('已报 60 人天');
  await expect(panel).toContainText('60 笔');
  await expect(panel.locator('.worklog-row')).toHaveCount(20);

  await panel.getByRole('button', { name: '下一页', exact: true }).click();
  await expect(panel).toContainText('第 2 / 3 页');
  await expect(panel.locator('.worklog-row')).toHaveCount(20);
});


test('问答带入停滞条件后查询与导出保留筛选，重置时清除', async ({ appPage }) => {
  const queries: URL[] = [];
  appPage.on('request', request => {
    const url = new URL(request.url());
    if (url.pathname.startsWith('/proxy-default/') && url.pathname.endsWith('/ledger/items')) queries.push(url);
  });
  await appPage.goto('/ledger/items?stale_only=1&reporter_id=1&tag_id=1&sort=title');
  await expect.poll(() => queries.length).toBe(1);
  expect(queries[0].searchParams.get('stale_only')).toBe('true');
  expect(queries[0].searchParams.get('reporter_id')).toBe('1');
  expect(queries[0].searchParams.get('tag_id')).toBe('1');
  expect(queries[0].searchParams.get('sort')).toBe('title');
  const exported: URL[] = [];
  await appPage.route('**/ledger/items/export*', route => {
    exported.push(new URL(route.request().url()));
    return route.fulfill({ body: 'spreadsheet', headers: { 'content-type': 'application/octet-stream' } });
  });
  await appPage.getByRole('button', { name: /导出/ }).click();
  await expect.poll(() => exported.length).toBe(1);
  expect(exported[0].searchParams.get('stale_only')).toBe('true');
  await appPage.getByRole('button', { name: '重置筛选' }).click();
  await expect.poll(() => queries.length).toBe(2);
  expect(queries[1].searchParams.has('stale_only')).toBe(false);
  expect(queries[1].searchParams.has('reporter_id')).toBe(false);
  expect(queries[1].searchParams.has('tag_id')).toBe(false);
  await expect(appPage).not.toHaveURL(/stale_only|reporter_id|tag_id/);
});
