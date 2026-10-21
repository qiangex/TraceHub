<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { TreeOption } from 'naive-ui';
import { cascadeDeleteMenus } from '@/service/api';

defineOptions({
  name: 'MenuCascadeDeleteDialog'
});

const props = defineProps<{
  menuTree: Api.Menu.Node[];
}>();

const emit = defineEmits<{ deleted: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const checkedKeys = ref<Array<string | number>>([]);
const expandedKeys = ref<Array<string | number>>([]);
const submitting = ref(false);

const options = computed(() => toOptions(props.menuTree));
const expandableKeys = computed(() => collectExpandableKeys(options.value));
const allExpanded = computed(() => expandableKeys.value.every(key => expandedKeys.value.includes(key)));
const selectedCount = computed(() => checkedKeys.value.length);

watch(visible, open => {
  if (!open) return;
  checkedKeys.value = [];
  expandedKeys.value = collectExpandableKeys(options.value);
});

function toOptions(nodes: Api.Menu.Node[]): TreeOption[] {
  return nodes.map(node => {
    const children = toOptions(node.children);
    return {
      key: node.id,
      label: node.menu_name,
      ...(children.length ? { children } : {})
    };
  });
}

function collectExpandableKeys(nodes: TreeOption[]): Array<string | number> {
  return nodes.flatMap(node => {
    const children = (node.children ?? []) as TreeOption[];
    const key = children.length && typeof node.key === 'number' ? [node.key] : [];
    return [...key, ...collectExpandableKeys(children)];
  });
}

function toggleExpandAll() {
  expandedKeys.value = allExpanded.value ? [] : [...expandableKeys.value];
}

function confirmDelete() {
  if (!checkedKeys.value.length || submitting.value) return;

  window.$dialog?.warning({
    title: '级联删除菜单',
    content: `已选择 ${selectedCount.value} 个菜单，删除时会连同其全部子菜单一起移除，是否继续？`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      submitting.value = true;
      try {
        const { error } = await cascadeDeleteMenus({
          menu_ids: checkedKeys.value.map(Number)
        });
        if (error) return;

        window.$message?.success('菜单及其子菜单已删除');
        emit('deleted');
        visible.value = false;
      } finally {
        submitting.value = false;
      }
    }
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :auto-focus="false"
    :close-on-esc="!submitting"
    :mask-closable="!submitting"
    title="级联删除菜单"
    style="width: min(640px, calc(100vw - 32px))"
  >
    <div class="mb-10px flex flex-wrap items-center justify-between gap-8px">
      <p class="m-0 text-12px text-muted">
        选中父菜单时会连同其全部子菜单一起删除。
      </p>
      <NButton size="small" quaternary @click="toggleExpandAll">
        {{ allExpanded ? '全部折叠' : '全部展开' }}
      </NButton>
    </div>
    <div class="max-h-460px overflow-auto rd-10px border border-line p-10px">
      <NTree
        v-model:checked-keys="checkedKeys"
        v-model:expanded-keys="expandedKeys"
        :data="options"
        block-line
        cascade
        checkable
      />
    </div>

    <template #footer>
      <div class="flex items-center justify-between gap-12px">
        <span class="text-12px text-muted">已选择 {{ selectedCount }} 项</span>
        <div class="flex gap-8px">
          <NButton :disabled="submitting" @click="visible = false">取消</NButton>
          <NButton
            type="error"
            :loading="submitting"
            :disabled="!selectedCount"
            @click="confirmDelete"
          >
            删除选中菜单
          </NButton>
        </div>
      </div>
    </template>
  </NModal>
</template>
