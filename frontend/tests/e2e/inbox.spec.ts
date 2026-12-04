import { expect, test } from './fixtures';

test('分类查询覆盖前 50 条之外的提醒，分页后打开抽屉保留队列', async ({ appPage, apiMock }) => {
  const entries: Api.Reminder.Entry[] = Array.from({ length: 52 }, (_, index) => ({
    kind: index === 51 ? 'due_today' : 'overdue',
    level: index === 51 ? 'warning' : 'danger',
    title: index === 51 ? '今天到期' : '已超期 1 天',
    detail: '',
    item: { ...apiMock.items[0], id: index + 1, code: `TH-${index + 1}`, title: `行动记录 ${index + 1}` }
  }));
  apiMock.items.splice(0, apiMock.items.length, ...entries.map(entry => entry.item));
  const queries: string[] = [];
  let releaseDueToday!: () => void;
  const dueTodayResponse = new Promise<void>(resolve => {
    releaseDueToday = resolve;
  });
  await appPage.route('**/proxy-default/ledger/reminders?**', async route => {
    const params = new URL(route.request().url()).searchParams;
    if (params.get('limit') === '20') queries.push(params.toString());
    if (params.get('kind') === 'due_today') await dueTodayResponse;
    const filtered = entries.filter(entry => !params.get('kind') || entry.kind === params.get('kind'));
    const offset = Number(params.get('offset') ?? 0);
    await route.fulfill({
      json: {
        summary: { total: 52, overdue: 51, due_today: 1, due_soon: 0, stale: 0 },
        items: filtered.slice(offset, offset + Number(params.get('limit') ?? 50))
      }
    });
  });
  await appPage.goto('/inbox');
  const queue = appPage.locator('#workbench-queue');
  await expect(queue).toContainText('展示 1–20 / 共 52 条');
  queries.length = 0;
  const brief = appPage.locator('.daily-brief');
  const originalBrief = await brief.elementHandle();
  await queue.getByRole('button', { name: '今日到期', exact: true }).click();
  try {
    await expect(queue.locator('[aria-busy="true"]')).toBeVisible();
    await expect(brief).toContainText('52 条事项需要关注');
    await expect(appPage.locator('.project-radar')).toBeVisible();
    expect(await originalBrief?.evaluate(element => element.isConnected)).toBe(true);
  } finally {
    releaseDueToday();
  }
  await expect(queue).toContainText('行动记录 52');
  await expect(queue).toContainText('展示 1–1 / 共 1 条');
  await queue.getByRole('button', { name: '全部', exact: true }).click();
  await expect(queue).toContainText('展示 1–20 / 共 52 条');
  await queue.locator('.n-pagination-item').filter({ hasText: /^2$/ }).click();
  await expect(queue).toContainText('展示 21–40 / 共 52 条');
  await queue.getByRole('button', { name: '行动记录 21', exact: true }).click();
  await expect(appPage.locator('.item-drawer')).toContainText('行动记录 21');
  await expect(appPage).toHaveURL(/\/inbox$/);
  await appPage.keyboard.press('Escape');
  await expect(appPage.locator('.item-drawer')).toBeHidden();
  await expect(queue).toContainText('展示 21–40 / 共 52 条');
  expect(queries).toHaveLength(3);
});

