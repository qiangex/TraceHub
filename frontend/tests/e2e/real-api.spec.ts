import { expect, test } from '@playwright/test';

test.describe('真实后端冒烟', () => {
  test.skip(
    process.env.E2E_REAL_API !== '1',
    '默认使用 mock；先启动后端，再设置 E2E_REAL_API=1 运行真实链路'
  );

  test('管理员可以登录并打开台账', async ({ page }) => {
    await page.goto('/login');
    await page.getByPlaceholder('请输入用户名').fill(process.env.E2E_USERNAME ?? 'admin');
    await page.getByPlaceholder('请输入密码').fill(process.env.E2E_PASSWORD ?? 'admin123');
    await page.getByRole('button', { name: '确认' }).click();

    await expect(page).toHaveURL(/\/inbox/, { timeout: 20_000 });
    await page.goto('/records/ledger');
    await expect(page.getByRole('button', { name: /新建记录/ })).toBeVisible();
  });
});
