<script setup lang="ts">
import { computed } from 'vue';

import { AI_SIGNAL_LABELS, AI_SOURCE_LABELS } from '@/constants/item';
import { formatDateTime } from '@/utils/common';

defineOptions({
  name: 'ItemDrawerContentPane'
});

const props = defineProps<{ item: Api.Item.Detail }>();

const itemContent = computed(() => props.item.description || props.item.raw_text || '');
const rawText = computed(() => {
  const raw = props.item.raw_text?.trim();

  if (!raw || raw === props.item.description?.trim()) return '';

  return raw;
});
const aiMeta = computed(() => props.item.ai_meta ?? null);
const aiSource = computed(() => {
  const source = aiMeta.value?.source;
  return typeof source === 'string' ? source : null;
});
const aiSourceLabel = computed(() => {
  if (!aiSource.value) return '未记录来源';
  return AI_SOURCE_LABELS[aiSource.value] ?? aiSource.value;
});
const aiConfidence = computed(() => {
  const value = Number(aiMeta.value?.confidence);
  return Number.isFinite(value) ? Math.round(value * 100) : null;
});
const aiSignals = computed(() => {
  const matched = aiMeta.value?.matched;

  if (!Array.isArray(matched)) return [];

  return matched
    .filter((signal): signal is string => typeof signal === 'string')
    .map(signal => AI_SIGNAL_LABELS[signal] ?? signal);
});

function formatDays(value?: number | null) {
  return value === null || value === undefined ? '-' : `${value} 人天`;
}
</script>

<template>
  <section
    id="item-drawer-pane-content"
    class="item-drawer__pane"
    role="tabpanel"
    aria-labelledby="item-drawer-tab-content"
  >
    <section class="item-drawer__section">
      <div class="item-drawer__section-head">
        <h3>记录信息</h3>
        <span>只读</span>
      </div>
      <dl class="item-drawer__facts">
        <div>
          <dt>所属部门</dt>
          <dd>{{ item.dept_name ?? '-' }}</dd>
        </div>
        <div>
          <dt>提出人</dt>
          <dd>{{ item.reporter?.display_name ?? '-' }}</dd>
        </div>
        <div>
          <dt>截止日期</dt>
          <dd class="tabular-nums">{{ item.due_date ?? '-' }}</dd>
        </div>
        <div>
          <dt>完成时间</dt>
          <dd class="tabular-nums">{{ formatDateTime(item.completed_at) }}</dd>
        </div>
        <div>
          <dt>估点</dt>
          <dd class="tabular-nums">{{ formatDays(item.estimated_days) }}</dd>
        </div>
        <div>
          <dt>已报工时</dt>
          <dd class="tabular-nums">{{ formatDays(item.actual_days) }}</dd>
        </div>
        <div>
          <dt>来源</dt>
          <dd>{{ item.source ?? '-' }}</dd>
        </div>
        <div>
          <dt>创建时间</dt>
          <dd class="tabular-nums">{{ formatDateTime(item.created_at) }}</dd>
        </div>
        <div>
          <dt>最后活动</dt>
          <dd class="tabular-nums">{{ formatDateTime(item.last_activity_at) }}</dd>
        </div>
      </dl>
    </section>

    <section class="item-drawer__section">
      <div class="item-drawer__section-head">
        <h3>记录内容</h3>
        <span>{{ itemContent.length }} 字</span>
      </div>
      <MarkdownBlock v-if="itemContent" :source="itemContent" />
      <p v-else class="item-drawer__empty-copy">没有填写记录内容</p>

      <details v-if="rawText" class="item-drawer__raw" open>
        <summary>
          <span class="item-drawer__raw-title">
            <SvgIcon icon="mdi:text-box-outline" />
            录入原文
          </span>
          <span class="item-drawer__raw-toggle">
            {{ rawText.length }} 字
            <SvgIcon icon="mdi:chevron-right" class="item-drawer__raw-chevron" />
          </span>
        </summary>
        <blockquote>{{ rawText }}</blockquote>
      </details>
    </section>

    <section v-if="aiMeta" class="item-drawer__ai">
      <div class="item-drawer__ai-head">
        <SvgIcon icon="mdi:creation-outline" />
        <span class="item-drawer__ai-label">AI 解析</span>
        <span>{{ aiSourceLabel }}</span>
        <span v-if="aiConfidence !== null">· 置信度 {{ aiConfidence }}%</span>
      </div>
      <div v-if="aiSignals.length" class="item-drawer__ai-signals">
        <span v-for="signal in aiSignals" :key="signal">{{ signal }}</span>
      </div>
      <p v-else class="item-drawer__ai-empty">未记录命中的解析信号</p>
    </section>
  </section>
