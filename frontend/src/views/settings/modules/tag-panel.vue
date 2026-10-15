<script setup lang="ts">
import { NButton, NColorPicker, NDataTable, NInput } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { Plus, Trash2 } from 'lucide-vue-next'
import { h, onMounted, reactive, ref } from 'vue'

import { useLoading } from '@/hooks/common/use-loading'
import { createTag, deleteTag, fetchTags } from '@/service/api'
import { useMetaStore } from '@/store/modules/meta'
import type { Tag } from '@/typings/api'
import { confirmDialog, message } from '@/utils/feedback'

const metaStore = useMetaStore()
const { loading, withLoading } = useLoading()

const tags = ref<Tag[]>([])
const form = reactive({ name: '', color: '#2563eb' })

async function load() {
  await withLoading(async () => {
    tags.value = await fetchTags()
  })
}

async function create() {
  const name = form.name.trim()
  if (!name) {
    message()?.warning('请填写标签名')
    return
  }

  await createTag({ name, color: form.color })
  message()?.success('已创建')
  form.name = ''
  await metaStore.load(true)
  await load()
}

async function remove(tag: Tag) {
  const ok = await confirmDialog({
    title: '删除标签',
    content: `确定删除标签「${tag.name}」？`,
    danger: true,
    positiveText: '删除',
  })
  if (!ok) return

  await deleteTag(tag.id)
  message()?.success('已删除')
  await metaStore.load(true)
  await load()
}

const columns: DataTableColumns<Tag> = [
  {
    title: '标签',
    key: 'name',
    minWidth: 160,
    render: (row) =>
      h('div', { class: 'flex items-center gap-2' }, [
        h('span', { class: 'size-2 rounded-full', style: { background: row.color } }),
        row.name,
      ]),
  },
  {
    title: '颜色',
    key: 'color',
    width: 120,
    render: (row) => h('span', { class: 'font-mono text-xs text-muted' }, row.color),
  },
  {
    title: '',
    key: 'actions',
    width: 80,
    align: 'right',
    render: (row) =>
      h(
        NButton,
        { size: 'small', quaternary: true, type: 'error', onClick: () => remove(row) },
        { icon: () => h(Trash2, { size: 14 }) },
      ),
  },
]

onMounted(load)
</script>

<template>
  <div class="card-pad">
    <div class="mb-4 flex flex-wrap items-center gap-2.5">
      <NInput v-model:value="form.name" style="width: 200px" placeholder="标签名" maxlength="20" />
      <NColorPicker v-model:value="form.color" :show-alpha="false" :modes="['hex']" style="width: 120px" />
      <NButton type="primary" @click="create">
        <template #icon><Plus :size="15" /></template>
        新建标签
      </NButton>
    </div>

    <NDataTable size="small" :columns="columns" :data="tags" :loading="loading" :row-key="(row: Tag) => row.id" />
  </div>
</template>
