<script setup lang="ts">
import { h, onMounted, ref } from 'vue';
import { NButton } from 'naive-ui';
import { useLoading } from '@sa/hooks';
import { deleteTag, fetchTags } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import SvgIcon from '@/components/custom/svg-icon.vue';
import TagFormDialog from './modules/tag-form-dialog.vue';

/**
 * 标签管理：给记录打标签，方便按主题检索。
 *
 * 标签是共用字典，增删之后 metaStore 要强制刷新，否则其他页面的下拉还是旧的。
 * 新建 / 编辑收在弹窗里，页面只留列表和右上角一个按钮。
 */
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

const tags = ref<Api.Tag.ListItem[]>([]);
const formVisible = ref(false);
const editing = ref<Api.Tag.ListItem | null>(null);

const tableThemeOverrides = { borderColor: 'var(--th-line)' };

async function load() {
  startLoading();
  try {
    const { data } = await fetchTags();
    tags.value = data ?? [];
  } finally {
    endLoading();
  }
}

async function refreshAll() {
  await metaStore.load(true);
  await load();
}

function rowKey(row: Api.Tag.ListItem) {
  return row.id;
}

function openCreate() {
  editing.value = null;
  formVisible.value = true;
}

function openEdit(tag: Api.Tag.ListItem) {
  editing.value = tag;
  formVisible.value = true;
}

function remove(tag: Api.Tag.ListItem) {
  window.$dialog?.warning({
    title: '删除标签',
    content: `确认删除标签「${tag.name}」？`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteTag(tag.id);

      if (error) return;

      window.$message?.success('已删除');
      await refreshAll();
    }
  });
}

const columns: NaiveUI.TableColumn<Api.Tag.ListItem>[] = [
  {
    title: '序号',
    key: 'index',
    width: 64,
    align: 'center',
    titleAlign: 'center',
    fixed: 'left',
    render: (_row, index) => index + 1
  },
  {
    title: '标签',
    key: 'name',
    minWidth: 160,
    align: 'left',
    titleAlign: 'center',
    render: row =>
      h('div', { class: 'flex items-center gap-8px' }, [
        h('span', { class: 'size-8px rd-full', style: { background: row.color } }),
        row.name
      ])
  },
  {
    title: '颜色',
    key: 'color',
    width: 120,
    align: 'center',
    titleAlign: 'center',
    render: row => h('span', { class: 'font-mono text-12px text-muted' }, row.color)
  },
  {
    title: '操作',
    key: 'actions',
    width: 110,
    align: 'center',
    titleAlign: 'center',
    fixed: 'right',
    render: row =>
      h('div', { class: 'flex justify-center gap-4px' }, [
        h(
          NButton,
          { size: 'small', quaternary: true, title: '编辑', onClick: () => openEdit(row) },
          { icon: () => h(SvgIcon, { icon: 'mdi:pencil-outline' }) }
        ),
        h(
          NButton,
          { size: 'small', quaternary: true, type: 'error', title: '删除', onClick: () => remove(row) },
          { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
        )
      ])
  }
];

onMounted(load);
</script>

<template>
  <div class="flex flex-col">
    <PageHeader>
      <template #actions>
        <NButton type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建标签
        </NButton>
      </template>
    </PageHeader>

    <div class="card overflow-hidden">
      <NDataTable
        size="small"
        :bordered="false"
        :single-line="false"
        :columns="columns"
        :data="tags"
        :loading="loading"
        :row-key="rowKey"
        :scroll-x="500"
        :theme-overrides="tableThemeOverrides"
      />
    </div>

    <TagFormDialog v-model:visible="formVisible" :tag="editing" @saved="refreshAll" />
  </div>
</template>

<style scoped></style>
