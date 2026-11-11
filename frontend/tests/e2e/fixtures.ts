import { expect, test as base } from '@playwright/test';
import type { Page } from '@playwright/test';
import { installApiMock } from './mock-api';
import type { ApiMock } from './mock-api';

interface Fixtures {
  apiMock: ApiMock;
  appPage: Page;
  consoleIssues: string[];
}

export const test = base.extend<Fixtures>({
  apiMock: async ({ page }, use) => {
    const apiMock = await installApiMock(page);
    await use(apiMock);
  },
  appPage: async ({ page, apiMock: _apiMock }, use) => {
    await page.addInitScript(() => {
      window.localStorage.setItem('TH_token', JSON.stringify('e2e-token'));
    });
    await use(page);
  },
  consoleIssues: [
    async ({ page }, use) => {
      const issues: string[] = [];

      page.on('console', message => {
        if (message.type() === 'error' || message.type() === 'warning') {
          issues.push(`${message.type()}: ${message.text()}`);
        }
      });
      page.on('pageerror', error => issues.push(`pageerror: ${error.message}`));

      await use(issues);

      // 失败路径用例会故意触发 4xx/5xx；只放行用例显式声明的日志，避免把真实报错一起吞掉。
      const allowed = test
        .info()
        .annotations.filter(annotation => annotation.type === 'allow-console')
        .map(annotation => annotation.description ?? '');
      const unexpected = issues.filter(issue => !allowed.some(pattern => issue.includes(pattern)));

      expect(unexpected, '浏览器控制台必须保持 0 error、0 warning').toEqual([]);
    },
    { auto: true }
  ]
});

export { expect };
