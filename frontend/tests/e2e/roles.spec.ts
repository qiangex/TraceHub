import { expect, test } from './fixtures';

test('角色菜单权限不会因父目录勾选而扩大授权', async ({ appPage, apiMock }) => {
  await appPage.goto('/system/role');

  await expect(appPage.getByRole('button', { name: '分配权限' })).toBeVisible();
  await appPage.getByRole('button', { name: '分配权限' }).click();

  const dialog = appPage.locator('.n-modal').filter({ hasText: '分配菜单与数据权限' });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText('该角色存在独立勾选的菜单')).toBeVisible();

  const roleNode = dialog.locator('.n-tree-node').filter({ hasText: '角色管理' });
  await expect(roleNode.locator('.n-checkbox--checked')).toHaveCount(1);

  const userNode = dialog.locator('.n-tree-node').filter({ hasText: '用户管理' });
  await expect(userNode.locator('.n-checkbox--checked')).toHaveCount(0);

  await dialog.getByRole('button', { name: '保存权限' }).click();
  await expect.poll(() => apiMock.permissionPayloads.length).toBe(1);
  expect(apiMock.permissionPayloads[0].menu_ids).toEqual([100, 101]);
  expect(apiMock.permissionPayloads[0].menu_check_strictly).toBe(false);
});
