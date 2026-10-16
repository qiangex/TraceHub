<script setup lang="ts">
import { h, onMounted, reactive, ref } from 'vue';
import { NButton } from 'naive-ui';
import { useLoading } from '@sa/hooks';
import { createTag, deleteTag, fetchTags } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import SvgIcon from '@/components/custom/svg-icon.vue';

/**
 * 标签管理：给记录打标签，方便按主题检索。
 *
 * 标签是共用字典，增删之后 metaStore 要强制刷新，否则其他页面的下拉还是旧的。
 */
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

const tags = ref<Api.Tag.ListItem[]>([]);
const form = reactive({ name: '', color: '#2563eb' });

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

async function create() {
  const name = form.name.trim();

  if (!name) {
    window.$message?.warning('请填写标签名');
    return;
  }

  const { error } = await createTag({ name, color: form.color });

  if (error) return;

  window.$message?.success('已创建');
  form.name = '';
  await refreshAll();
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
    title: '标签',
    key: 'name',
    minWidth: 160,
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
    render: row => h('span', { class: 'font-mono text-12px text-muted' }, row.color)
  },
  {
    title: '操作',
    key: 'actions',
    width: 80,
    align: 'right',
    render: row =>
      h(
        NButton,
        { size: 'small', quaternary: true, type: 'error', title: '删除', onClick: () => remove(row) },
        { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
      )
  }
];

onMounted(load);
</script>

<template>
  <div class="flex flex-col">
    <PageHeader title="标签管理" subtitle="给记录打标签，方便按主题检索" />

    <div class="card-pad">
      <div class="mb-16px flex flex-wrap items-center gap-10px">
        <NInput v-model:value="form.name" class="w-200px" placeholder="标签名" maxlength="20" />
        <NColorPicker v-model:value="form.color" :show-alpha="false" :modes="['hex']" class="w-120px" />
        <NButton type="primary" @click="create">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建标签
        </NButton>
      </div>

      <NDataTable size="small" :columns="columns" :data="tags" :loading="loading" :row-key="rowKey" />
    </div>
  </div>
</template>

<style scoped></style>
