<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useLoading } from '@sa/hooks';
import { deleteTag, fetchTags } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createTagColumns } from './modules/table-columns';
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

const columns = createTagColumns({
  onEdit: openEdit,
  onRemove: remove
});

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