test('空态明确提醒口径，个人范围传递到台账，桌面无横向溢出', async ({ appPage }) => {
  await appPage.setViewportSize({ width: 1280, height: 720 });
  await appPage.goto('/inbox');
  const queue = appPage.locator('#workbench-queue');
  await expect(queue).toContainText('当前没有需要提醒的事项');
  await expect(appPage.locator('.project-radar')).toContainText('全部可见项目');
  expect(await appPage.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
  await queue.getByRole('link', { name: '查看我的未闭环记录' }).first().click();
  await expect(appPage).toHaveURL(/view=mine/);
  await expect(appPage).toHaveURL(/status=pending/);
});

test('刷新后保留今日行动范围和分类', async ({ appPage, apiMock }) => {
  await appPage.route('**/proxy-default/ledger/reminders?**', async route => {
    await route.fulfill({
      json: {
        summary: { total: 2, overdue: 1, due_today: 1, due_soon: 0, stale: 0 },
        items: [
          {
            kind: 'overdue',
            level: 'danger',
            title: '已超期 1 天',
            detail: '',
            item: { ...apiMock.items[0], title: '范围保持记录' }
          },
          {
            kind: 'due_today',
            level: 'warning',
            title: '今天到期',
            detail: '',
            item: { ...apiMock.items[1], title: '分类保持记录' }
          }
        ]
      }
    });
  });

  await appPage.goto('/inbox');
  await appPage.getByText('全部可见', { exact: true }).click();
  await expect(appPage).toHaveURL(/scope=all/);

  await appPage.reload();
  await expect(appPage.getByRole('radio', { name: '全部可见' })).toBeChecked();

  const queue = appPage.locator('#workbench-queue');
  await queue.getByRole('button', { name: '今日到期', exact: true }).click();
  await expect(appPage).toHaveURL(/kind=due_today/);

  await appPage.reload();
  await expect(queue.getByRole('button', { name: '今日到期', exact: true })).toHaveAttribute('aria-pressed', 'true');
});

test('范围切换失败时不展示旧范围数据，重试恢复', async ({ appPage, apiMock }) => {
  test.info().annotations.push({ type: 'allow-console', description: '503 (Service Unavailable)' });
  let failAll = true;
  await appPage.route('**/proxy-default/ledger/reminders?**', async route => {
    const all = new URL(route.request().url()).searchParams.get('scope') === 'all';
    if (all && failAll) {
      await route.fulfill({ status: 503, json: { detail: '提醒暂不可用' } });
      return;
    }
    await route.fulfill({
      json: {
        summary: { total: 1, overdue: 1, due_today: 0, due_soon: 0, stale: 0 },
        items: [
          {
            kind: 'overdue',
            level: 'danger',
            title: '已超期 1 天',
            detail: '',
            item: { ...apiMock.items[0], title: all ? '全部范围记录' : '个人范围记录' }
          }
        ]
      }
    });
  });
  await appPage.goto('/inbox');
  await expect(appPage.locator('#workbench-queue')).toContainText('个人范围记录');
  await appPage.getByText('全部可见', { exact: true }).click();
  await expect(appPage.getByRole('heading', { name: '今日行动加载失败' })).toBeVisible();
  await expect(appPage.getByText('个人范围记录', { exact: true })).toHaveCount(0);
  failAll = false;
  await appPage.getByRole('button', { name: '重试', exact: true }).click();
  await expect(appPage.locator('#workbench-queue')).toContainText('全部范围记录');
  await expect(appPage.locator('#workbench-queue').getByRole('link').first()).toHaveAttribute('href', /view=all/);
});

test('快速切换范围后，较晚返回的旧请求不能覆盖当前范围', async ({ appPage, apiMock }) => {
  let releaseAll: () => void = () => {};
  const allPending = new Promise<void>(resolve => {
    releaseAll = resolve;
  });
  let allStarted: () => void = () => {};
  const started = new Promise<void>(resolve => {
    allStarted = resolve;
  });
  await appPage.route('**/proxy-default/ledger/reminders?**', async route => {
    const all = new URL(route.request().url()).searchParams.get('scope') === 'all';
    if (all) {
      allStarted();
      await allPending;
    }
    await route.fulfill({
      json: {
        summary: { total: 1, overdue: 1, due_today: 0, due_soon: 0, stale: 0 },
        items: [
          {
            kind: 'overdue',
            level: 'danger',
            title: '已超期 1 天',
            detail: '',
            item: { ...apiMock.items[0], title: all ? '过期响应记录' : '当前个人记录' }
          }
        ]
      }
    });
  });
  await appPage.goto('/inbox');
  await expect(appPage.locator('#workbench-queue')).toContainText('当前个人记录');
  await appPage.getByText('全部可见', { exact: true }).click();
  await started;
  await appPage.getByText('我负责的', { exact: true }).click();
  await expect(appPage.locator('#workbench-queue')).toContainText('当前个人记录');
  const response = appPage.waitForResponse(url => url.url().includes('scope=all'));
  releaseAll();
  await response;
  await expect(appPage.locator('#workbench-queue')).toContainText('当前个人记录');
  await expect(appPage.getByText('过期响应记录', { exact: true })).toHaveCount(0);
});
