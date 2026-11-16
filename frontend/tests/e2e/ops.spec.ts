import type { Route } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { expect, test } from './fixtures';

const NOW = '2026-11-05T02:00:00';

const unit: Api.Ops.UnitDetail = {
  id: 1,
  code: 'HUADONG',
  name: '华东制造集团',
  short_name: '华东制造',
  unit_type: 'client',
  industry: '装备制造',
  region: '上海',
  status: 'active',
  dept_id: 1,
  dept_name: '平台工程部',
  owner: {
    id: 2,
    username: 'zhangwei',
    display_name: '张伟',
    dept_id: 1,
    dept_name: '平台工程部',
    is_active: true
  },
  created_by_id: 1,
  is_locked: false,
  locked_at: null,
  delete_requested_at: null,
  deleted_at: null,
  purge_after: null,
  server_count: 1,
  deployment_count: 1,
  database_count: 1,
  created_at: NOW,
  updated_at: NOW,
  contact_name: '王敏',
  contact_phone: '13800000000',
  contact_email: 'wangmin@example.com',
  address: '上海市浦东新区世纪大道 100 号',
  remark: '核心生产环境，变更需提前一天通知。',
  creator: {
    id: 1,
    username: 'admin',
    display_name: '管理员',
    dept_id: 1,
    dept_name: '平台工程部',
    is_active: true
  },
  locked_by_id: null,
  locker: null,
  deleted_by_id: null,
  deleter: null,
  pending_delete_request: null
};

const servers: Api.Ops.Server[] = [
  {
    id: 11,
    unit_id: 1,
    name: '生产应用服务器',
    environment_type: 'production',
    server_type: 'cloud',
    host: '10.0.0.8',
    ssh_port: 22,
    os: 'Ubuntu 24.04',
    login_username: 'deploy',
    has_secret: true,
    secret_masked: '••••••••',
    secret_updated_at: NOW,
    status: 'running',
    remark: '主应用节点',
    deleted_at: null,
    created_at: NOW,
    updated_at: NOW
  }
];

const deployments: Api.Ops.Deployment[] = [
  {
    id: 21,
    unit_id: 1,
    server_id: 11,
    app_name: '订单中心',
    app_version: 'v2.4.1',
    install_path: '/opt/order',
    deployer_id: 2,
    deployer_name: '张伟',
    deployed_at: NOW,
    status: 'running',
    remark: '双节点部署',
    database_ids: [31],
    deleted_at: null,
    created_at: NOW,
    updated_at: NOW
  }
];

const databases: Api.Ops.Database[] = [
  {
    id: 31,
    unit_id: 1,
    server_id: 11,
    name: '订单库',
    db_type: 'postgresql',
    host: '10.0.0.9',
    port: 5432,
    database_name: 'orders',
    username: 'order_app',
    has_secret: true,
    secret_masked: '••••••••',
    secret_updated_at: NOW,
    version: '16',
    purpose: '订单主数据',
    backup_policy: '每日 02:00 全量备份',
    last_backup_at: NOW,
    status: 'running',
    remark: null,
    deployment_ids: [21],
    deleted_at: null,
    created_at: NOW,
    updated_at: NOW
  }
];

const attachments: Api.Ops.Attachment[] = [
  {
    id: 41,
    unit_id: 1,
    filename: '架构图.pdf',
    content_type: 'application/pdf',
    size: 2048,
    sha256: 'a'.repeat(64),
    uploader: unit.owner,
    deleted_at: null,
    created_at: NOW
  },
  {
    id: 42,
    unit_id: 1,
    filename: '旧版拓扑.png',
    content_type: 'image/png',
    size: 1024,
    sha256: 'b'.repeat(64),
    uploader: unit.owner,
    deleted_at: NOW,
    created_at: NOW
  },
  {
    id: 43,
    unit_id: 1,
    filename: '部署说明.docx',
    content_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    size: 36 * 1024,
    sha256: 'c'.repeat(64),
    uploader: unit.owner,
    deleted_at: null,
    created_at: NOW
  },
  {
    id: 44,
    unit_id: 1,
    filename: '资产清单.xlsx',
    content_type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    size: 5 * 1024,
    sha256: 'd'.repeat(64),
    uploader: unit.owner,
    deleted_at: null,
    created_at: NOW
  }
];

