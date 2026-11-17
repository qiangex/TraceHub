import { expect, test } from './fixtures';

const themePages = [
  { path: '/summary/reports', selector: '.report-page', variable: '--report-ink', value: '#f0eadc' },
  { path: '/search', selector: '.search-page', variable: '--search-doc-accent', value: '#4fd1c5' },
  { path: '/ledger/projects', selector: '.th-projects', variable: '--th-project-hero-ink', value: '#eef3fa' },
  { path: '/inbox', selector: '.th-workbench', variable: '--th-wb-ink', value: '#eef3fa' }
];

test('业务页深色模式使用页面级语义变量', async ({ appPage }) => {
  await appPage.addInitScript(() => window.localStorage.removeItem('TH_themeSettings'));

  for (const item of themePages) {
    await appPage.goto(item.path);
    await appPage.getByRole('button', { name: '主题模式' }).click();
    await expect.poll(() => appPage.evaluate(() => document.documentElement.classList.contains('dark'))).toBe(true);

    const value = await appPage
      .locator(item.selector)
      .evaluate((element, variable) => getComputedStyle(element).getPropertyValue(variable).trim(), item.variable);

    expect(value).toBe(item.value);
    expect(await appPage.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)).toBe(
      false
    );
  }
});

test('登录页深色模式使用页面级语义变量', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('button', { name: '主题模式' }).click();
  await expect.poll(() => page.evaluate(() => document.documentElement.classList.contains('dark'))).toBe(true);

  const value = await page
    .locator('.login-page')
    .evaluate(element => getComputedStyle(element).getPropertyValue('--login-page-start').trim());

  expect(value).toBe('#070d16');
});

test('刷新后保留深色模式', async ({ appPage }) => {
  await appPage.goto('/inbox');
  await appPage.getByRole('button', { name: '主题模式' }).click();
  await expect.poll(() => appPage.evaluate(() => document.documentElement.classList.contains('dark'))).toBe(true);

  await appPage.reload();

  await expect.poll(() => appPage.evaluate(() => document.documentElement.classList.contains('dark'))).toBe(true);
});
