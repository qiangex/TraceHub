<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { approveOpsDeleteRequest, rejectOpsDeleteRequest } from '@/service/api';
import { opsChangedBus } from '@/utils/event-bus';

defineOptions({
  name: 'OpsUnitReviewDialog'
});

/** 管理员审批锁定单位的删除申请。 */
const props = defineProps<{
  unit: Api.Ops.UnitDetail | null;
  request: Api.Ops.DeleteRequest | null;
  mode: 'approve' | 'reject';
}>();
const emit = defineEmits<{ reviewed: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const note = ref('');
const submitting = ref(false);
const title = computed(() => (props.mode === 'approve' ? '审批通过删除申请' : '驳回删除申请'));

watch(visible, open => {
  if (open) note.value = '';
});

function submit() {
  if (!props.request || submitting.value) return;

  if (props.mode === 'reject') {
    void runReview();
    return;
  }

  window.$dialog?.warning({
    title: '确认审批通过',
    content: `确认批准删除「${props.unit?.name ?? props.request.unit_name ?? '该单位'}」？通过后单位进入回收站，保留期内仍可恢复。`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: runReview
  });
}

async function runReview() {
  if (!props.request || submitting.value) return;

  submitting.value = true;
  try {
    const payload = { note: note.value.trim() || null };
    const { error } =
      props.mode === 'approve'
        ? await approveOpsDeleteRequest(props.request.id, payload)
        : await rejectOpsDeleteRequest(props.request.id, payload);
    if (error) return;

    window.$message?.success(props.mode === 'approve' ? '已通过，单位已移入回收站' : '已驳回删除申请');
    opsChangedBus.emit(props.request.unit_id);
    emit('reviewed');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :title="title"
    style="width: min(540px, calc(100vw - 32px))"
  >
    <div class="flex flex-col gap-12px">
      <NAlert :type="props.mode === 'approve' ? 'warning' : 'info'" :bordered="false">
        {{ props.mode === 'approve'
          ? '审批通过后不会立即物理删除，单位会进入回收站并保留一段时间。'
          : '驳回后单位保持锁定，并恢复编辑能力。' }}
      </NAlert>
      <dl class="ops-review-summary">
        <div>
          <dt>申请人</dt>
          <dd>{{ props.request?.requester_name ?? '-' }}</dd>
        </div>
        <div>
          <dt>删除原因</dt>
          <dd>{{ props.request?.reason ?? '-' }}</dd>
        </div>
      </dl>
      <NForm label-placement="top">
        <NFormItem label="审批意见（可选）">
          <NInput
            v-model:value="note"
            type="textarea"
            :rows="3"
            maxlength="2000"
            show-count
            placeholder="填写审批说明"
          />
        </NFormItem>
      </NForm>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton
          :type="props.mode === 'approve' ? 'primary' : 'error'"
          :loading="submitting"
          @click="submit"
        >
          确认
        </NButton>
      </div>
    </template>
  </NModal>
</template>
