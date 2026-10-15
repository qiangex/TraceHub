<script setup lang="ts">
import { NButton, NSelect, NSpin } from 'naive-ui'
import dayjs from 'dayjs'
import { Copy, RefreshCw } from 'lucide-vue-next'
import { computed, onMounted, ref, watch } from 'vue'
import type { LocationQueryRaw } from 'vue-router'

import PageHeader from '@/components/common/page-header/index.vue'
import MarkdownBlock from '@/components/common/markdown-block/index.vue'
import { useLoading } from '@/hooks/common/use-loading'
import { fetchWeeklyReport } from '@/service/api'
import { useMetaStore } from '@/store/modules/meta'
import type { WeeklyReport } from '@/typings/api'
import { copyText } from '@/utils/common'
import { message } from '@/utils/feedback'

defineOptions({ name: 'reports' })

/**
 * 周报汇总：把一段时间内的新增 / 完成 / 超期汇成一份草稿。
 *
 * 结构沿用全站约定：左侧范围选择 + 右侧正文与明细，控件不横向平铺。
 * 明细的"查看全部"把同一段时间范围带到记录台账，两边口径必然一致。
 */
const RANGES = [
  { label: '近 7 天', days: 7, hint: '一周例会常用' },
  { label: '近 14 天', days: 14, hint: '两周一轮的节奏' },
  { label: '近 30 天', days: 30, hint: '月末复盘' },
]

/** 每个分组的说明文案，以及"查看全部"要带给台账的时间条件。 */
const SECTION_META: Record<string, { hint: string; query: (from: string, to: string) => LocationQueryRaw }> = {
  新增: { hint: '本周期提出', query: (from, to) => ({ created_after: from, created_before: to }) },
  已完成: { hint: '本周期完成', query: (from, to) => ({ completed_after: from, completed_before: to }) },
  超期中: { hint: '当前仍然超期', query: () => ({ overdue_only: '1' }) },
}

const metaStore = useMetaStore()
const { loading, withLoading } = useLoading()

const days = ref(7)
const projectId = ref<number | null>(null)
const report = ref<WeeklyReport | null>(null)

const startDate = computed(() => dayjs().subtract(days.value - 1, 'day').format('YYYY-MM-DD'))
const endDate = computed(() => dayjs().format('YYYY-MM-DD'))

const metrics = computed(() => [
  { label: '新增', value: report.value?.stats.created ?? 0, tone: 'accent' as const },
  { label: '已完成', value: report.value?.stats.completed ?? 0, tone: 'ok' as const },
  { label: '未闭环', value: report.value?.stats.open ?? 0, tone: 'accent' as const },
  { label: '其中超期', value: report.value?.stats.overdue ?? 0, tone: 'danger' as const },
])

const sectionViews = computed(() =>
  Object.entries(report.value?.sections ?? {}).map(([title, lines]) => {
    const config = SECTION_META[title]
    return {
      title,
      lines,
      hint: config?.hint ?? '',
      query: config?.query(startDate.value, endDate.value) ?? {},
    }
  }),
)

const sourceLabel = computed(() => (report.value?.source === 'llm' ? '大模型生成' : '内置规则生成'))

async function load() {
  await withLoading(async () => {
    report.value = await fetchWeeklyReport(days.value, projectId.value)
  })
}

async function copyReport() {
  if (!report.value) return
  if (await copyText(report.value.text)) {
    message()?.success('已复制汇总正文')
    return
  }
  message()?.error('复制失败，浏览器没有授予剪贴板权限')
}

watch([days, projectId], load)

onMounted(() => {
  metaStore.load()
  load()
})
</script>

