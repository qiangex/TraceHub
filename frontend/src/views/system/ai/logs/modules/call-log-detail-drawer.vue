<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useLoading } from '@sa/hooks';
import { fetchAiCallLogDetail } from '@/service/api';
import { callTypeLabel, sceneLabel } from '../../modules/table-columns';
import { copyText, formatCostAmount, formatDateTimeSeconds, formatLatencySeconds } from '@/utils/common';

defineOptions({
  name: 'CallLogDetailDrawer'
});

const props = defineProps<{ log: Api.Ai.CallLog | null }>();
const visible = defineModel<boolean>('visible', { required: true });
const { loading, startLoading, endLoading } = useLoading();
const detail = ref<Api.Ai.CallLogDetail | null>(null);

const requestedModel = computed(() => detail.value?.requested_model || detail.value?.model || '-');
const responseModel = computed(() => detail.value?.model || '-');
const fallbackLabel = computed(() => (detail.value?.fallback_used ? '是' : '否'));
const hasAttemptDetails = computed(
  () => Boolean(detail.value && (detail.value.attempt > 1 || detail.value.fallback_used))
);
const requestBody = computed(() => prettyBody(detail.value?.request_body));
const responseBody = computed(() => prettyBody(detail.value?.response_body));
let requestSeq = 0;

function prettyBody(value?: string | null) {
  if (!value) return '';
  try {
    return JSON.stringify(JSON.parse(value), null, 2);
  } catch {
    return value;
  }
}

function httpStatusType(status?: number | null): 'success' | 'warning' | 'error' | 'default' {
  if (status == null) return 'default';
  if (status >= 500) return 'error';
  if (status >= 400) return 'warning';
  return 'success';
}

async function copyValue(value: string | null | undefined, label: string) {
  if (!value) return;

  const copied = await copyText(value);
  if (copied) {
    window.$message?.success(`${label}已复制`);
  } else {
    window.$message?.error('复制失败，请手动选择文本');
  }
}

async function load(id: number) {
  const seq = ++requestSeq;
  detail.value = null;
  startLoading();
  try {
    const { data, error } = await fetchAiCallLogDetail(id);
    if (seq !== requestSeq || error) return;
    detail.value = data ?? null;
  } finally {
    if (seq === requestSeq) endLoading();
  }
}

