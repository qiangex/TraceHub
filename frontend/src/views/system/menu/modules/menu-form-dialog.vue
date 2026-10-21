<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { FormInst, FormRules, TreeOption } from 'naive-ui';
import { createMenu, updateMenu } from '@/service/api';

defineOptions({
  name: 'MenuFormDialog'
});

const props = defineProps<{
  menu?: Api.Menu.Node | null;
  defaultParentId?: number | null;
  menuTree: Api.Menu.Node[];
  routes: Record<string, { path: string; component: string }>;
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const submitting = ref(false);
const formRef = ref<FormInst | null>(null);

const form = reactive({
  parent_id: null as number | null,
  menu_type: 'C' as Api.Menu.MenuType,
  menu_name: '',
  order_num: 0,
  path: '',
  route_name: null as string | null,
  component: '',
  query_param: '',
  is_frame: 'N' as 'Y' | 'N',
  is_cache: 'Y' as 'Y' | 'N',
  visible: '0' as '0' | '1',
  status: '0' as '0' | '1',
  perms: '',
  icon: '',
  active_menu: '',
  remark: ''
});

const isEdit = computed(() => Boolean(props.menu));

const rules: FormRules = {
  menu_name: { required: true, message: '菜单名称不能为空', trigger: ['blur', 'change'] },
  route_name: {
    validator: (_rule, value: string | null) => {
      if (form.menu_type === 'C' && !value) return new Error('页面菜单必须选择已注册的静态路由');
      return true;
    },
    trigger: ['blur', 'change']
  },
  perms: {
    validator: (_rule, value: string) => {
      if (form.menu_type === 'F' && !(value ?? '').trim()) return new Error('按钮菜单必须填写权限标识');
      return true;
    },
    trigger: ['blur', 'change']
  }
};

/** 编辑时排除当前菜单及其子节点，避免把菜单挂到自己下面。 */
const excludedIds = computed(() => {
  if (!props.menu) return new Set<number>();
  const ids = new Set<number>();
  const walk = (nodes: Api.Menu.Node[]) => {
    nodes.forEach(node => {
      ids.add(node.id);
      walk(node.children ?? []);
    });
  };
  walk([props.menu]);
  return ids;
});

/** 上级只能选目录/页面，按钮不可作父级；编辑时同时剔除自身子树。 */
const parentOptions = computed(() => {
  const prune = (nodes: Api.Menu.Node[]): Api.Menu.Node[] =>
    nodes
      .filter(node => node.menu_type !== 'F' && !excludedIds.value.has(node.id))
      .map(node => ({ ...node, children: prune(node.children ?? []) }));
  return toMenuOptions(prune(props.menuTree));
});

const routeOptions = computed(() =>
  Object.entries(props.routes).map(([key, route]) => ({
    label: `${key}  ${route.path}`,
    value: key
  }))
);

const typeOptions = [
  { label: '目录', value: 'M' },
  { label: '页面', value: 'C' },
  { label: '按钮', value: 'F' }
];

watch(visible, open => {
  if (!open) return;
  Object.assign(form, {
    parent_id: props.menu?.parent_id ?? props.defaultParentId ?? null,
    menu_type: props.menu?.menu_type ?? 'C',
    menu_name: props.menu?.menu_name ?? '',
    order_num: props.menu?.order_num ?? 0,
    path: props.menu?.path ?? '',
    route_name: props.menu?.route_name ?? null,
    component: props.menu?.component ?? '',
    query_param: props.menu?.query_param ?? '',
    is_frame: props.menu?.is_frame ?? 'N',
    is_cache: props.menu?.is_cache ?? 'Y',
    visible: props.menu?.visible ?? '0',
    status: props.menu?.status ?? '0',
    perms: props.menu?.perms ?? '',
    icon: props.menu?.icon ?? '',
    active_menu: props.menu?.active_menu ?? '',
    remark: props.menu?.remark ?? ''
  });
  formRef.value?.restoreValidation();
});

watch(
  () => form.route_name,
  routeName => {
    if (form.menu_type !== 'C' || !routeName) return;
    const route = props.routes[routeName];
    if (!route) return;
    form.path = route.path;
    form.component = route.component;
  }
);

watch(
  () => form.menu_type,
  (type, previous) => {
    if (type === 'F') {
      form.path = '';
      form.route_name = null;
      form.component = '';
    } else if (type === 'M' && previous === 'F') {
      form.route_name = null;
    }
  }
);

function toMenuOptions(nodes: Api.Menu.Node[]): TreeOption[] {
  return nodes.map(node => ({
    key: node.id,
    label: node.menu_name,
    children: toMenuOptions(node.children)
  }));
}

function payload() {
  return {
    parent_id: form.parent_id,
    menu_name: form.menu_name.trim(),
    order_num: form.order_num,
    menu_type: form.menu_type,
    path: form.menu_type === 'F' ? null : form.path.trim() || null,
    route_name: form.menu_type === 'F' ? null : form.route_name,
    component: form.menu_type === 'C' ? form.component.trim() || null : null,
    query_param: form.menu_type === 'F' ? null : form.query_param.trim() || null,
    is_frame: form.is_frame,
    is_cache: form.is_cache,
    visible: form.visible,
    status: form.status,
    perms: form.perms.trim() || null,
    icon: form.icon.trim() || null,
    active_menu: form.active_menu.trim() || null,
    remark: form.remark.trim() || null
  };
}

async function save() {
  try {
    await formRef.value?.validate();
  } catch {
    return;
  }

  submitting.value = true;
  try {
    const data = payload();
    const { error } = props.menu ? await updateMenu(props.menu.id, data) : await createMenu(data);
    if (error) return;

    window.$message?.success(props.menu ? '已保存' : '已创建');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (!isEdit.value) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存菜单「${form.menu_name}」的修改？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: save
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :title="isEdit ? '编辑菜单' : '新建菜单'"
    style="width: min(720px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm ref="formRef" :model="form" :rules="rules" label-placement="top">
      <div class="grid gap-x-12px sm:grid-cols-2">
        <NFormItem label="上级菜单" path="parent_id">
          <NTreeSelect
            v-model:value="form.parent_id"
            :options="parentOptions"
            clearable
            placeholder="不选表示顶级菜单"
          />
        </NFormItem>
        <NFormItem label="菜单类型" required>
          <NRadioGroup v-model:value="form.menu_type" :disabled="Boolean(props.menu?.is_builtin)">
            <NRadioButton v-for="option in typeOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </NRadioButton>
          </NRadioGroup>
        </NFormItem>
        <NFormItem label="菜单名称" path="menu_name" required>
          <NInput v-model:value="form.menu_name" placeholder="显示名称" />
        </NFormItem>
        <NFormItem label="显示顺序">
          <NInputNumber v-model:value="form.order_num" class="w-full" :min="0" />
        </NFormItem>
        <NFormItem v-if="form.menu_type !== 'F'" label="路由名称" path="route_name" :required="form.menu_type === 'C'">
          <NSelect
            v-model:value="form.route_name"
            :options="routeOptions"
            :disabled="form.menu_type === 'M' || Boolean(props.menu?.is_builtin)"
            filterable
            clearable
            :placeholder="form.menu_type === 'C' ? '选择已注册页面' : '目录可不绑定路由'"
          />
        </NFormItem>
        <NFormItem v-if="form.menu_type !== 'F'" label="路由地址" path="path">
          <NInput v-model:value="form.path" placeholder="/system/example" />
        </NFormItem>
        <NFormItem label="权限标识" path="perms" :required="form.menu_type === 'F'">
          <NInput v-model:value="form.perms" placeholder="例如：system:user:add" />
        </NFormItem>
        <NFormItem label="图标">
          <NInput v-model:value="form.icon" placeholder="例如：mdi:account-outline" />
        </NFormItem>
        <NFormItem label="显示状态">
          <NSelect
            v-model:value="form.visible"
            :options="[
              { label: '显示', value: '0' },
              { label: '隐藏', value: '1' }
            ]"
          />
        </NFormItem>
        <NFormItem label="菜单状态">
          <NSelect
            v-model:value="form.status"
            :options="[
              { label: '正常', value: '0' },
              { label: '停用', value: '1' }
            ]"
          />
        </NFormItem>
      </div>
      <NFormItem v-if="form.menu_type !== 'F'" label="组件路径" path="component">
        <NInput v-model:value="form.component" :disabled="form.menu_type === 'C'" placeholder="由静态路由自动带出" />
      </NFormItem>
      <NFormItem label="备注">
        <NInput v-model:value="form.remark" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" maxlength="500" />
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>
