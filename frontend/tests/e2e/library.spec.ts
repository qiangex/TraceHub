import { expect, test } from './fixtures';

test('资料详情支持编辑信息并切换当前版本', async ({ appPage, apiMock }) => {
  await appPage.goto('/library/documents/1');

  await expect(appPage.getByRole('heading', { name: '接口规范', level: 1 })).toBeVisible();
  await expect(appPage.getByText('客户验收问题', { exact: true })).toBeVisible();
  await expect(appPage.locator('.version-row')).toHaveCount(2);

  await appPage.getByRole('button', { name: '编辑信息' }).click();
  const editDialog = appPage.getByRole('dialog').filter({ hasText: '编辑资料信息' });
  await editDialog.getByRole('textbox').first().fill('接口规范（修订）');
  await editDialog.getByRole('button', { name: '保存', exact: true }).click();

  await expect(appPage.getByText('保存资料信息', { exact: true })).toBeVisible();
  const saveDialog = appPage.getByRole('dialog').filter({ hasText: '保存资料信息' });
  await saveDialog.getByRole('button', { name: '保存', exact: true }).click();

  await expect(appPage.getByRole('heading', { name: '接口规范（修订）', level: 1 })).toBeVisible();
  await expect.poll(() => apiMock.libraryUpdates.length).toBe(1);
  expect(apiMock.libraryUpdates[0]?.payload.title).toBe('接口规范（修订）');

  const versionRow = appPage.locator('.version-row').filter({ hasText: 'V2' });
  await versionRow.getByRole('button', { name: '更多' }).click();
  await appPage.getByText('设为当前版本', { exact: true }).click();

  await expect(appPage.getByText('切换当前版本', { exact: true })).toBeVisible();
  const currentDialog = appPage.getByRole('dialog').filter({ hasText: '切换当前版本' });
  await currentDialog.getByRole('button', { name: '设为当前' }).click();

  await expect(versionRow.getByText('当前版本', { exact: true })).toBeVisible();
  expect(apiMock.libraryActions).toContain('set-current:1:11');
});

test('资料预览的旧响应不能覆盖新选择', async ({ appPage }) => {
  let release: () => void = () => {};
  const gate = new Promise<void>(resolve => {
    release = resolve;
  });
  let requestCount = 0;
  let oldCompleted = false;
  await appPage.route('**/library/documents/1/preview*', async route => {
    const index = ++requestCount;
    if (index === 1) await gate;
    await route.fulfill({
      json: {
        kind: 'markdown',
        filename: index === 1 ? '旧版本.md' : '新版本.md',
        content_type: 'text/markdown',
        text: index === 1 ? '# 旧版本内容' : '# 新版本内容',
        sheets: [],
        file_url: null,
        download_url: null,
        locator_support: ['section'],
        ocr_used: false,
        warning: null
      }
    });
    if (index === 1) oldCompleted = true;
  });

  try {
    await appPage.goto('/library/documents/1');
    const rows = appPage.locator('.version-row');
    await rows.filter({ hasText: 'V1' }).getByRole('button', { name: '预览', exact: true }).click();
    await expect.poll(() => requestCount).toBe(1);
    await appPage.keyboard.press('Escape');
    await expect(appPage.getByRole('dialog')).toBeHidden();

    await rows.filter({ hasText: 'V2' }).getByRole('button', { name: '预览', exact: true }).click();
    await expect(appPage.getByText('新版本内容', { exact: true })).toBeVisible();
    release();
    await expect.poll(() => oldCompleted).toBe(true);
    await expect(appPage.getByText('新版本内容', { exact: true })).toBeVisible();
    await expect(appPage.getByText('旧版本内容', { exact: true })).toHaveCount(0);
  } finally {
    release();
  }
});

test('资料详情可以把误归并版本拆成独立资料', async ({ appPage, apiMock }) => {
  await appPage.goto('/library/documents/1');

  const versionRow = appPage.locator('.version-row').filter({ hasText: 'V2' });
  await versionRow.getByRole('button', { name: '更多' }).click();
  await appPage.getByText('拆分为独立资料', { exact: true }).click();

  const splitDialog = appPage.getByRole('dialog').filter({ hasText: '拆分为独立资料' });
  await expect(splitDialog).toContainText('已有台账引用会改指向拆出的版本');
  await splitDialog.getByRole('button', { name: '拆分版本' }).click();

  await expect(appPage).toHaveURL(/\/library\/documents\/99$/);
  await expect(appPage.getByRole('heading', { name: '接口规范（拆分）', level: 1 })).toBeVisible();
  expect(apiMock.libraryActions).toContain('split:1:11');
});

