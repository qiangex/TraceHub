<script setup lang="ts">
import { computed } from 'vue';
import { copyText, formatDateTime } from '@/utils/common';

defineOptions({
  name: 'OpsUnitsPurgeDetailDrawer'
});

const props = defineProps<{
  record: Api.Ops.PurgeRecord | null;
}>();

const visible = defineModel<boolean>('visible', { required: true });

const metrics = computed(() => {
  const record = props.record;

  return record
    ? [
        { label: '服务器', value: record.server_count },
        { label: '程序', value: record.deployment_count },
        { label: '数据库', value: record.database_count },
        { label: '附件', value: record.attachment_count },
        { label: '变更记录', value: record.change_log_count }
      ]
    : [];
});

async function copyCertificate() {
  const certificateNo = props.record?.certificate_no;
  if (!certificateNo) return;

  const copied = await copyText(certificateNo);
  if (copied) {
    window.$message?.success('凭证编号已复制');
  } else {
    window.$message?.error('复制失败，请手动选择文本');
  }
}
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(680px, 100vw)">
    <NDrawerContent
      :native-scrollbar="false"
      :body-content-style="{ padding: 0 }"
      closable
      title="删除凭证详情"
    >
      <div v-if="record" class="ops-purge-detail">
        <section class="ops-purge-detail__hero">
          <div class="min-w-0">
            <span class="ops-purge-detail__eyebrow">DELETION CERTIFICATE</span>
            <h2>{{ record.unit_name_snapshot }}</h2>
            <p>
              原单位 ID：{{ record.unit_id_snapshot }}
              <template v-if="record.unit_code_snapshot"> · {{ record.unit_code_snapshot }}</template>
            </p>
          </div>
          <NTag type="error" size="small" :bordered="false">已彻底删除</NTag>
        </section>

        <section class="ops-purge-detail__section">
          <header class="ops-purge-detail__section-head">
            <h3>删除原因</h3>
          </header>
          <p class="ops-purge-detail__reason">{{ record.reason || '未填写删除原因' }}</p>
        </section>

        <section class="ops-purge-detail__section">
          <header class="ops-purge-detail__section-head">
            <h3>申请与审批</h3>
          </header>
          <dl class="ops-purge-detail__grid">
            <div>
              <dt>申请人</dt>
              <dd>{{ record.requester_name || '-' }}</dd>
            </div>
            <div>
              <dt>申请时间</dt>
              <dd class="tabular-nums">{{ formatDateTime(record.requested_at) }}</dd>
            </div>
            <div>
              <dt>审批人</dt>
              <dd class="flex items-center gap-5px">
                {{ record.reviewer_name || '-' }}
                <NTag v-if="record.is_self_approved" size="tiny" :bordered="false">自审</NTag>
              </dd>
            </div>
            <div>
              <dt>审批时间</dt>
              <dd class="tabular-nums">{{ formatDateTime(record.reviewed_at) }}</dd>
            </div>
            <div class="is-wide">
              <dt>审批备注</dt>
              <dd>{{ record.review_note || '-' }}</dd>
            </div>
          </dl>
        </section>

        <section class="ops-purge-detail__section">
          <header class="ops-purge-detail__section-head">
            <h3>执行信息</h3>
          </header>
          <dl class="ops-purge-detail__grid">
            <div>
              <dt>执行人</dt>
              <dd>{{ record.purged_by_name }}</dd>
            </div>
            <div>
              <dt>执行时间</dt>
              <dd class="tabular-nums">{{ formatDateTime(record.purged_at) }}</dd>
            </div>
          </dl>
          <div class="ops-purge-detail__metrics">
            <div v-for="metric in metrics" :key="metric.label" class="ops-purge-detail__metric">
              <span>{{ metric.label }}</span>
              <strong class="tabular-nums">{{ metric.value }}</strong>
            </div>
          </div>
        </section>

        <section class="ops-purge-detail__section">
          <header class="ops-purge-detail__section-head">
            <h3>凭证编号</h3>
            <NButton size="tiny" type="primary" quaternary @click="copyCertificate">
              <template #icon><SvgIcon icon="mdi:content-copy" /></template>
              复制
            </NButton>
          </header>
          <div class="ops-purge-detail__certificate">
            <code>{{ record.certificate_no }}</code>
          </div>
        </section>
      </div>

      <NEmpty v-else description="没有可展示的删除凭证" class="py-48px" />

      <template #footer>
        <div class="flex justify-end">
          <NButton type="primary" @click="visible = false">关闭</NButton>
        </div>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>
