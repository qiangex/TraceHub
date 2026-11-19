import { expect, test } from './fixtures';

test('看板按列显示总数，并可展开结束归档', async ({ appPage }) => {
  await appPage.goto('/ledger/board');

  await expect(appPage.locator('.th-board-lane')).toHaveCount(3);
  await expect(
    appPage.locator('.th-board-lane').filter({ hasText: '待处理' }).locator('.th-board-lane__count')
  ).toHaveText('3');
  await expect(
    appPage.locator('.th-board-lane').filter({ hasText: '处理中' }).locator('.th-board-lane__count')
  ).toHaveText('3');

  await appPage.getByRole('button', { name: /已结束归档/ }).click();
  await expect(appPage.locator('.th-board-archive__group')).toHaveCount(2);
  await expect(
    appPage.locator('.th-board-archive__group').filter({ hasText: '已完成' }).locator('.th-board-archive__group-count')
  ).toHaveText('3');
});

test('单列超过一页时只加载一页，点击后可继续加载', async ({ appPage, apiMock }) => {
  const template = apiMock.items[0];

  for (let index = 0; index < 55; index += 1) {
    apiMock.items.push({
      ...template,
      id: 1000 + index,
      code: `TH-${1000 + index}`,
      title: `看板分页记录 ${index}`,
      status: 'pending'
    });
  }

  await appPage.goto('/ledger/board');

  const pending = appPage.locator('.th-board-lane').filter({ hasText: '待处理' });
  await expect(pending.locator('.th-board-lane__count')).toHaveText('50 / 58');

  await pending.getByRole('button', { name: /加载更多/ }).click();
  await expect(pending.locator('.th-board-lane__count')).toHaveText('58');
  await expect(pending.getByRole('button', { name: /加载更多/ })).toBeHidden();
});

test('拖拽卡片后状态更新并刷新两列', async ({ appPage, apiMock }) => {
  await appPage.goto('/ledger/board');

  const pending = appPage.locator('.th-board-lane').filter({ hasText: '待处理' });
  const inProgress = appPage.locator('.th-board-lane').filter({ hasText: '处理中' });
  const firstCard = pending.locator('.th-board-card-wrap').first();

  await firstCard.dragTo(inProgress);

  await expect(pending.locator('.th-board-lane__count')).toHaveText('2');
  await expect(inProgress.locator('.th-board-lane__count')).toHaveText('4');
  await expect(appPage.getByText('TH-1 已流转')).toBeVisible();
  expect(apiMock.statusChanges).toEqual([{ id: 1, to: 'in_progress' }]);
});

test('状态更新失败时不提示成功，列数量保持不变', async ({ appPage, apiMock }) => {
  test
    .info()
    .annotations.push({ type: 'allow-console', description: 'Failed to load resource: the server responded with a status of 403' });
  apiMock.statusChangeError = 403;
  await appPage.goto('/ledger/board');

  const pending = appPage.locator('.th-board-lane').filter({ hasText: '待处理' });
  const inProgress = appPage.locator('.th-board-lane').filter({ hasText: '处理中' });

  await pending.locator('.th-board-card-wrap').first().dragTo(inProgress);

  await expect(appPage.getByText('没有访问该功能的权限')).toBeVisible();
  await expect(appPage.getByText('TH-1 已流转')).toBeHidden();
  await expect(pending.locator('.th-board-lane__count')).toHaveText('3');
  await expect(inProgress.locator('.th-board-lane__count')).toHaveText('3');
  expect(apiMock.statusChanges).toEqual([]);
});

test('无编辑权限时看板只读，不能拖拽或打开状态菜单', async ({ appPage, apiMock }) => {
  apiMock.permissions.splice(0, apiMock.permissions.length);
  await appPage.goto('/ledger/board');

  await expect(appPage.getByText('只读：当前账号无编辑权限')).toBeVisible();
  expect(await appPage.locator('.th-board-card-wrap').first().evaluate(element => (element as HTMLElement).draggable)).toBe(
    false
  );
  await expect(appPage.getByTitle('更改状态')).toHaveCount(0);
});

test('点击看板卡片在抽屉中查看记录详情，不跳转页面', async ({ appPage }) => {
  await appPage.goto('/ledger/board');

  const firstCard = appPage.locator('.th-board-lane').filter({ hasText: '待处理' }).locator('.board-card').first();
  await firstCard.locator('.board-card__title').click();

  const drawer = appPage.locator('.n-drawer').filter({ hasText: '记录详情' });
  await expect(drawer).toBeVisible();
  await expect(drawer).toContainText('TH-1');
  await expect(appPage).toHaveURL(/\/ledger\/board/);

  await appPage.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
  await expect(appPage.locator('.th-board-lane')).toHaveCount(3);
});
