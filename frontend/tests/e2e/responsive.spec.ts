import { expect, test } from './fixtures';

test('390px 桌面浏览器窄屏下台账无横向滚动，新建弹窗内容可滚动', async ({ appPage }) => {
  await appPage.setViewportSize({ width: 390, height: 844 });
  await appPage.goto('/records/ledger');
  await expect(appPage.locator('.n-data-table-tbody .n-data-table-tr')).toHaveCount(10);

  const overflow = await appPage.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth
  );
  expect(overflow).toBeLessThanOrEqual(1);

  await appPage.getByRole('button', { name: /新建记录/ }).click();
  await expect(appPage.getByRole('dialog')).toBeVisible();

  const scroller = appPage.locator('.n-card__content-scrollbar .n-scrollbar-container');
  const metrics = await scroller.evaluate(element => ({
    clientHeight: element.clientHeight,
    scrollHeight: element.scrollHeight
  }));
  expect(metrics.scrollHeight).toBeGreaterThan(metrics.clientHeight);

  await scroller.evaluate(element => {
    element.scrollTop = element.scrollHeight;
  });
  await expect(appPage.getByPlaceholder('谁提的、哪个群、哪次会议')).toBeInViewport();
});
