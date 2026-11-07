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
      expect(issues, '浏览器控制台必须保持 0 error、0 warning').toEqual([]);
    },
    { auto: true }
  ]
});

export { expect };