</template>

<style scoped>
.item-drawer__facts {
  display: grid;
  gap: 0 18px;
  margin: 0;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  padding: 2px 14px;
  background: var(--th-sunken);
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.item-drawer__facts > div {
  min-width: 0;
  border-bottom: 1px dashed var(--th-line);
  padding: 8px 0;
}

.item-drawer__facts > div:nth-last-child(-n + 3) {
  border-bottom: 0;
}

.item-drawer__facts dt {
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.45;
}

.item-drawer__facts dd {
  min-width: 0;
  margin: 2px 0 0;
  color: var(--th-ink-soft);
  font-size: 12.5px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.item-drawer__pane :deep(.md-body) {
  font-size: 12.5px;
  line-height: 1.7;
}

.item-drawer__empty-copy {
  margin: 0;
  border: 1px dashed var(--th-line-strong);
  border-radius: 8px;
  padding: 12px 14px;
  background: var(--th-sunken);
  color: var(--th-muted);
  font-size: 12.5px;
  line-height: 1.65;
}

.item-drawer__raw {
  margin-top: 14px;
  border-top: 1px solid var(--th-line);
}

.item-drawer__raw summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 2px 7px;
  color: var(--th-ink-soft);
  cursor: pointer;
  list-style: none;
  user-select: none;
}

.item-drawer__raw summary::-webkit-details-marker {
  display: none;
}

.item-drawer__raw-title,
.item-drawer__raw-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.item-drawer__raw-title {
  font-size: 11.5px;
  font-weight: 600;
}

.item-drawer__raw-title svg {
  color: var(--item-accent);
  font-size: 14px;
}

.item-drawer__raw-toggle {
  color: var(--th-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
}

.item-drawer__raw-chevron {
  font-size: 13px;
  transition: transform 150ms ease;
}

.item-drawer__raw[open] .item-drawer__raw-chevron {
  transform: rotate(90deg);
}

.item-drawer__raw blockquote {
  max-height: 260px;
  margin: 0;
  overflow-y: auto;
  border: 1px solid var(--th-line);
  border-left: 3px solid color-mix(in srgb, var(--item-accent) 50%, var(--th-line));
  border-radius: 0 7px 7px 0;
  padding: 11px 13px;
  background: var(--th-sunken);
  color: var(--th-muted);
  font-size: 12px;
  line-height: 1.7;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.item-drawer__ai {
  margin-top: 16px;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  padding: 10px 12px;
  background: color-mix(in srgb, var(--th-sunken) 66%, var(--th-panel));
}

.item-drawer__ai-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.5;
}

.item-drawer__ai-head svg {
  color: var(--item-accent);
  font-size: 13px;
}

.item-drawer__ai-label {
  color: var(--th-ink-soft);
  font-weight: 600;
}

.item-drawer__ai-signals {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 7px;
}

.item-drawer__ai-signals span {
  border: 1px solid var(--th-line);
  border-radius: 999px;
  padding: 1px 7px;
  background: var(--th-panel);
  color: var(--th-ink-soft);
  font-size: 10.5px;
  line-height: 17px;
}

.item-drawer__ai-empty {
  margin: 5px 0 0;
  color: var(--th-muted);
  font-size: 11px;
  line-height: 1.5;
}

@media (max-width: 720px) {
  .item-drawer__facts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .item-drawer__facts > div:nth-last-child(-n + 3) {
    border-bottom: 1px dashed var(--th-line);
  }

  .item-drawer__facts > div:nth-last-child(-n + 2) {
    border-bottom: 0;
  }
}
</style>
