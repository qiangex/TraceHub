import { expect, test } from './fixtures';

test('未登录访问台账会进入登录页，登录后可继续进入台账', async ({ page, apiMock: _apiMock }) => {
  await page.goto('/ledger/items');

  await expect.poll(() => new URL(page.url()).pathname).toBe('/login');
  expect(new URL(page.url()).searchParams.get('redirect')).toBe('/ledger/items');
  await expect(page.locator('.n-layout-sider')).toHaveCount(0);
  await page.getByPlaceholder('请输入用户名').fill('admin');
  await page.getByPlaceholder('请输入密码').fill('admin123');
  await page.getByRole('button', { name: '确认' }).click();

  await expect.poll(() => new URL(page.url()).pathname).toBe('/inbox');
  await page.getByRole('menuitem', { name: '台账管理' }).click();
  await page.getByRole('menuitem', { name: '记录台账' }).click();

  await expect.poll(() => new URL(page.url()).pathname).toBe('/ledger/items');
  await expect(page.getByText('客户验收问题')).toBeVisible();
});