test('资料详情可以把整份资料并入目标资料', async ({ appPage, apiMock }) => {
  await appPage.goto('/library/documents/1');

  await appPage.locator('.library-hero').getByRole('button', { name: '更多' }).click();
  await appPage.getByText('版本归并', { exact: true }).click();

  const mergeDialog = appPage.getByRole('dialog').filter({ hasText: '版本关系检测' });
  await expect(mergeDialog.getByText('借阅需求', { exact: true })).toBeVisible();
  await mergeDialog.getByRole('button', { name: '并入为版本' }).click();

  const confirmDialog = appPage.getByRole('dialog').filter({ hasText: '并入为历史版本' });
  await confirmDialog.getByRole('button', { name: '确认并入' }).click();

  await expect(appPage).toHaveURL(/\/library\/documents\/2$/);
  await expect(appPage.getByRole('heading', { name: '借阅需求', level: 1 })).toBeVisible();
  expect(apiMock.libraryActions).toContain('merge:1->2');
});

test('资料移入回收站后可以恢复', async ({ appPage, apiMock }) => {
  await appPage.goto('/library/documents/1');

  await appPage.locator('.library-hero').getByRole('button', { name: '更多' }).click();
  await appPage.getByText('移入回收站', { exact: true }).click();
  const recycleDialog = appPage.getByRole('dialog').filter({ hasText: '移入回收站' });
  await recycleDialog.getByRole('button', { name: '移入回收站' }).click();

  await expect(appPage).toHaveURL(/\/library\/documents$/);
  expect(apiMock.libraryActions).toContain('recycle:1');

  await appPage.goto('/library/documents/1');
  await expect(appPage.locator('.library-eyebrow').getByText('回收站', { exact: true })).toBeVisible();
  await appPage.getByRole('button', { name: '恢复资料' }).click();

  const restoreDialog = appPage.getByRole('dialog').filter({ hasText: '恢复资料' });
  await restoreDialog.getByRole('button', { name: '恢复资料' }).click();

  await expect(appPage.locator('.library-eyebrow').getByText('回收站', { exact: true })).toHaveCount(0);
  expect(apiMock.libraryActions).toContain('restore:1');
});

test('资料详情的关联台账在抽屉中打开且不离开当前资料', async ({ appPage }) => {
  await appPage.goto('/library/documents/1');

  const linkItem = appPage.locator('.link-list li').first();
  await expect(linkItem).toBeVisible();
  await linkItem.getByRole('button').click();

  const drawer = appPage.locator('.n-drawer').filter({ hasText: '记录详情' });
  await expect(drawer).toBeVisible();
  await expect(drawer).toContainText('快速核对');
  await expect(appPage).toHaveURL(/\/library\/documents\/1$/);

  await appPage.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
  await expect(appPage.getByRole('heading', { name: '接口规范', level: 1 })).toBeVisible();
});

test('抽屉里的记录详情可以直接预览关联资料', async ({ appPage }) => {
  await appPage.goto('/library/documents/1');

  await appPage.locator('.link-list li').first().getByRole('button').click();
  const drawer = appPage.locator('.n-drawer').filter({ hasText: '记录详情' });
  await expect(drawer).toBeVisible();

  await drawer.getByRole('tab', { name: /资料/ }).click();
  const linkTitle = drawer.locator('.item-drawer__link-title--button').first();
  await expect(linkTitle).toBeVisible();
  await linkTitle.click();

  const preview = appPage.getByRole('dialog').filter({ hasText: '资料预览' });
  await expect(preview).toBeVisible();
  await expect(preview).toContainText('权限校验');
  await expect(appPage).toHaveURL(/\/library\/documents\/1$/);
});

test('资料当前版本可以创建台账导入任务', async ({ appPage, apiMock }) => {
  await appPage.goto('/library/documents/1');

  await appPage.getByRole('button', { name: '导入到记录台账' }).click();
  const importDialog = appPage.getByRole('dialog').filter({ hasText: '导入到记录台账' });
  await expect(importDialog).toContainText('解析会进入后台队列');
  await importDialog.getByRole('button', { name: '继续导入' }).click();

  await expect(appPage).toHaveURL(/\/library\/imports\?.*batch_id=batch-e2e.*task_id=31/);
  expect(apiMock.libraryImportPayloads).toEqual([
    {
      version_ids: [1],
      mode: 'auto',
      project_id: 1,
      create_worklogs: true
    }
  ]);
});