watch([visible, () => props.log?.id], ([show, id]) => {
  if (!show || !id) return;
  void load(id);
});
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(820px, 100vw)">
    <NDrawerContent :native-scrollbar="false" :body-content-style="{ padding: 0 }" closable>
      <template #header>
        <div class="flex min-w-0 items-center gap-9px text-15px font-600 text-ink">
          <span>调用详情</span>
          <span v-if="log" class="truncate font-mono text-12px font-500 text-muted">
            #{{ log.request_id }}
          </span>
        </div>
      </template>

      <div class="call-log-detail">
        <NSpin :show="loading">
          <div v-if="detail" class="call-log-detail__content">
            <section class="call-log-detail__hero">
              <div class="flex flex-wrap items-center gap-6px">
                <NTag :type="detail.success ? 'success' : 'error'" size="small" :bordered="false">
                  {{ detail.success ? '调用成功' : '调用失败' }}
                </NTag>
                <NTag type="info" size="small" :bordered="false">
                  {{ callTypeLabel(detail.call_type) }}
                </NTag>
                <NTag v-if="detail.is_stream" type="info" size="small" :bordered="false">流式</NTag>
                <NTag v-if="hasAttemptDetails" type="warning" size="small" :bordered="false">
                  {{ detail.fallback_used ? '已切换备用' : `第 ${detail.attempt} 次尝试` }}
                </NTag>
              </div>

              <h2 class="call-log-detail__title">{{ sceneLabel(detail.usage_scene) }}</h2>
              <p class="call-log-detail__time">
                {{ formatDateTimeSeconds(detail.created_at) }}
                <span aria-hidden="true">·</span>
                {{ detail.provider_name }}
              </p>

              <div class="call-log-detail__metrics">
                <div>
                  <span>耗时</span>
                  <strong>{{ formatLatencySeconds(detail.latency_ms) }}</strong>
                </div>
                <div>
                  <span>输入 Token</span>
                  <strong>{{ detail.input_tokens.toLocaleString('zh-CN') }}</strong>
                </div>
                <div>
                  <span>输出 Token</span>
                  <strong>{{ detail.output_tokens.toLocaleString('zh-CN') }}</strong>
                </div>
                <div>
                  <span>总 Token</span>
                  <strong>{{ detail.total_tokens.toLocaleString('zh-CN') }}</strong>
                </div>
                <div v-if="detail.cost_amount != null">
                  <span>费用（上游返回）</span>
                  <strong>{{ formatCostAmount(detail.cost_amount, detail.cost_currency) }}</strong>
                </div>
              </div>
            </section>

            <section class="call-log-detail__section">
              <div class="call-log-detail__section-head">
                <h3>请求信息</h3>
                <span>审计元数据</span>
              </div>

              <div class="call-log-detail__audit-block">
                <div class="min-w-0">
                  <span class="call-log-detail__label">请求 ID</span>
                  <code>{{ detail.request_id }}</code>
                </div>
                <NButton size="tiny" type="primary" quaternary @click="copyValue(detail.request_id, '请求 ID')">
                  <template #icon><SvgIcon icon="mdi:content-copy" /></template>
                  复制
                </NButton>
              </div>

              <div v-if="detail.upstream_request_id" class="call-log-detail__audit-block">
                <div class="min-w-0">
                  <span class="call-log-detail__label">上游请求 ID</span>
                  <code>{{ detail.upstream_request_id }}</code>
                </div>
                <NButton
                  size="tiny"
                  type="primary"
                  quaternary
                  @click="copyValue(detail.upstream_request_id, '上游请求 ID')"
                >
                  <template #icon><SvgIcon icon="mdi:content-copy" /></template>
                  复制
                </NButton>
              </div>

              <div v-if="detail.request_url" class="call-log-detail__endpoint">
                <span class="call-log-detail__label">请求地址</span>
                <code>
                  <span class="text-primary">{{ detail.request_method || 'POST' }}</span>
                  {{ detail.request_url }}
                </code>
              </div>

              <dl class="call-log-detail__facts">
                <div>
                  <dt>调用时间</dt>
                  <dd class="tabular-nums">{{ formatDateTimeSeconds(detail.created_at) }}</dd>
                </div>
                <div>
                  <dt>调用用户</dt>
                  <dd>{{ detail.user_name || '系统调用' }}</dd>
                </div>
                <div>
                  <dt>调用类型</dt>
                  <dd>{{ callTypeLabel(detail.call_type) }}</dd>
                </div>
                <div>
                  <dt>尝试次数</dt>
                  <dd class="tabular-nums">第 {{ detail.attempt }} 次</dd>
                </div>
                <div>
                  <dt>是否切换备用</dt>
                  <dd>{{ fallbackLabel }}</dd>
                </div>
                <div>
                  <dt>模型服务 ID</dt>
                  <dd class="tabular-nums">{{ detail.provider_id ?? '-' }}</dd>
                </div>
                <div>
                  <dt>流式调用</dt>
                  <dd>{{ detail.is_stream ? '是' : '否' }}</dd>
                </div>
                <div>
                  <dt>结束原因</dt>
                  <dd>{{ detail.finish_reason || '-' }}</dd>
                </div>
                <div>
                  <dt>HTTP 状态</dt>
                  <dd>
                    <NTag
                      v-if="detail.http_status != null"
                      size="small"
                      :type="httpStatusType(detail.http_status)"
                      :bordered="false"
                    >
                      {{ detail.http_status }}
                    </NTag>
                    <span v-else>-</span>
                  </dd>
                </div>
              </dl>
            </section>

            <section class="call-log-detail__section">
              <div class="call-log-detail__section-head">
                <h3>模型链路</h3>
                <span>{{ detail.provider_name }}</span>
              </div>

              <dl class="call-log-detail__model-grid">
                <div>
                  <dt>请求配置模型</dt>
                  <dd>{{ requestedModel }}</dd>
                </div>
                <div>
                  <dt>上游响应模型</dt>
                  <dd>{{ responseModel }}</dd>
                </div>
              </dl>
              <p v-if="requestedModel !== responseModel" class="call-log-detail__hint">
                上游实际返回的模型与请求配置不同，排查计费或路由时可重点核对。
              </p>
            </section>

            <section class="call-log-detail__section">
              <div class="call-log-detail__section-head">
                <h3>请求体</h3>
                <NButton
                  v-if="requestBody"
                  size="tiny"
                  type="primary"
                  quaternary
                  @click="copyValue(requestBody, '请求体')"
                >
                  <template #icon><SvgIcon icon="mdi:content-copy" /></template>
                  复制
                </NButton>
              </div>
              <pre v-if="requestBody" class="call-log-detail__body">{{ requestBody }}</pre>
              <p v-else class="call-log-detail__body-empty">该调用没有记录请求体（历史记录或已关闭正文审计）。</p>
            </section>

            <section class="call-log-detail__section">
              <div class="call-log-detail__section-head">
                <h3>响应体</h3>
                <NButton
                  v-if="responseBody"
                  size="tiny"
                  type="primary"
                  quaternary
                  @click="copyValue(responseBody, '响应体')"
                >
                  <template #icon><SvgIcon icon="mdi:content-copy" /></template>
                  复制
                </NButton>
              </div>
              <pre v-if="responseBody" class="call-log-detail__body">{{ responseBody }}</pre>
              <p v-else class="call-log-detail__body-empty">该调用没有记录响应体（历史记录或上游未返回正文）。</p>
            </section>

            <section v-if="!detail.success || detail.error_type || detail.error_message" class="call-log-detail__section">
              <div class="call-log-detail__section-head">
                <h3>错误详情</h3>
                <NTag v-if="detail.error_type" type="error" size="small" :bordered="false">
                  {{ detail.error_type }}
                </NTag>
              </div>
              <pre class="call-log-detail__error">{{ detail.error_message || '没有记录到错误正文' }}</pre>
            </section>

            <NAlert type="warning" :bordered="false" class="call-log-detail__notice">
              请求与响应正文可能包含业务敏感信息，仅在授权的调用审计页面展示。费用只在模型服务明确返回时记录。
            </NAlert>
          </div>

          <NEmpty v-else-if="!loading" description="暂时没有拿到调用详情" class="py-48px" />
        </NSpin>
      </div>

      <template #footer>
        <div class="flex justify-end">
          <NButton type="primary" @click="visible = false">关闭</NButton>
        </div>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.call-log-detail {
  min-height: 100%;
  padding: 18px 20px 28px;
  background: var(--th-panel);
}