async function respond(route: Route, data: unknown, status = 200) {
  await route.fulfill({
    status,
    contentType: 'application/json',
    body: JSON.stringify(data)
  });
}

test('运维单位详情可以预览并复制全部档案信息', async ({ appPage }) => {
  await appPage.route('**/proxy-default/ops/**', async route => {
    const path = new URL(route.request().url()).pathname.replace(/^\/proxy-default/, '');

    if (path === '/ops/units/1') {
      await respond(route, unit);
      return;
    }
    if (path === '/ops/units/1/servers') {
      await respond(route, servers);
      return;
    }
    if (path === '/ops/units/1/deployments') {
      await respond(route, deployments);
      return;
    }
    if (path === '/ops/units/1/databases') {
      await respond(route, databases);
      return;
    }
    if (path === '/ops/units/1/attachments') {
      await respond(route, attachments);
      return;
    }
    if (path === '/ops/units/1/changes') {
      await respond(route, []);
      return;
    }
    if (path === '/ops/delete-requests' || path === '/ops/delete-requests/notices') {
      await respond(route, { items: [], total: 0, page: 1, pageSize: 10 });
      return;
    }

    await respond(route, { detail: '未找到接口' }, 404);
  });
  await appPage.context().grantPermissions(['clipboard-read', 'clipboard-write']);

  await appPage.goto('/ops/units/1');

  await expect(appPage.getByRole('heading', { name: '华东制造集团', level: 1 })).toBeVisible();
  await appPage.getByRole('button', { name: '复制信息' }).click();

  const dialog = appPage.getByRole('dialog').filter({ hasText: '复制运维单位信息' });
  await expect(dialog).toContainText('【单位资料】');
  await expect(dialog).toContainText('生产应用服务器');
  await expect(dialog).toContainText('订单中心');
  await expect(dialog).toContainText('订单库');
  await expect(dialog).toContainText('架构图.pdf');
  expect(
    await dialog.locator('pre').evaluate(element => Number.parseFloat(getComputedStyle(element).lineHeight))
  ).toBeGreaterThanOrEqual(18);

  await dialog.getByRole('button', { name: '复制全部' }).click();

  const clipboard = await appPage.evaluate(() => navigator.clipboard.readText());
  expect(clipboard).toContain('单位名称：华东制造集团');
  expect(clipboard).toContain('地址：10.0.0.8:22');
  expect(clipboard).toContain('程序部署（1 套）');
  expect(clipboard).toContain('关联数据库：订单库');
  expect(clipboard).toContain('密码：已保存（不展示明文）');
  expect(clipboard).not.toContain('••••••••');
});

test('运维单位可以一次选择并上传多个附件', async ({ appPage }) => {
  let uploadRequests = 0;
  await appPage.route('**/proxy-default/ops/**', async route => {
    const path = new URL(route.request().url()).pathname.replace(/^\/proxy-default/, '');

    if (path === '/ops/units/1') {
      await respond(route, unit);
      return;
    }
    if (path === '/ops/units/1/servers') {
      await respond(route, servers);
      return;
    }
    if (path === '/ops/units/1/deployments') {
      await respond(route, deployments);
      return;
    }
    if (path === '/ops/units/1/databases') {
      await respond(route, databases);
      return;
    }
    if (path === '/ops/units/1/attachments' && route.request().method() === 'POST') {
      uploadRequests += 1;
      const body = route.request().postDataBuffer()?.toString('utf8') ?? '';
      expect(body).toContain('filename="部署说明.md"');
      expect(body).toContain('filename="网络拓扑.png"');
      await respond(route, attachments, 201);
      return;
    }
    if (path === '/ops/units/1/attachments') {
      await respond(route, attachments);
      return;
    }
    if (path === '/ops/units/1/changes') {
      await respond(route, []);
      return;
    }
    if (path === '/ops/delete-requests' || path === '/ops/delete-requests/notices') {
      await respond(route, { items: [], total: 0, page: 1, pageSize: 10 });
      return;
    }

    await respond(route, { detail: '未找到接口' }, 404);
  });

  await appPage.goto('/ops/units/1');
  await appPage.locator('.ops-tab-label').filter({ hasText: '附件' }).click();
  const deletedToggle = appPage.locator('.ops-tab-panel .n-checkbox');
  await expect(deletedToggle).toContainText('显示已删除（1）');
  await expect(deletedToggle.locator('.n-checkbox__label')).toHaveCSS('white-space', 'nowrap');
  await deletedToggle.click();
  await expect(appPage.getByText('旧版拓扑.png')).toBeVisible();
  await appPage.locator('.ops-tab-panel input[type="file"]').setInputFiles([
    {
      name: '部署说明.md',
      mimeType: 'text/markdown',
      buffer: Buffer.from('# deploy')
    },
    {
      name: '网络拓扑.png',
      mimeType: 'image/png',
      buffer: Buffer.from('png')
    }
  ]);

  await expect(appPage.getByText('已上传 2 个附件')).toBeVisible();
  expect(uploadRequests).toBe(1);
});

