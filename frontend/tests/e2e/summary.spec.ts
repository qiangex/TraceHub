import { expect, test } from './fixtures';

test('刷新后保留周报周期', async ({ appPage }) => {
  await appPage.goto('/summary/reports');
  const thirtyDays = appPage.getByRole('tab', { name: /30/ });

  await thirtyDays.click();
  await expect(appPage).toHaveURL(/range=30/);
  await expect(thirtyDays).toHaveAttribute('aria-selected', 'true');

  await appPage.reload();
  await expect(appPage.getByRole('tab', { name: /30/ })).toHaveAttribute('aria-selected', 'true');
});


function report(title: string) {
  const person = { id: 1, username: 'admin', display_name: '管理员', dept_id: 1, dept_name: '平台工程部', is_active: true };
  const log = { id: 1, item_id: null, item_code: '', item_title: '', title, content: title, project_id: null, project_name: null, dept_id: 1, dept_name: '平台工程部', user: person, work_date: '2026-11-19', days: 1, kind: 'actual', note: null, created_at: '2026-11-19T12:00:00' };
  return { start: null, end: null, total_days: 1, total_items: 1, text: title, groups: [{ user: person, days: 1, entries: [{ item_id: null, code: '', title, project_name: null, days: 1, worklog_count: 1, last_work_date: '2026-11-19', worklogs: [log] }] }] };
}

test('工时旧筛选慢响应不会覆盖新筛选结果', async ({ appPage }) => {
  let count = 0;
  let firstCompleted = false;
  let release: () => void = () => {};
  const firstGate = new Promise<void>(resolve => { release = resolve; });
  await appPage.route('**/ledger/worklogs/summary*', route => route.fulfill({ json: { total_days: 1, total_count: 1, item_count: 1, by_month: [], by_user: [], by_project: [] } }));
  await appPage.route('**/ledger/worklogs/report*', async route => {
    const index = ++count;
    if (index === 1) await firstGate;
    await route.fulfill({ json: report(index === 1 ? '旧筛选结果' : '新筛选结果') });
    if (index === 1) firstCompleted = true;
  });
  try {
    await appPage.goto('/summary/worklogs');
    await expect.poll(() => count).toBe(1);
    await appPage.locator('.worklog-filter-field--period .n-base-selection').click();
    await appPage.locator('.n-base-select-option').filter({ hasText: /^上月$/ }).click();
    await expect(appPage.getByText('新筛选结果', { exact: true }).first()).toBeVisible();
    release();
    await expect.poll(() => firstCompleted).toBe(true);
    await expect(appPage.getByText('旧筛选结果', { exact: true })).toHaveCount(0);
    await expect(appPage.getByText('新筛选结果', { exact: true }).first()).toBeVisible();
  } finally {
    release();
  }
});
