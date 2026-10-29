<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';

import { ITEM_TYPES, colorOf, labelOf } from '@/constants/business';
import { formatDateTime } from '@/utils/common';
import { fetchItemDetail } from '@/service/api';

defineOptions({
  name: 'RecordDrawer'
});

const props = defineProps<{ itemId: number | null }>();
const visible = defineModel<boolean>('visible', { required: true });

const router = useRouter();
const { loading, startLoading, endLoading } = useLoading();
const item = ref<Api.Item.Detail | null>(null);

const typeLabel = computed(() => (item.value ? labelOf(ITEM_TYPES, item.value.type) : ''));
const typeColor = computed(() => (item.value ? colorOf(ITEM_TYPES, item.value.type) : ''));
const recordContent = computed(() => item.value?.description || item.value?.raw_text || '');

let requestSeq = 0;

function sizeInKb(size: number) {
  return `${Math.max(1, Math.round(size / 1024))} KB`;
}

/** 详情页仍保留完整编辑能力，抽屉只做快速核对，需要深操作时在新标签页打开。 */
function openDetailPage() {
  if (!item.value) return;

  const { href } = router.resolve({ name: 'item', params: { id: item.value.id } });
  window.open(href, '_blank', 'noopener,noreferrer');
}

async function load(id: number) {
  const seq = ++requestSeq;
  startLoading();
  try {
    const { data, error } = await fetchItemDetail(id);

    if (seq !== requestSeq || error) return;

    item.value = data ?? null;
  } finally {
    if (seq === requestSeq) endLoading();
  }
}

watch([visible, () => props.itemId], ([show, id]) => {
  if (!show || !id) return;

  item.value = null;
  load(id);
});
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(560px, 100vw)">
    <NDrawerContent :native-scrollbar="false" :body-content-style="{ padding: 0 }" closable>
      <template #header>
        <div class="record-drawer__title">
          <span>记录详情</span>
          <span v-if="item" class="record-drawer__code">{{ item.code }}</span>
        </div>
      </template>

      <div class="record-drawer">
        <NSpin :show="loading" class="block">
          <div v-if="item" class="record-drawer__body">
            <div class="record-drawer__badges">
              <StatusTag :status="item.status" />
              <PriorityTag :priority="item.priority" />
              <span
                class="record-drawer__type"
                :style="{ color: typeColor, background: `${typeColor}14` }"
              >
                {{ typeLabel }}
              </span>
            </div>

            <h2 class="record-drawer__heading">{{ item.title }}</h2>
            <p class="record-drawer__dates">
              创建于 {{ formatDateTime(item.created_at) }} · 最后更新 {{ formatDateTime(item.last_activity_at) }}
            </p>

            <dl class="record-drawer__facts">
              <div>
                <dt>项目</dt>
                <dd>{{ item.project?.name ?? '未归类' }}</dd>
              </div>
              <div>
                <dt>负责人</dt>
                <dd>{{ item.assignee?.display_name ?? '未指派' }}</dd>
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
                <dt>来源</dt>
                <dd>{{ item.source ?? '-' }}</dd>
              </div>
              <div v-if="item.external_ref">
                <dt>外部编号</dt>
                <dd>{{ item.external_ref }}</dd>
              </div>
              <div>
                <dt>附件</dt>
                <dd class="tabular-nums">{{ item.attachments.length }} 个</dd>
              </div>
            </dl>

            <section class="record-drawer__section">
              <h3>记录内容</h3>
              <MarkdownBlock v-if="recordContent" :source="recordContent" />
              <p v-else class="m-0 text-13px text-muted">没有填写记录内容</p>

              <template v-if="item.raw_text">
                <h4 class="record-drawer__subheading">录入原文</h4>
                <blockquote class="record-drawer__raw">{{ item.raw_text }}</blockquote>
              </template>
            </section>

            <section v-if="item.tags.length" class="record-drawer__section">
              <h3>标签</h3>
              <div class="flex flex-wrap gap-6px">
                <span
                  v-for="tag in item.tags"
                  :key="tag.id"
                  class="rd-4px border px-7px text-12px leading-21px"
                  :style="{ color: tag.color, borderColor: `${tag.color}4d` }"
                >
                  {{ tag.name }}
                </span>
              </div>
            </section>

            <section v-if="item.attachments.length" class="record-drawer__section">
              <h3>附件</h3>
              <ul class="record-drawer__attachments">
                <li v-for="file in item.attachments" :key="file.id">
                  <SvgIcon icon="mdi:paperclip" />
                  <a :href="file.url" target="_blank" rel="noopener noreferrer">{{ file.filename }}</a>
                  <span>{{ sizeInKb(file.size) }}</span>
                </li>
              </ul>
            </section>

            <section class="record-drawer__section">
              <div class="record-drawer__section-head">
                <h3>跟进记录</h3>
                <span>{{ item.logs.length }} 条</span>
              </div>
              <div class="record-drawer__log-scroll">
                <ItemTimeline :logs="item.logs" />
              </div>
            </section>
          </div>

          <NEmpty v-else-if="!loading" class="record-drawer__empty" description="暂时没有拿到记录详情" />
        </NSpin>
      </div>

      <template #footer>
        <div class="record-drawer__footer">
          <NButton type="primary" secondary :disabled="!item" @click="openDetailPage">
            <template #icon><SvgIcon icon="mdi:open-in-new" /></template>
            打开详情
          </NButton>
        </div>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.record-drawer__title {
  display: flex;
  align-items: center;
  gap: 9px;
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 600;
}