<template>
  <div class="page">
    <PageHeader title="周报汇总" subtitle="把一段时间的新增、完成、超期汇成草稿，复制出去再用">
      <template #actions>
        <NButton :disabled="!report" @click="copyReport">
          <template #icon><Copy :size="15" /></template>
          复制文本
        </NButton>
        <NButton type="primary" :loading="loading" @click="load">
          <template #icon><RefreshCw :size="15" /></template>
          重新生成
        </NButton>
      </template>
    </PageHeader>

    <div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:gap-5">
      <aside class="card-pad w-full shrink-0 lg:w-[212px]">
        <label class="field-label">时间范围</label>
        <nav class="grid grid-cols-3 gap-1 lg:flex lg:flex-col">
          <button
            v-for="range in RANGES"
            :key="range.days"
            type="button"
            class="cursor-pointer rounded-lg px-3 py-2 text-left text-[13px] transition-colors"
            :class="
              days === range.days
                ? 'bg-accent-soft font-medium text-accent'
                : 'text-ink-soft hover:bg-sunken hover:text-ink'
            "
            @click="days = range.days"
          >
            {{ range.label }}
            <span class="mt-0.5 block text-[11px] font-normal text-muted">{{ range.hint }}</span>
          </button>
        </nav>

        <div class="my-4 h-px bg-line" />

        <label class="field-label">项目</label>
        <NSelect
          v-model:value="projectId"
          style="width: 100%"
          :options="metaStore.projectOptions"
          placeholder="全部项目"
          clearable
        />

        <p class="mt-4 mb-0 text-[11px] leading-relaxed text-muted">
          汇总只出草稿，发出去之前自己过一遍。数据范围 {{ startDate }} ~ {{ endDate }}。
        </p>
      </aside>

      <div class="flex min-w-0 flex-1 flex-col gap-4">
        <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div
            v-for="metric in metrics"
            :key="metric.label"
            class="rounded-xl border border-line border-l-[3px] bg-panel px-5 py-4"
            :class="{
              'border-l-danger': metric.tone === 'danger',
              'border-l-ok': metric.tone === 'ok',
              'border-l-accent': metric.tone === 'accent',
            }"
          >
            <div class="text-[26px] leading-none font-semibold text-ink tabular">{{ metric.value }}</div>
            <div class="mt-2 text-xs text-muted">{{ metric.label }}</div>
          </div>
        </div>

        <NSpin :show="loading">
          <section class="card">
            <header class="flex flex-wrap items-baseline gap-2.5 border-b border-line px-5 py-3.5">
              <h3 class="m-0 text-[15px] font-semibold text-ink">汇总正文</h3>
              <span class="text-xs text-muted">{{ sourceLabel }}</span>
              <span class="ml-auto text-xs text-muted tabular">{{ startDate }} ~ {{ endDate }}</span>
            </header>
            <div class="px-5 py-4">
              <MarkdownBlock v-if="report" :source="report.text" />
            </div>
          </section>

          <div class="mt-4 grid gap-4 lg:grid-cols-3">
            <section v-for="section in sectionViews" :key="section.title" class="card overflow-hidden">
              <header class="flex items-baseline gap-2.5 border-b border-line px-5 py-3.5">
                <h3 class="m-0 text-[15px] font-semibold text-ink">{{ section.title }}</h3>
                <span class="text-xs text-muted tabular">{{ section.lines.length }}</span>
                <span class="text-xs text-muted">{{ section.hint }}</span>
              </header>

              <p v-if="!section.lines.length" class="m-0 px-5 py-4 text-center text-xs text-muted">无</p>
              <ol v-else class="m-0 list-none overflow-y-auto px-5 py-3.5" style="max-height: 260px">
                <li
                  v-for="(line, index) in section.lines"
                  :key="index"
                  class="border-b border-line py-1.5 text-[13px] leading-relaxed text-ink-soft last:border-b-0"
                >
                  {{ line }}
                </li>
              </ol>

              <footer v-if="section.lines.length" class="border-t border-line px-5 py-2.5">
                <RouterLink class="text-xs" :to="{ name: 'ledger', query: section.query }">查看全部</RouterLink>
              </footer>
            </section>
          </div>
        </NSpin>
      </div>
    </div>
  </div>
</template>
