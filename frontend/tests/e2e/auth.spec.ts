import { expect, test } from './fixtures';

test('未登录访问台账会进入登录页，登录后可继续进入台账', async ({ page, apiMock: _apiMock }) => {
  await page.goto('/ledger/items');

  await expect.poll(() => new URL(page.url()).pathname).toBe('/login');
  expect(new URL(page.url()).searchParams.get('redirect')).toBe('/ledger/items');
  await expect(page.locator('.n-layout-sider')).toHaveCount(0);
  await expect(page.getByRole('heading', { name: '登录工作台' })).toBeVisible();
  await expect(page.getByText('让每一次研发与运维动作')).toBeVisible();
  await expect(page.getByPlaceholder('请输入用户名')).toHaveValue('admin');
  await expect(page.getByPlaceholder('请输入密码')).toHaveValue('tracehub!123');
  await page.getByPlaceholder('请输入用户名').fill('admin');
  await page.getByPlaceholder('请输入密码').fill('tracehub!123');
  await page.getByRole('button', { name: '进入工作台' }).click();

  await expect.poll(() => new URL(page.url()).pathname, { timeout: 15_000 }).toBe('/inbox');
  await page.getByRole('menuitem', { name: '台账管理' }).click();
  await page.getByRole('menuitem', { name: '记录台账' }).click();

  await expect.poll(() => new URL(page.url()).pathname).toBe('/ledger/items');
  await expect(page.getByText('客户验收问题')).toBeVisible();
});

test('登录提交后端支持的长用户名和带空格密码', async ({ page, apiMock: _apiMock }) => {
  const username = 'review-long-account-name';
  const password = 'test password with spaces';
  await page.route('**/proxy-default/system/auth/login', async route => {
    expect(route.request().postDataJSON()).toEqual({ username, password });
    await route.fallback({ postData: { username: 'admin', password: 'tracehub!123' } });
  });
  await page.goto('/login');
  await page.getByPlaceholder('请输入用户名').fill(username);
  await page.getByPlaceholder('请输入密码').fill(password);
  await page.getByRole('button', { name: '进入工作台' }).click();
  await expect(page).toHaveURL(/\/inbox/);
});

test('登录页在常见桌面尺寸下自适应且无横向溢出', async ({ page, apiMock: _apiMock }) => {
  const viewports = [
    { width: 1024, height: 600 },
    { width: 1280, height: 720 },
    { width: 1920, height: 1080 }
  ];

  for (const viewport of viewports) {
    await page.setViewportSize(viewport);
    await page.goto('/login');

    await expect(page.getByRole('heading', { name: '登录工作台' })).toBeVisible();
    await expect(page.getByPlaceholder('请输入用户名')).toBeVisible();

    const hasHorizontalOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth
    );
    const hasVerticalOverflow = await page.evaluate(
      () => document.documentElement.scrollHeight > document.documentElement.clientHeight
    );
    const panelScrollable = await page.evaluate(() => {
      const panel = document.querySelector('.login-form-panel');

      return panel ? panel.scrollHeight > panel.clientHeight : false;
    });

    expect(hasHorizontalOverflow).toBe(false);
    expect(hasVerticalOverflow).toBe(false);
    expect(panelScrollable).toBe(false);
  }
});

test('登录页在超高屏幕上保持紧凑构图并垂直居中', async ({ page, apiMock: _apiMock }) => {
  await page.setViewportSize({ width: 2560, height: 1440 });
  await page.goto('/login');

  await expect(page.getByRole('heading', { name: '登录工作台' })).toBeVisible();

  const frameBox = await page.locator('.login-page__frame').boundingBox();

  expect(frameBox).not.toBeNull();
  expect(frameBox!.height).toBeLessThanOrEqual(1200);
  expect(frameBox!.y).toBeGreaterThan(0);
  expect(frameBox!.y + frameBox!.height).toBeLessThan(1440);

  const rootOverflow = await page.evaluate(() => getComputedStyle(document.documentElement).overflow);

  expect(rootOverflow).toBe('hidden');
});

test('空表单提交只展示校验提示，不产生页面错误', async ({ page, apiMock: _apiMock }) => {
  await page.goto('/login');
  await page.getByPlaceholder('请输入用户名').fill('');
  await page.getByPlaceholder('请输入密码').fill('');

  await page.getByRole('button', { name: '进入工作台' }).click();

  const feedback = page.locator('.n-form-item-feedback');

  await expect(feedback.filter({ hasText: '请输入用户名' })).toBeVisible();
  await expect(feedback.filter({ hasText: '请输入密码' })).toBeVisible();
});

test('英文文案在低高度桌面下不裁切', async ({ page, apiMock: _apiMock }) => {
  await page.addInitScript(() => {
    window.localStorage.setItem('TH_lang', JSON.stringify('en-US'));
  });
  await page.setViewportSize({ width: 1024, height: 600 });
  await page.goto('/login');

  await expect(page.getByText('End-to-end traceability')).toBeVisible();

  const brandOverflow = await page.locator('.login-brand-panel__content').evaluate(el => {
    return el.scrollHeight > el.clientHeight;
  });

  expect(brandOverflow).toBe(false);
});

test('登录输入框内容在框内垂直居中', async ({ page, apiMock: _apiMock }) => {
  await page.setViewportSize({ width: 2560, height: 1440 });
  await page.goto('/login');
  await expect(page.locator('.login-input')).toHaveCount(2);

  const gaps = await page.evaluate(() => {
    return [...document.querySelectorAll('.login-input')].map(wrapper => {
      const input = wrapper.querySelector('input');

      if (!input) return null;

      const wrapperRect = wrapper.getBoundingClientRect();
      const inputRect = input.getBoundingClientRect();

      return {
        top: inputRect.top - wrapperRect.top,
        bottom: wrapperRect.bottom - inputRect.bottom
      };
    });
  });

  expect(gaps).toHaveLength(2);
  gaps.forEach(gap => {
    expect(gap).not.toBeNull();
    expect(Math.abs(gap!.top - gap!.bottom)).toBeLessThan(1);
  });
});
