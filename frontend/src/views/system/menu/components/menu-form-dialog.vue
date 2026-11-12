<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue';
import type { FormInst, FormRules, TreeOption } from 'naive-ui';
import { isIconAvailable } from '@/constants/offline-icons';
import { createMenu, updateMenu } from '@/service/api';
import MenuIconSelect from './menu-icon-select.vue';

defineOptions({
  name: 'MenuFormDialog'
});

const props = defineProps<{
  menu?: Api.Menu.Node | null;
  defaultParentId?: number | null;
  defaultMenuType?: Api.Menu.MenuType;
  defaultOrderNum?: number;
  menuTree: Api.Menu.Node[];
  routes: Record<string, { path: string; component: string }>;
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const submitting = ref(false);
const formRef = ref<FormInst | null>(null);
const hydrating = ref(false);

const form = reactive({
  parent_id: null as number | null,
  menu_type: 'M' as Api.Menu.MenuType,
  menu_name: '',
  order_num: 0 as number | null,
  path: '',
  route_name: null as string | null,
  component: '',
  query_param: '',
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
  menu_name: {
    validator: (_rule, value: string) => (value?.trim() ? true : new Error('菜单名称不能为空')),
    trigger: ['blur', 'change']
  },
  order_num: {
    type: 'number',
    required: true,
    message: '显示顺序不能为空',
    trigger: ['blur', 'change']
  },
  route_name: {
    validator: (_rule, value: string | null) => {
      if (form.menu_type === 'C' && !value) return new Error('页面菜单必须关联一个系统页面');
      return true;
    },
    trigger: ['blur', 'change']
  },
  path: {
    validator: (_rule, value: string) => {
      if (form.menu_type !== 'F' && !(value ?? '').trim()) return new Error('路由地址不能为空');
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
  },
  query_param: {
    validator: (_rule, value: string) => {
      const query = (value ?? '').trim();
      if (!query) return true;
      try {
        const parsed: unknown = JSON.parse(query);
        if (parsed === null || Array.isArray(parsed) || typeof parsed !== 'object') {
          return new Error('路由参数必须是 JSON 对象');
        }
        return true;
      } catch {
        return new Error('路由参数不是有效的 JSON');
      }
    },
    trigger: ['blur', 'change']
  },
  active_menu: {
    validator: (_rule, value: string) => {
      if (form.menu_type === 'C' && form.visible === '1' && !value) {
        return new Error('隐藏页面必须选择激活路由');
      }
      return true;
    },
    trigger: ['blur', 'change']
  },
  icon: {
    validator: (_rule, value: string) => {
      const icon = (value ?? '').trim();
      if (!icon || isIconAvailable(icon)) return true;
      return new Error('该图标不在当前图标源中，请重新选择');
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

const boundRouteNames = computed(() => {
  const used = new Set<string>();
  const walk = (nodes: Api.Menu.Node[]) => {
    nodes.forEach(node => {
      if (node.id !== props.menu?.id && node.menu_type === 'C' && node.route_name) {
        used.add(node.route_name);
      }
      walk(node.children);
    });
  };
  walk(props.menuTree);
  return used;
});

const routeOptions = computed(() =>
  Object.entries(props.routes)
    .filter(([, route]) => Boolean(route.component))
    .sort(([, left], [, right]) => left.path.localeCompare(right.path))
    .map(([key, route]) => ({
      label: route.path,
      value: key,
      disabled: boundRouteNames.value.has(key)
    }))
);

const activeMenuOptions = computed(() =>
  Object.entries(props.routes)
    .filter(([, route]) => Boolean(route.component))
    .sort(([, left], [, right]) => left.path.localeCompare(right.path))
    .map(([key, route]) => ({ label: `${route.path}（${key}）`, value: key }))
);

const typeOptions = [
  { label: '目录', value: 'M' },
  { label: '页面', value: 'C' },
  { label: '按钮', value: 'F' }
];

watch(visible, open => {
  if (!open) return;

  hydrating.value = true;
  Object.assign(form, {
    parent_id: props.menu?.parent_id ?? props.defaultParentId ?? null,
    menu_type: props.menu?.menu_type ?? props.defaultMenuType ?? 'M',
    menu_name: props.menu?.menu_name ?? '',
    order_num: props.menu?.order_num ?? props.defaultOrderNum ?? 1,
    path: props.menu?.path ?? '',
    route_name: props.menu?.route_name ?? null,
    component: props.menu?.component ?? '',
    query_param: props.menu?.query_param ?? '',
    is_cache: props.menu?.is_cache ?? 'Y',
    visible: props.menu?.visible ?? '0',
    status: props.menu?.status ?? '0',
    perms: props.menu?.perms ?? '',
    icon: props.menu?.icon ?? '',
    active_menu: props.menu?.active_menu ?? '',
    remark: props.menu?.remark ?? ''
  });
  void nextTick(() => {
    formRef.value?.restoreValidation();
    hydrating.value = false;
  });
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
    if (hydrating.value) return;

    if (type === 'F') {
      form.path = '';
      form.route_name = null;
      form.component = '';
      form.query_param = '';
      form.is_cache = 'Y';
      form.active_menu = '';
      form.icon = '';
      form.perms = '';
      form.visible = '0';
    } else if (type === 'M') {
      form.route_name = null;
      form.component = '';
      form.query_param = '';
      form.is_cache = 'Y';
      form.active_menu = '';
      form.perms = '';
    } else if (previous !== 'C') {
      form.path = '';
      form.component = '';
      form.query_param = '';
      form.is_cache = 'Y';
      form.active_menu = '';
    }

    void nextTick(() => formRef.value?.restoreValidation());
  }
);

watch(
  () => form.visible,
  visibleValue => {
    if (hydrating.value || visibleValue === '1') return;
    form.active_menu = '';
  }
);

function toMenuOptions(nodes: Api.Menu.Node[]): TreeOption[] {
  return nodes.map(node => {
    const children = toMenuOptions(node.children);
    return {
      key: node.id,
      label: node.menu_name,
      ...(children.length ? { children } : {})
    };
  });
}

function payload() {
  const isButton = form.menu_type === 'F';
  const isMenuPage = form.menu_type === 'C';
  const isDirectory = form.menu_type === 'M';

  return {
    parent_id: form.parent_id,
    menu_name: form.menu_name.trim(),
    order_num: form.order_num ?? 0,
    menu_type: form.menu_type,
    path: isButton ? null : form.path.trim() || null,
    route_name: isMenuPage ? form.route_name : null,
    component: isMenuPage ? form.component.trim() || null : null,
    query_param: isMenuPage ? form.query_param.trim() || null : null,
    is_cache: isMenuPage ? form.is_cache : ('Y' as const),
    visible: isButton ? ('0' as const) : form.visible,
    status: form.status,
    perms: isDirectory ? null : form.perms.trim() || null,
    icon: isButton ? null : form.icon.trim() || null,
    active_menu: isMenuPage && form.visible === '1' ? form.active_menu.trim() || null : null,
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
    :auto-focus="false"
    :close-on-esc="!submitting"
    :mask-closable="!submitting"
    :title="isEdit ? '编辑菜单' : '新建菜单'"
    style="width: min(780px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm
      ref="formRef"
      :model="form"
      :rules="rules"
      label-placement="left"
      label-align="right"
      label-width="88"
    >
      <div class="grid gap-x-14px sm:grid-cols-2">
        <NFormItem class="sm:col-span-2" label="上级菜单" path="parent_id">
          <NTreeSelect
            v-model:value="form.parent_id"
            :options="parentOptions"
            clearable
            filterable
            placeholder="顶级菜单"
          />
        </NFormItem>
        <NFormItem class="sm:col-span-2" label="菜单类型" required>
          <NRadioGroup v-model:value="form.menu_type">
            <NRadioButton v-for="option in typeOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </NRadioButton>
          </NRadioGroup>
        </NFormItem>
        <NFormItem label="菜单名称" path="menu_name" required>
          <NInput
            v-model:value="form.menu_name"
            maxlength="64"
            show-count
            placeholder="例如：部门管理"
          />
        </NFormItem>
        <NFormItem label="显示顺序" path="order_num" required>
          <NInputNumber v-model:value="form.order_num" class="w-full" :min="0" :precision="0" />
        </NFormItem>
      </div>

      <div class="mb-10px mt-2px border-t border-line pt-14px">
        <h4 class="m-0 text-13px font-600 text-ink">路由与权限</h4>
        <p class="m-0 mt-2px text-12px text-muted">
          页面菜单只能关联系统中已有页面，选择后自动带出访问路径和组件路径。
        </p>
      </div>
      <div class="grid gap-x-14px sm:grid-cols-2">
        <NFormItem
          v-if="form.menu_type === 'C'"
          class="sm:col-span-2"
          label="关联页面"
          path="route_name"
          required
        >
          <NSelect
            v-model:value="form.route_name"
            :options="routeOptions"
            filterable
            clearable
            placeholder="选择系统中已注册的页面"
          />
        </NFormItem>
        <NFormItem v-if="form.menu_type !== 'F'" label="路由地址" path="path" required>
          <NInput
            v-model:value="form.path"
            :disabled="form.menu_type === 'C'"
            placeholder="/system/example"
          />
        </NFormItem>
        <NFormItem v-if="form.menu_type === 'C'" label="组件路径">
          <NInput v-model:value="form.component" disabled placeholder="选择路由后自动带出" />
        </NFormItem>
        <NFormItem
          v-if="form.menu_type !== 'M'"
          label="权限标识"
          path="perms"
          :required="form.menu_type === 'F'"
        >
          <NInput
            v-model:value="form.perms"
            maxlength="100"
            placeholder="例如：system:user:add"
          />
        </NFormItem>
        <NFormItem v-if="form.menu_type === 'C'" label="路由参数" path="query_param">
          <NInput
            v-model:value="form.query_param"
            maxlength="255"
            placeholder="例如：{&quot;id&quot;: 1}"
          />
        </NFormItem>
        <NFormItem v-if="form.menu_type === 'C'" label="页面缓存">
          <NRadioGroup v-model:value="form.is_cache">
            <NRadioButton value="Y">缓存</NRadioButton>
            <NRadioButton value="N">不缓存</NRadioButton>
          </NRadioGroup>
        </NFormItem>
      </div>

      <div class="mb-10px mt-2px border-t border-line pt-14px">
        <h4 class="m-0 text-13px font-600 text-ink">显示设置</h4>
      </div>
      <div class="grid gap-x-14px sm:grid-cols-2">
        <NFormItem v-if="form.menu_type !== 'F'" class="sm:col-span-2" label="菜单图标" path="icon">
          <MenuIconSelect v-model="form.icon" />
        </NFormItem>
        <NFormItem v-if="form.menu_type !== 'F'" label="显示状态">
          <NRadioGroup v-model:value="form.visible">
            <NRadioButton value="0">显示</NRadioButton>
            <NRadioButton value="1">隐藏</NRadioButton>
          </NRadioGroup>
        </NFormItem>
        <NFormItem
          v-if="form.menu_type === 'C' && form.visible === '1'"
          label="激活路由"
          path="active_menu"
          required
        >
          <NSelect
            v-model:value="form.active_menu"
            :options="activeMenuOptions"
            filterable
            clearable
            placeholder="选择隐藏后仍要高亮的菜单"
          />
        </NFormItem>
        <NFormItem label="菜单状态" path="status">
          <NRadioGroup v-model:value="form.status">
            <NRadioButton value="0">正常</NRadioButton>
            <NRadioButton value="1">停用</NRadioButton>
          </NRadioGroup>
        </NFormItem>
      </div>

      <NFormItem label="备注">
        <NInput
          v-model:value="form.remark"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 4 }"
          maxlength="500"
          placeholder="补充菜单用途、显示范围等信息"
          show-count
        />
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">
          {{ isEdit ? '保存修改' : '创建菜单' }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>
