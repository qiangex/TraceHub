import { expect, test } from './fixtures';

test('项目页默认卡片，可切换紧凑表格并分页', async ({ appPage }) => {
  await appPage.goto('/ledger/projects');

  await expect(appPage.locator('.project-card')).toHaveCount(12);

  await appPage.locator('.project-view-switch .n-radio-button').filter({ hasText: '紧凑' }).click();
  const rows = appPage.locator('.n-data-table-tbody .n-data-table-tr');
  await expect(rows).toHaveCount(10);
  await expect(appPage.getByRole('columnheader', { name: '序号' })).toBeVisible();
  await expect(appPage.getByRole('columnheader', { name: '项目名称' })).toBeVisible();
  await expect(appPage.getByRole('columnheader', { name: '负责人' })).toBeVisible();
  await expect(appPage.getByRole('columnheader', { name: '创建时间' })).toBeVisible();
  await expect(appPage.getByRole('columnheader', { name: '闭环进度' })).toBeVisible();
  await expect(appPage.getByRole('columnheader', { name: '风险' })).toBeVisible();
  await expect(rows.first().locator('.n-data-table-td').nth(3)).toHaveText(/^\d{4}-\d{2}-\d{2}$/);
  await expect(appPage.getByRole('button', { name: '编辑项目' }).first()).toBeVisible();
  await expect(appPage.getByRole('button', { name: '更多项目操作' }).first()).toBeVisible();

  await appPage.locator('.n-pagination-item').filter({ hasText: /^2$/ }).click();
  await expect(rows).toHaveCount(2);
  await expect(rows.first().locator('.n-data-table-td').first()).toHaveText('11');

  await appPage.locator('.project-view-switch .n-radio-button').filter({ hasText: '卡片' }).click();
  await expect(appPage.locator('.project-card')).toHaveCount(12);
});

test('无项目时展示引导空态，不显示无意义的零值筛选栏', async ({ appPage, apiMock }) => {
  apiMock.projects.splice(0);
  apiMock.summaries.splice(0);

  await appPage.goto('/ledger/projects');

  await expect(appPage.getByRole('heading', { name: '建立第一个项目' })).toBeVisible();
  await expect(appPage.getByText('项目组合 · 从归口开始')).toBeVisible();
  await expect(appPage.getByRole('button', { name: '新建第一个项目' })).toBeVisible();
  await expect(appPage.getByText('全部 0')).toHaveCount(0);
  await expect(appPage.locator('.project-pulse')).toHaveCount(0);
});

test('刷新后保留项目状态和布局模式', async ({ appPage }) => {
  await appPage.goto('/ledger/projects');
  await appPage.locator('.n-radio-button').filter({ hasText: '已归档' }).click();
  await appPage.locator('.project-view-switch .n-radio-button').filter({ hasText: '紧凑' }).click();

  await expect(appPage).toHaveURL(/status=archived/);
  await expect(appPage).toHaveURL(/layout=table/);

  await appPage.reload();
  await expect(appPage.getByRole('radio', { name: /已归档/ })).toBeChecked();
  await expect(appPage.getByRole('radio', { name: '紧凑' })).toBeChecked();
  await expect(appPage.locator('.n-data-table-tbody .n-data-table-tr')).toHaveCount(1);
});

test('1280 宽桌面下紧凑表格仍显示风险与操作列', async ({ appPage }) => {
  await appPage.setViewportSize({ width: 1280, height: 800 });
  await appPage.goto('/ledger/projects');
  await appPage.locator('.project-view-switch .n-radio-button').filter({ hasText: '紧凑' }).click();

  const metrics = await appPage.locator('.n-data-table-base-table').evaluate(element => ({
    clientWidth: element.clientWidth,
    scrollWidth: element.scrollWidth
  }));

  expect(metrics.scrollWidth).toBeLessThanOrEqual(metrics.clientWidth + 1);
  await expect(appPage.getByRole('columnheader', { name: '风险' })).toBeVisible();
  await expect(appPage.getByRole('button', { name: '更多项目操作' }).first()).toBeVisible();
});

test('无项目写权限时只读，不显示新建、编辑和删除入口', async ({ appPage, apiMock }) => {
  apiMock.permissions.splice(0, apiMock.permissions.length);
  await appPage.goto('/ledger/projects');

  await expect(appPage.locator('.project-card')).toHaveCount(12);
  await expect(appPage.getByRole('button', { name: /新建项目/ })).toHaveCount(0);
  await expect(appPage.getByRole('button', { name: '编辑' })).toHaveCount(0);
  await expect(appPage.getByRole('button', { name: '更多项目操作' })).toHaveCount(0);
});

test('未归类入口只打开未归类记录', async ({ appPage, apiMock }) => {
  const template = apiMock.items[0];
  const unassignedItem = {
    ...template,
    id: 900,
    code: 'TH-900',
    title: '未归类记录',
    project_id: null,
    project: null
  };

  apiMock.items.push(unassignedItem);
  apiMock.summaries.push({
    project_id: 0,
    name: '未归类',
    dept_id: null,
    dept_name: null,
    total: 1,
    pending: 1,
    in_progress: 0,
    done: 0,
    on_hold: 0,
    wont_do: 0,
    overdue: 0,
    stale: 0
  });

  await appPage.goto('/ledger/projects');
  await appPage
    .locator('.project-card')
    .filter({ hasText: '未归类' })
    .getByRole('link', { name: '未归类' })
    .click();

  await expect(appPage).toHaveURL(/ledger\/items\?.*project_id=0/);
  await expect(appPage.locator('.n-data-table-tbody').getByText('未归类记录')).toBeVisible();
  await expect(appPage.locator('.n-data-table-tbody .n-data-table-tr')).toHaveCount(1);
});

test('刷新项目汇总失败时保留旧数据并提示重试', async ({ appPage, apiMock }) => {
  await appPage.goto('/ledger/projects');
  await expect(appPage.locator('.project-card')).toHaveCount(12);

  apiMock.projectSummaryError = 500;
  test
    .info()
    .annotations.push({
      type: 'allow-console',
      description: 'Failed to load resource: the server responded with a status of 500'
    });

  await appPage.getByRole('button', { name: '编辑' }).first().click();
  await appPage.getByRole('button', { name: '保存', exact: true }).click();
  await appPage.getByRole('button', { name: '确认保存' }).click();

  await expect(appPage.getByText('刷新失败，当前显示的是上次加载结果。')).toBeVisible();
  await expect(appPage.locator('.project-card')).toHaveCount(12);
});
