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