.record-drawer__code {
  color: var(--th-muted);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 12px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.record-drawer {
  min-height: 100%;
  background: var(--th-panel);
}

.record-drawer__body {
  padding: 18px 20px 28px;
}

.record-drawer__badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.record-drawer__type {
  padding: 0 8px;
  border-radius: 4px;
  font-size: 12px;
  line-height: 21px;
}

.record-drawer__heading {
  margin: 12px 0 0;
  color: var(--th-ink);
  font-size: 20px;
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.45;
}

.record-drawer__dates {
  margin: 7px 0 0;
  color: var(--th-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.record-drawer__facts {
  display: grid;
  gap: 12px 18px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin: 18px 0 0;
  padding: 15px 16px;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  background: var(--th-sunken);
}

.record-drawer__facts dt {
  color: var(--th-muted);
  font-size: 11px;
  line-height: 1.5;
}

.record-drawer__facts dd {
  margin: 2px 0 0;
  color: var(--th-ink);
  font-size: 13px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.record-drawer__section {
  margin-top: 20px;
}

.record-drawer__section h3 {
  margin: 0 0 10px;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 600;
}

.record-drawer__subheading {
  margin: 16px 0 8px;
  color: var(--th-ink);
  font-size: 13px;
  font-weight: 600;
}

.record-drawer__raw {
  margin: 0;
  padding: 10px 13px;
  border-left: 3px solid var(--th-line);
  border-radius: 0 8px 8px 0;
  background: var(--th-sunken);
  color: var(--th-muted);
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.record-drawer__section-head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 10px;
}

.record-drawer__section-head h3 {
  margin: 0;
}

.record-drawer__section-head span {
  color: var(--th-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.record-drawer__attachments {
  margin: 0;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  list-style: none;
}

.record-drawer__attachments li {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 7px;
  padding: 9px 12px;
  color: var(--th-muted);
  font-size: 12px;
}

.record-drawer__attachments li + li {
  border-top: 1px solid var(--th-line);
}

.record-drawer__attachments a {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  color: var(--th-ink-soft);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.record-drawer__attachments a:hover {
  color: rgb(var(--primary-color));
  text-decoration: underline;
}

.record-drawer__attachments span {
  flex: 0 0 auto;
  font-variant-numeric: tabular-nums;
}

.record-drawer__log-scroll {
  max-height: 320px;
  overflow-y: auto;
  padding: 12px;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.record-drawer__log-scroll::-webkit-scrollbar {
  width: 6px;
}

.record-drawer__log-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: var(--th-line-strong);
}

.record-drawer__empty {
  padding: 80px 20px;
}

.record-drawer__footer {
  display: flex;
  width: 100%;
  justify-content: flex-end;
}

@media (max-width: 480px) {
  .record-drawer__body {
    padding: 16px 16px 24px;
  }

  .record-drawer__heading {
    font-size: 18px;
  }

  .record-drawer__facts {
    grid-template-columns: 1fr;
  }

  .record-drawer__footer {
    justify-content: flex-start;
  }

  .record-drawer__footer :deep(.n-button) {
    width: 100%;
  }
}
</style>
