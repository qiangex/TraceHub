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
