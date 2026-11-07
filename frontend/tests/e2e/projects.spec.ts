import { expect, test } from './fixtures';

test('项目页默认卡片，可切换紧凑表格并分页选择', async ({ appPage }) => {
  await appPage.goto('/records/projects');

  await expect(appPage.locator('.project-card')).toHaveCount(12);

  await appPage.locator('.project-view-switch .n-radio-button').filter({ hasText: '紧凑' }).click();
  const rows = appPage.locator('.n-data-table-tbody .n-data-table-tr');
  await expect(rows).toHaveCount(10);
  await expect(appPage.getByRole('columnheader', { name: '风险' })).toBeVisible();
  await expect(appPage.getByRole('button', { name: '编辑项目' }).first()).toBeVisible();
  await expect(appPage.getByRole('button', { name: '更多项目操作' }).first()).toBeVisible();

  await appPage.locator('.n-data-table-tbody .n-checkbox').first().click();
  await expect(appPage.getByText('已选择 1 个项目')).toBeVisible();

  await appPage.locator('.n-pagination-item').filter({ hasText: /^2$/ }).click();
  await expect(rows).toHaveCount(2);

  await appPage.locator('.project-view-switch .n-radio-button').filter({ hasText: '卡片' }).click();
  await expect(appPage.locator('.project-card')).toHaveCount(12);
});

test('1280 宽桌面下紧凑表格仍显示风险与操作列', async ({ appPage }) => {
  await appPage.setViewportSize({ width: 1280, height: 800 });
  await appPage.goto('/records/projects');
  await appPage.locator('.project-view-switch .n-radio-button').filter({ hasText: '紧凑' }).click();

  const metrics = await appPage.locator('.n-data-table-base-table').evaluate(element => ({
    clientWidth: element.clientWidth,
    scrollWidth: element.scrollWidth
  }));

  expect(metrics.scrollWidth).toBeLessThanOrEqual(metrics.clientWidth + 1);
  await expect(appPage.getByRole('columnheader', { name: '风险' })).toBeVisible();
  await expect(appPage.getByRole('button', { name: '更多项目操作' }).first()).toBeVisible();
});
