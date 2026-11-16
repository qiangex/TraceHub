import { expect, test } from './fixtures';

async function askCustom(appPage: import('@playwright/test').Page, question: string) {
  await appPage.getByPlaceholder('例如：上周客户 A 项目提的那些问题处理完了吗').fill(question);
  await appPage.getByRole('button', { name: '开始检索' }).click();
}

test('结构化查询只展示记录，不混入资料线索', async ({ appPage }) => {
  await appPage.goto('/search');
  await expect(appPage.getByRole('menuitem', { name: '智能检索' })).toBeVisible();
  await appPage.getByRole('button', { name: /今天到期的记录/ }).click();

  await expect(appPage.getByRole('heading', { name: '支撑记录' })).toBeVisible();
  await expect(appPage.getByRole('heading', { name: '原文线索' })).toHaveCount(0);
  await expect(appPage.locator('.search-result__deck')).toContainText('0 份资料');
  await expect(appPage.getByRole('button', { name: '去资料库核对' })).toHaveCount(0);
});

test('零命中时提供放宽时间、去台账和改问题三个出口', async ({ appPage }) => {
  await appPage.goto('/search');
  await askCustom(appPage, '今天到期的超期问题');

  await expect(appPage.getByRole('heading', { name: '没有找到匹配记录或资料' })).toBeVisible();
  await expect(appPage.getByRole('button', { name: '放宽时间，去台账' })).toBeVisible();
  await expect(appPage.getByRole('button', { name: '去台账核对' })).toBeVisible();
  await expect(appPage.getByRole('button', { name: '修改问题' })).toBeVisible();
});

test('零命中去台账时会去掉时间条件并保留其余筛选', async ({ appPage }) => {
  await appPage.goto('/search');
  await askCustom(appPage, '今天到期的超期问题');
  await expect(appPage.getByRole('button', { name: '放宽时间，去台账' })).toBeVisible();

  await appPage.getByRole('button', { name: '放宽时间，去台账' }).click();

  await expect(appPage).toHaveURL(/\/ledger\/items/);
  await expect(appPage).toHaveURL(/overdue_only=1/);
  await expect(appPage).not.toHaveURL(/due_after/);
  await expect(appPage).not.toHaveURL(/due_before/);
});

test('资料命中抽屉优先展示片段，并支持翻页和原文定位', async ({ appPage }) => {
  await appPage.goto('/search');
  await appPage.getByRole('button', { name: /找接口规范里的权限校验要求/ }).click();

  await expect(appPage.getByRole('heading', { name: '原文线索' })).toBeVisible();
  await expect(appPage.getByText('另有 1 份相同文件')).toBeVisible();

  await appPage.locator('.search-document-item').first().click();
  const drawer = appPage.locator('.search-document-drawer');
  const drawerPanel = appPage.locator('.n-drawer');
  await expect(drawer).toBeVisible();
  await expect(drawerPanel.getByText('第 1 / 2 份')).toBeVisible();
  await expect(drawer.getByRole('button', { name: '在原文中定位' })).toBeVisible();
  await expect(drawer.locator('.search-document-snippet__quote mark').first()).toBeVisible();
  await expect(drawer.getByText('另有 1 份相同文件已合并')).toBeVisible();
  await expect(drawer.getByText('版本数量')).toBeVisible();

  await drawerPanel.getByRole('button', { name: '下一份' }).click();
  await expect(drawerPanel.getByText('第 2 / 2 份')).toBeVisible();
  await expect(drawer.getByRole('button', { name: '查看原文' })).toBeVisible();

  await drawerPanel.getByRole('button', { name: '上一份' }).click();
  await drawer.getByRole('button', { name: '在原文中定位' }).click();
  const previewModal = appPage.locator('.n-modal').filter({ hasText: '资料预览' });
  await expect(previewModal).toBeVisible();
  await expect(appPage.locator('.library-preview__target')).toHaveText('权限校验');

  // 工具条在弹窗头部固定区，正文滚动容器之外。
  const toolbar = previewModal.locator('.preview-dialog__meta');
  await expect(toolbar.getByRole('button', { name: '下载原文件' })).toBeVisible();
  expect(
    await toolbar.evaluate(element => {
      const scrollRegion = element.closest('.n-card__content-scrollbar');
      return Boolean(element.closest('.n-card-header')) && scrollRegion === null;
    })
  ).toBe(true);
});