test('Markdown 预览的宽内容从左侧开始展示', async ({ appPage }) => {
  const markdownAttachment: Api.Ops.Attachment = {
    id: 45,
    unit_id: 1,
    filename: '部署手册.md',
    content_type: 'text/markdown',
    size: 236,
    sha256: 'e'.repeat(64),
    uploader: unit.owner,
    deleted_at: null,
    created_at: NOW
  };
  const markdown = [
    '# 部署手册',
    '',
    '| 环境 | 地址 | 端口 | 系统 | 负责人 | 用途 | 变更窗口 | 备注 |',
    '| --- | --- | --- | --- | --- | --- | --- | --- |',
    '| 生产 | 10.0.0.8 | 22 | Ubuntu 24.04 LTS | 张伟 | 订单中心主节点 | 每周二 02:00 | 左侧内容必须完整显示 |'
  ].join('\n');

  await appPage.route('**/proxy-default/ops/**', async route => {
    const path = new URL(route.request().url()).pathname.replace(/^\/proxy-default/, '');

    if (path === '/ops/units/1') {
      await respond(route, unit);
      return;
    }
    if (path === '/ops/units/1/servers') {
      await respond(route, servers);
      return;
    }
    if (path === '/ops/units/1/deployments') {
      await respond(route, deployments);
      return;
    }
    if (path === '/ops/units/1/databases') {
      await respond(route, databases);
      return;
    }
    if (path === '/ops/units/1/attachments') {
      await respond(route, [...attachments, markdownAttachment]);
      return;
    }
    if (path === '/ops/units/1/changes') {
      await respond(route, []);
      return;
    }
    if (path === '/ops/delete-requests' || path === '/ops/delete-requests/notices') {
      await respond(route, { items: [], total: 0, page: 1, pageSize: 10 });
      return;
    }
    if (path === '/ops/attachments/45/preview') {
      await route.fulfill({
        status: 200,
        contentType: 'text/markdown',
        body: markdown
      });
      return;
    }

    await respond(route, { detail: '未找到接口' }, 404);
  });

  await appPage.goto('/ops/units/1');
  await appPage.locator('.ops-tab-label').filter({ hasText: '附件' }).click();
  const markdownRow = appPage.locator('.ops-attachment-row').filter({ hasText: '部署手册.md' });
  await markdownRow.getByRole('button', { name: '预览' }).click();

  const dialog = appPage.getByRole('dialog').filter({ hasText: '部署手册.md' });
  const stage = dialog.locator('.ops-preview__stage');
  const markdownBody = dialog.locator('.md-body');
  await expect(markdownBody).toContainText('左侧内容必须完整显示');

  // 标题和工具区固定在弹窗头部，不进入可滚动内容区。
  const heading = dialog.locator('.preview-dialog__heading');
  expect(
    await heading.evaluate(element => element.closest('.n-card__content-scrollbar') === null)
  ).toBe(true);

  // 同一帧内比较相对位置，避免弹窗入场缩放下两帧坐标不一致。
  const offsets = await stage.evaluate((element, markdownSelector) => {
    const stageRect = element.getBoundingClientRect();
    const markdownRect = element.querySelector(markdownSelector)!.getBoundingClientRect();
    return {
      left: markdownRect.left - stageRect.left,
      right: stageRect.right - markdownRect.right
    };
  }, '.md-body');
  expect(offsets.left).toBeGreaterThanOrEqual(0);
  expect(offsets.right).toBeGreaterThanOrEqual(-1);
});

