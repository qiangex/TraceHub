<script setup lang="ts">
import { NButton, NSpin } from 'naive-ui'
import { Pencil, Plus, Trash2 } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'

import PageHeader from '@/components/common/page-header/index.vue'
import { useBoolean } from '@/hooks/common/use-boolean'
import { useLoading } from '@/hooks/common/use-loading'
import { deleteProject, fetchProjectSummary, fetchProjects } from '@/service/api'
import { useMetaStore } from '@/store/modules/meta'
import type { Project, ProjectSummary } from '@/typings/api'
import { confirmDialog, message } from '@/utils/feedback'

import ProjectFormDialog from './modules/project-form-dialog.vue'

defineOptions({ name: 'projects' })

/**
 * 项目管理：一行一个项目。
 * 只保留「未闭环」和「超期」两个数字——它们决定要不要现在处理这个项目，
 * 已完成的量级去记录台账里查就行。
 */
const metaStore = useMetaStore()
const { loading, withLoading } = useLoading()
const { bool: formVisible, setTrue: openForm } = useBoolean()

const summaries = ref<ProjectSummary[]>([])
const projects = ref<Project[]>([])
const editing = ref<Project | null>(null)

/** 未闭环 = 总数 - 已完成 - 不做 */
function openCount(summary: ProjectSummary) {
  return summary.total - summary.done - summary.wont_do
}

const metrics = computed(() => {
  const open = summaries.value.reduce((sum, entry) => sum + openCount(entry), 0)
  const overdue = summaries.value.reduce((sum, entry) => sum + entry.overdue, 0)
  return [
    { label: '项目数', value: summaries.value.length, danger: false },
    { label: '未闭环记录', value: open, danger: false },
    { label: '已超期', value: overdue, danger: true },
  ]
})

function ownerName(projectId: number) {
  return projects.value.find((entry) => entry.id === projectId)?.owner?.display_name ?? '-'
}

async function load() {
  await withLoading(async () => {
    const [summaryList, projectList] = await Promise.all([fetchProjectSummary(), fetchProjects()])
    summaries.value = summaryList
    projects.value = projectList
  })
}

function openCreate() {
  editing.value = null
  openForm()
}

function openEdit(summary: ProjectSummary) {
  const project = projects.value.find((entry) => entry.id === summary.project_id)
  if (!project) return
  editing.value = project
  openForm()
}

/** 项目改完，下拉选项和汇总都得跟着更新。 */
async function handleSaved() {
  await metaStore.load(true)
  await load()
}

async function remove(summary: ProjectSummary) {
  const ok = await confirmDialog({
    title: '删除项目',
    content: `确定删除项目「${summary.name}」？项目下的记录不会被删除，只会变成"未归类"。`,
    positiveText: '删除',
    danger: true,
  })
  if (!ok) return

  await deleteProject(summary.project_id)
  message()?.success('已删除')
  await handleSaved()
}

onMounted(load)
</script>

<template>
  <div class="page">
    <PageHeader title="项目管理" subtitle="按项目看还有多少记录没闭环，点名称直接筛出该项目的记录">
      <template #actions>
        <NButton type="primary" @click="openCreate">
          <template #icon><Plus :size="15" /></template>
          新建项目
        </NButton>
      </template>
    </PageHeader>

    <div class="mb-5 grid gap-4 sm:grid-cols-3">
      <div
        v-for="metric in metrics"
        :key="metric.label"
        class="border border-line border-l-[3px] bg-panel px-5 py-4"
        :class="metric.danger ? 'border-l-danger' : 'border-l-accent'"
        style="border-radius: var(--radius-card)"
      >
        <div class="text-[26px] leading-none font-semibold text-ink tabular">{{ metric.value }}</div>
        <div class="mt-2 text-xs text-muted">{{ metric.label }}</div>
      </div>
    </div>

    <NSpin :show="loading">
      <p
        v-if="!summaries.length && !loading"
        class="rounded-xl border border-dashed border-line py-20 text-center text-sm text-muted"
      >
        还没有项目，先建一个
      </p>

      <div v-else class="card overflow-hidden">
        <div
          class="grid items-center gap-4 border-b border-line bg-sunken px-5 py-2.5 text-xs font-semibold text-ink-soft"
          style="grid-template-columns: minmax(220px, 2fr) 110px 110px minmax(100px, 1fr) 96px"
        >
          <span>项目</span>
          <span class="text-right">未闭环</span>
          <span class="text-right">已超期</span>
          <span>负责人</span>
          <span class="text-right">操作</span>
        </div>

        <div
          v-for="summary in summaries"
          :key="summary.project_id ?? summary.name"
          class="grid items-center gap-4 border-b border-line px-5 py-3.5 last:border-b-0 hover:bg-sunken"
          style="grid-template-columns: minmax(220px, 2fr) 110px 110px minmax(100px, 1fr) 96px"
        >
          <div class="min-w-0">
            <RouterLink
              v-if="summary.project_id"
              class="text-sm font-medium text-ink transition-colors hover:text-accent"
              :to="{ name: 'ledger', query: { project_id: summary.project_id } }"
            >
              {{ summary.name }}
            </RouterLink>
            <span v-else class="text-sm font-medium text-ink">{{ summary.name }}</span>
            <div class="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
              <span v-if="summary.project_id">共 {{ summary.total }} 条</span>
              <span v-if="summary.stale" class="text-warn">停滞 {{ summary.stale }}</span>
            </div>
          </div>

          <div class="text-right text-sm font-semibold text-ink tabular">{{ openCount(summary) }}</div>
          <div
            class="text-right text-sm tabular"
            :class="summary.overdue ? 'font-semibold text-danger' : 'text-muted'"
          >
            {{ summary.overdue || '-' }}
          </div>
          <div class="truncate text-xs text-muted">{{ ownerName(summary.project_id) }}</div>

          <div class="flex justify-end gap-1">
            <template v-if="summary.project_id">
              <NButton size="small" quaternary @click="openEdit(summary)">
                <template #icon><Pencil :size="14" /></template>
              </NButton>
              <NButton size="small" quaternary type="error" @click="remove(summary)">
                <template #icon><Trash2 :size="14" /></template>
              </NButton>
            </template>
            <span v-else class="text-xs text-muted">未归类</span>
          </div>
        </div>
      </div>
    </NSpin>

    <ProjectFormDialog v-model="formVisible" :project="editing" @saved="handleSaved" />
  </div>
</template>