.call-log-detail__hero {
  padding: 16px;
  border: 1px solid var(--th-line);
  border-radius: 12px;
  background:
    radial-gradient(circle at 88% 10%, rgb(var(--primary-color) / 0.11), transparent 42%),
    var(--th-sunken);
}

.call-log-detail__title {
  margin: 12px 0 0;
  color: var(--th-ink);
  font-size: 20px;
  font-weight: 650;
  line-height: 1.4;
}

.call-log-detail__time {
  margin: 6px 0 0;
  color: var(--th-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.call-log-detail__metrics {
  display: grid;
  gap: 1px;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  margin-top: 16px;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 8px;
  background: var(--th-line);
}

.call-log-detail__metrics > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
  padding: 10px;
  background: var(--th-panel);
}

.call-log-detail__metrics span,
.call-log-detail__label {
  color: var(--th-muted);
  font-size: 11px;
}

.call-log-detail__metrics strong {
  overflow: hidden;
  color: var(--th-ink);
  font-size: 14px;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.call-log-detail__section {
  margin-top: 18px;
  padding: 15px 16px;
  border: 1px solid var(--th-line);
  border-radius: 10px;
}

.call-log-detail__section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.call-log-detail__section-head h3 {
  margin: 0;
  color: var(--th-ink);
  font-size: 13px;
  font-weight: 600;
}

.call-log-detail__section-head > span {
  overflow: hidden;
  color: var(--th-muted);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.call-log-detail__audit-block {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 12px;
  padding: 10px 11px;
  border-radius: 7px;
  background: var(--th-sunken);
}

.call-log-detail__audit-block + .call-log-detail__audit-block,
.call-log-detail__audit-block + .call-log-detail__endpoint {
  margin-top: 8px;
}

.call-log-detail__audit-block code,
.call-log-detail__endpoint code {
  display: block;
  margin-top: 3px;
  overflow-wrap: anywhere;
  color: var(--th-ink);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 12px;
}

.call-log-detail__endpoint {
  padding: 10px 11px;
  border: 1px solid var(--th-line);
  border-radius: 7px;
}

.call-log-detail__facts {
  display: grid;
  gap: 14px 18px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin: 15px 0 0;
}

.call-log-detail__facts dt,
.call-log-detail__model-grid dt {
  color: var(--th-muted);
  font-size: 11px;
}

.call-log-detail__facts dd,
.call-log-detail__model-grid dd {
  margin: 3px 0 0;
  overflow-wrap: anywhere;
  color: var(--th-ink);
  font-size: 13px;
}

.call-log-detail__model-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin: 14px 0 0;
}

.call-log-detail__model-grid dd {
  padding: 9px 10px;
  border-radius: 6px;
  background: var(--th-sunken);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 12px;
}

.call-log-detail__hint {
  margin: 10px 0 0;
  color: var(--th-warn);
  font-size: 11px;
  line-height: 1.6;
}

.call-log-detail__error {
  margin: 12px 0 0;
  padding: 11px 12px;
  overflow: auto;
  border-radius: 7px;
  background: var(--th-danger-soft);
  color: var(--th-danger);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 12px;
  line-height: 1.6;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.call-log-detail__body {
  max-height: 360px;
  margin: 12px 0 0;
  padding: 11px 12px;
  overflow: auto;
  border-radius: 7px;
  background: var(--th-sunken);
  color: var(--th-ink-soft);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 11px;
  line-height: 1.65;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.call-log-detail__body-empty {
  margin: 12px 0 0;
  color: var(--th-muted);
  font-size: 12px;
}

.call-log-detail__notice {
  margin-top: 18px;
}

@media (max-width: 640px) {
  .call-log-detail {
    padding: 14px 14px 22px;
  }

  .call-log-detail__facts,
  .call-log-detail__model-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