test('运维附件支持 Word 和 Excel 在线预览', async ({ appPage }) => {
  const docx = readFileSync(new URL('./fixtures/deploy.docx', import.meta.url));
  const xlsx = readFileSync(new URL('./fixtures/assets.xlsx', import.meta.url));

  await appPage.route('**/proxy-default/ops/**', async route => {
    const path = new URL(route.request().url()).pathname.replace(/^\/proxy-default/, '');

    if (path === '/ops/units/1') {
      await respond(route, unit);
      return;
    }
    if (path === '/ops/units/1/servers') {
      await respond(route, servers);
      return;
    }
    if (path === '/ops/units/1/deployments') {
      await respond(route, deployments);
      return;
    }
    if (path === '/ops/units/1/databases') {
      await respond(route, databases);
      return;
    }
    if (path === '/ops/units/1/attachments') {
      await respond(route, attachments);
      return;
    }
    if (path === '/ops/units/1/changes') {
      await respond(route, []);
      return;
    }
    if (path === '/ops/attachments/43/preview') {
      await route.fulfill({
        status: 200,
        contentType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        headers: { 'Content-Disposition': 'inline' },
        body: docx
      });
      return;
    }
    if (path === '/ops/attachments/44/preview') {
      await route.fulfill({
        status: 200,
        contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers: { 'Content-Disposition': 'inline' },
        body: xlsx
      });
      return;
    }
    if (path === '/ops/delete-requests' || path === '/ops/delete-requests/notices') {
      await respond(route, { items: [], total: 0, page: 1, pageSize: 10 });
      return;
    }

    await respond(route, { detail: '未找到接口' }, 404);
  });

  await appPage.goto('/ops/units/1');
  await appPage.locator('.ops-tab-label').filter({ hasText: '附件' }).click();

  const wordRow = appPage.locator('.ops-attachment-row').filter({ hasText: '部署说明.docx' });
  await wordRow.getByRole('button', { name: '预览' }).click();
  const wordDialog = appPage.getByRole('dialog').filter({ hasText: '部署说明.docx' });
  await expect(wordDialog.locator('.ops-office-preview')).toBeVisible();
  await expect(wordDialog.getByText('服务地址：10.0.0.8:22')).toBeVisible({ timeout: 20_000 });
  const normalWidth = (await wordDialog.boundingBox())!.width;
  const maximizeButton = wordDialog.getByRole('button', { name: '最大化预览窗口' });
  await maximizeButton.click();
  const restoreButton = wordDialog.getByRole('button', { name: '恢复初始窗口' });
  await expect(restoreButton).toBeVisible();
  await expect.poll(async () => (await wordDialog.boundingBox())!.width).toBeGreaterThan(normalWidth * 1.2);
  await restoreButton.click();
  await expect(maximizeButton).toBeVisible();
  await expect.poll(async () => (await wordDialog.boundingBox())!.width).toBeLessThanOrEqual(normalWidth + 2);
  await expect(wordDialog.locator('.ops-preview__stage')).toBeVisible();
  await appPage.keyboard.press('Escape');
  await expect(wordDialog.locator('.ops-office-preview')).toBeVisible();
  await expect(wordDialog).toBeHidden();

  const excelRow = appPage.locator('.ops-attachment-row').filter({ hasText: '资产清单.xlsx' });
  await excelRow.getByRole('button', { name: '预览' }).click();
  const excelDialog = appPage.getByRole('dialog').filter({ hasText: '资产清单.xlsx' });
  await expect(excelDialog.locator('.ops-office-preview')).toBeVisible();
  await expect(excelDialog.getByRole('button', { name: '资产清单' })).toBeVisible({ timeout: 20_000 });
});