test('导入任务支持批量选择、核对草稿并生成记录', async ({ appPage, apiMock }) => {
  await appPage.goto('/library/imports');

  await expect(appPage.getByText('还没有导入任务', { exact: true })).toBeVisible();
  await appPage.getByRole('button', { name: '批量导入' }).click();

  const createDialog = appPage.getByRole('dialog').filter({ hasText: '批量导入资料' });
  await expect(createDialog.getByText('大模型已就绪')).toBeVisible();
  await expect(createDialog.getByText('自动（规则线索 + 大模型）')).toBeVisible();

  const documentRow = createDialog.locator('.n-data-table-tr').filter({ hasText: '接口规范' }).first();
  await documentRow.locator('.n-checkbox').click();
  await expect(createDialog.getByText('已选 1 份')).toBeVisible();

  await createDialog.getByRole('button', { name: /导入 1 份资料/ }).click();
  const createConfirm = appPage.getByRole('dialog').filter({ hasText: '创建导入任务' });
  await createConfirm.getByRole('button', { name: '开始导入' }).click();

  const taskDrawer = appPage.locator('.n-drawer').filter({ hasText: '接口规范.md' });
  await expect(taskDrawer.getByText('共 2 条')).toBeVisible();
  await expect(taskDrawer.getByText('确认错误码处理范围', { exact: true })).toBeVisible();
  await expect(taskDrawer.getByText('1 条待核对', { exact: true })).toBeVisible();

  await taskDrawer.getByRole('button', { name: '生成 2 条记录' }).click();
  const commitConfirm = appPage.getByRole('dialog').filter({ hasText: '确认生成记录' });
  await expect(commitConfirm).toContainText('其中 1 条带有解析提示');
  await commitConfirm.getByRole('button', { name: '确认生成' }).click();

  await expect(taskDrawer.getByText('生成记录', { exact: true })).toBeVisible();
  await expect(taskDrawer.getByText('TH-1', { exact: true })).toBeVisible();
  expect(apiMock.libraryImportPayloads[0]?.mode).toBe('auto');
  expect(apiMock.libraryImportCommits).toHaveLength(1);
  expect(apiMock.libraryImportCommits[0]?.payload.entries).toHaveLength(2);
});

test('刷新后保留导入任务状态视图', async ({ appPage }) => {
  await appPage.goto('/library/imports');
  const statusSelect = appPage.locator('.n-base-selection').first();

  await statusSelect.click();
  await appPage.locator('.n-base-select-option').filter({ hasText: '失败' }).click();
  await expect(appPage).toHaveURL(/view=failed/);
  await expect(appPage.getByText('没有失败任务', { exact: true })).toBeVisible();

  await appPage.reload();
  await expect(statusSelect).toContainText('失败');
  await expect(appPage.getByText('没有失败任务', { exact: true })).toBeVisible();
});

test('失败任务从表格确认后只提交一次重试', async ({ appPage, apiMock }) => {
  apiMock.libraryImportTasks.set(70, {
    id: 70,
    batch_id: 'batch-retry-e2e',
    status: 'failed',
    display_status: '失败',
    document_id: 11,
    version_id: 21,
    document_title: '重试回归资料',
    version_no: 1,
    filename: '重试回归资料.md',
    file_type: 'markdown',
    dept_id: 1,
    mode: 'rule',
    create_worklogs: false,
    entry_count: 0,
    warning_count: 0,
    created_count: 0,
    worklog_count: 0,
    attachment_count: 0,
    warnings: [],
    error: '临时解析故障',
    created_at: '2026-12-03T10:00:00Z',
    updated_at: '2026-12-03T10:00:00Z',
    items: []
  });
  await appPage.goto('/library/imports?view=failed');
  const row = appPage.getByRole('row').filter({ hasText: '重试回归资料' });
  await row.getByRole('button', { name: '重试', exact: true }).click();
  const dialog = appPage.getByRole('dialog').filter({ hasText: '重新读取来源版本' });
  await expect(dialog).toBeVisible();
  expect(apiMock.libraryImportRetries).toEqual([]);
  await dialog.getByRole('button', { name: '重新解析', exact: true }).click();
  await expect(appPage.getByText('已重新加入解析队列', { exact: true })).toBeVisible();
  await expect(row).toHaveCount(0);
  expect(apiMock.libraryImportRetries).toEqual([70]);
});
