<script setup lang="ts">
import { computed } from 'vue';
import { copyText } from '@/utils/common';
import { buildOpsUnitCopyText } from '@/utils/ops';

defineOptions({
  name: 'OpsUnitCopyDialog'
});

const props = defineProps<{
  unit: Api.Ops.UnitDetail;
  servers: Api.Ops.Server[];
  deployments: Api.Ops.Deployment[];
  databases: Api.Ops.Database[];
  attachments: Api.Ops.Attachment[];
}>();

const visible = defineModel<boolean>('visible', { required: true });

const content = computed(() =>
  buildOpsUnitCopyText({
    unit: props.unit,
    servers: props.servers,
    deployments: props.deployments,
    databases: props.databases,
    attachments: props.attachments
  })
);

async function copyAll() {
  if (await copyText(content.value)) {
    window.$message?.success('已复制运维单位全部信息');
    return;
  }

  window.$message?.error('复制失败，浏览器没有授予剪贴板权限');
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    title="复制运维单位信息"
    style="width: min(780px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <div class="flex flex-col gap-12px">
      <NAlert type="info" :bordered="false">
        预览包含单位资料和全部未删除的服务器、程序部署、数据库、附件信息，可直接复制发送给其他人员。
        密码仅显示保存状态，不包含明文。
      </NAlert>
      <div class="max-h-[min(58vh,520px)] overflow-auto rd-9px border border-line bg-sunken px-14px py-12px">
        <pre class="m-0 whitespace-pre-wrap break-words font-mono text-12px leading-relaxed text-ink-soft">{{
          content
        }}</pre>
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton secondary type="info" @click="visible = false">关闭</NButton>
        <NButton type="primary" @click="copyAll">
          <template #icon><SvgIcon icon="mdi:content-copy" /></template>
          复制全部
        </NButton>
      </div>
    </template>
  </NModal>
</template>
