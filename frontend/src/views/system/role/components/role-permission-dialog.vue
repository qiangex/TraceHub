<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { TreeOption } from 'naive-ui';
import { assignRolePermissions, fetchRoleDetail } from '@/service/api';

defineOptions({
  name: 'RolePermissionDialog'
});

const props = defineProps<{
  role: Api.Role.ListItem | null;
  menuTree: Api.Menu.Node[];
  deptOptions: Api.Dept.Brief[];
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const submitting = ref(false);
const detailLoading = ref(false);
const detailReady = ref(false);
const menuStrictAdjusted = ref(false);
const permissionTab = ref<'menu' | 'data'>('menu');
const menuCheckedKeys = ref<Array<string | number>>([]);
const menuExpandedKeys = ref<Array<string | number>>([]);
const deptCheckedKeys = ref<Array<string | number>>([]);
const deptExpandedKeys = ref<Array<string | number>>([]);
let detailRequestId = 0;

const form = reactive({
  data_scope: '1',
  menu_check_strictly: true,
  dept_check_strictly: true
});

const dataScopeOptions = [
  { label: '全部数据', value: '1' },
  { label: '自定义部门', value: '2' },
  { label: '本部门', value: '3' },
  { label: '本部门及以下', value: '4' },
  { label: '仅本人', value: '5' },
  { label: '本部门及以下或本人', value: '6' }
];

const menuCheckedKeySet = computed(() => new Set(menuCheckedKeys.value.map(String)));
const deptCheckedKeySet = computed(() => new Set(deptCheckedKeys.value.map(String)));
const menuOptions = computed(() => toMenuOptions(props.menuTree));
const deptOptions = computed(() => toDeptOptions(props.deptOptions));
const menuAssignableKeys = computed(() => collectEnabledKeys(menuOptions.value));
const deptAssignableKeys = computed(() => collectEnabledKeys(deptOptions.value));
const menuExpandableKeys = computed(() => collectExpandKeys(menuOptions.value));
const deptExpandableKeys = computed(() => collectExpandKeys(deptOptions.value));
const menuAllChecked = computed(() =>
  isEverySelected(menuAssignableKeys.value, menuCheckedKeys.value)
);
const deptAllChecked = computed(() =>
  isEverySelected(deptAssignableKeys.value, deptCheckedKeys.value)
);
const menuAllExpanded = computed(() =>
  isEverySelected(menuExpandableKeys.value, menuExpandedKeys.value)
);
const deptAllExpanded = computed(() =>
  isEverySelected(deptExpandableKeys.value, deptExpandedKeys.value)
);

watch(visible, async open => {
  const requestId = ++detailRequestId;
  if (!open) {
    detailLoading.value = false;
    detailReady.value = false;
    menuStrictAdjusted.value = false;
    return;
  }

  permissionTab.value = 'menu';
  menuStrictAdjusted.value = false;
  Object.assign(form, {
    data_scope: props.role?.data_scope ?? '1',
    menu_check_strictly: props.role?.menu_check_strictly ?? true,
    dept_check_strictly: props.role?.dept_check_strictly ?? true
  });
  menuCheckedKeys.value = [];
  deptCheckedKeys.value = [];
  detailReady.value = false;
  menuExpandedKeys.value = collectExpandKeys(menuOptions.value);
  deptExpandedKeys.value = collectExpandKeys(deptOptions.value);

  if (!props.role) {
    detailLoading.value = false;
    return;
  }

  detailLoading.value = true;
  const roleId = props.role.id;
  try {
    const { data: detail } = await fetchRoleDetail(roleId);
    if (
      !detail ||
      requestId !== detailRequestId ||
      !visible.value ||
      props.role?.id !== roleId
    ) {
      return;
    }

    const menuStrictConsistent = isCascadeConsistent(props.menuTree, detail.menu_ids);
    menuStrictAdjusted.value = detail.menu_check_strictly && !menuStrictConsistent;
    Object.assign(form, {
      data_scope: detail.data_scope,
      menu_check_strictly: detail.menu_check_strictly && menuStrictConsistent,
      dept_check_strictly: detail.dept_check_strictly
    });
    menuCheckedKeys.value = detail.menu_ids;
    deptCheckedKeys.value = detail.dept_ids;
    detailReady.value = true;
  } finally {
    if (requestId === detailRequestId) {
      detailLoading.value = false;
    }
  }
});

function isCascadeConsistent(nodes: Api.Menu.Node[], checkedIds: Array<string | number>) {
  const checked = new Set(checkedIds.map(String));

  function visit(node: Api.Menu.Node): boolean {
    if (checked.has(String(node.id))) {
      const enabledChildren = node.children.filter(child => child.status === '0');
      if (enabledChildren.some(child => !checked.has(String(child.id)))) {
        return false;
      }
    }
    return node.children.every(visit);
  }

  return nodes.every(visit);
}

function toMenuOptions(nodes: Api.Menu.Node[], parentDisabled = false): TreeOption[] {
  return nodes.map(node => {
    // 已授权菜单即使后来停用，也要允许取消授权。
    const selected = menuCheckedKeySet.value.has(String(node.id));
    const disabled = (parentDisabled || node.status === '1') && !selected;
    const children = toMenuOptions(node.children, disabled);
    return {
      key: node.id,
      label: node.menu_name,
      disabled,
      ...(children.length ? { children } : {})
    };
  });
}

function toDeptOptions(nodes: Api.Dept.Brief[]): TreeOption[] {
  return nodes.map(node => {
    // 已选数据范围即使部门后来停用，也要允许取消选择。
    const selected = deptCheckedKeySet.value.has(String(node.id));
    const disabled = node.status === '1' && !selected;
    const children = toDeptOptions(node.children);
    return {
      key: node.id,
      label: node.dept_name,
      disabled,
      ...(children.length ? { children } : {})
    };
  });
}

function collectEnabledKeys(nodes: TreeOption[]): Array<string | number> {
  return nodes.flatMap(node => {
    const key =
      !node.disabled && (typeof node.key === 'string' || typeof node.key === 'number')
        ? [node.key]
        : [];
    return [...key, ...collectEnabledKeys((node.children ?? []) as TreeOption[])];
  });
}

function collectExpandKeys(nodes: TreeOption[]): Array<string | number> {
  return nodes.flatMap(node => {
    const children = (node.children ?? []) as TreeOption[];
    const key =
      children.length && (typeof node.key === 'string' || typeof node.key === 'number')
        ? [node.key]
        : [];
    return [...key, ...collectExpandKeys(children)];
  });
}

function isEverySelected(keys: Array<string | number>, selected: Array<string | number>) {
  if (!keys.length) return false;
  const selectedSet = new Set(selected.map(String));
  return keys.every(key => selectedSet.has(String(key)));
}

function toggleAllMenus(checked: boolean) {
  menuExpandedKeys.value = checked ? [...menuExpandableKeys.value] : [];
}

function toggleAllMenuPermissions(checked: boolean) {
  menuCheckedKeys.value = checked ? [...menuAssignableKeys.value] : [];
}

function updateMenuStrictly(checked: boolean) {
  form.menu_check_strictly = checked;
  menuStrictAdjusted.value = false;
}

function toggleAllDepts(checked: boolean) {
  deptExpandedKeys.value = checked ? [...deptExpandableKeys.value] : [];
}

function toggleAllDeptPermissions(checked: boolean) {
  deptCheckedKeys.value = checked ? [...deptAssignableKeys.value] : [];
}

async function save() {
  if (!props.role || detailLoading.value || !detailReady.value) return;

  submitting.value = true;
  try {
    const { error } = await assignRolePermissions(props.role.id, {
      data_scope: form.data_scope,
      menu_check_strictly: form.menu_check_strictly,
      dept_check_strictly: form.dept_check_strictly,
      menu_ids: menuCheckedKeys.value.map(Number),
      dept_ids: form.data_scope === '2' ? deptCheckedKeys.value.map(Number) : []
    });
    if (error) return;

    window.$message?.success('权限已更新');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :auto-focus="false"
    :close-on-esc="!submitting"
    :mask-closable="!submitting"
    :title="`分配菜单与数据权限 - ${role?.role_name ?? ''}`"
    style="width: min(860px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NSpin :show="detailLoading">
      <NTabs v-model:value="permissionTab" type="line" animated>
        <NTabPane name="menu" tab="菜单权限">
          <div class="mb-10px flex flex-wrap items-center gap-x-16px gap-y-8px">
            <NCheckbox :checked="menuAllExpanded" @update:checked="toggleAllMenus">展开/折叠</NCheckbox>
            <NCheckbox :checked="menuAllChecked" @update:checked="toggleAllMenuPermissions">
              全选/全不选
            </NCheckbox>
            <NCheckbox
              :checked="form.menu_check_strictly"
              @update:checked="updateMenuStrictly"
            >
              父子联动
            </NCheckbox>
            <span class="text-12px text-muted">
              {{
                menuStrictAdjusted
                  ? '该角色存在独立勾选的菜单，已切换为独立选择模式；保存后按当前勾选记录权限。'
                  : '勾选页面后，其下按钮权限会按父子联动规则同步；关闭后菜单与按钮分别勾选。保存时会自动补齐上级目录。'
              }}
            </span>
          </div>
          <p class="mb-8px mt-0 text-12px text-muted">
            保存后，该角色下的用户将按所选菜单和按钮权限访问对应功能。
          </p>
          <div class="max-h-400px overflow-auto rd-10px border border-line p-10px">
            <NTree
              v-model:checked-keys="menuCheckedKeys"
              v-model:expanded-keys="menuExpandedKeys"
              :data="menuOptions"
              :cascade="form.menu_check_strictly"
              block-line
              checkable
              :selectable="false"
            />
          </div>
        </NTabPane>

        <NTabPane name="data" tab="数据权限">
          <div class="grid gap-x-16px sm:grid-cols-2">
            <NFormItem label="权限范围">
              <NSelect v-model:value="form.data_scope" :options="dataScopeOptions" />
            </NFormItem>
            <NFormItem label="部门父子联动">
              <div class="flex h-34px items-center">
                <NCheckbox
                  v-model:checked="form.dept_check_strictly"
                  :disabled="form.data_scope !== '2'"
                >
                  选择父部门时同步选择子部门
                </NCheckbox>
              </div>
            </NFormItem>
          </div>

          <template v-if="form.data_scope === '2'">
            <div class="mb-10px flex flex-wrap items-center gap-x-16px gap-y-8px">
              <NCheckbox :checked="deptAllExpanded" @update:checked="toggleAllDepts">
                展开/折叠
              </NCheckbox>
              <NCheckbox :checked="deptAllChecked" @update:checked="toggleAllDeptPermissions">
                全选/全不选
              </NCheckbox>
            </div>
            <div class="max-h-340px overflow-auto rd-10px border border-line p-10px">
              <NTree
                v-model:checked-keys="deptCheckedKeys"
                v-model:expanded-keys="deptExpandedKeys"
                :data="deptOptions"
                :cascade="form.dept_check_strictly"
                block-line
                checkable
                :selectable="false"
              />
            </div>
          </template>
          <p v-else class="m-0 rd-10px bg-sunken px-12px py-10px text-12px text-muted">
            选择“自定义部门”后，可指定该角色允许访问的部门范围。
          </p>
        </NTabPane>
      </NTabs>
    </NSpin>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton
          type="primary"
          :loading="submitting"
          :disabled="detailLoading || !detailReady"
          @click="save"
        >
          保存权限
        </NButton>
      </div>
    </template>
  </NModal>
</template>
