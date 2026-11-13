<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { createOpsDeleteRequest } from '@/service/api';
import { opsChangedBus } from '@/utils/event-bus';

defineOptions({
  name: 'OpsDeleteRequestDialog'
});

/** 锁定单位只能由创建人发起删除申请，由审批人通过后进入回收站。 */
const props = defineProps<{ unit?: Api.Ops.UnitBrief | Api.Ops.UnitDetail | null }>();
const emit = defineEmits<{ submitted: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const reason = ref('');
const submitting = ref(false);
const canSubmit = computed(() => reason.value.trim().length > 0);

watch(visible, open => {
  if (open) reason.value = '';
});

async function submit() {
  if (!props.unit || !canSubmit.value || submitting.value) return;

  submitting.value = true;
  try {
    const { error } = await createOpsDeleteRequest(props.unit.id, { reason: reason.value.trim() });
    if (error) return;

    window.$message?.success('删除申请已提交，等待管理员确认');
    opsChangedBus.emit(props.unit.id);
    emit('submitted');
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
    title="提交删除申请"
    style="width: min(520px, calc(100vw - 32px))"
  >
    <div class="flex flex-col gap-12px">
      <NAlert type="warning" :bordered="false">
        单位「{{ props.unit?.name }}」已锁定。提交后数据会暂时冻结，管理员审批通过才会移入回收站。
      </NAlert>
      <NForm label-placement="top">
        <NFormItem label="删除原因" required>
          <NInput
            v-model:value="reason"
            type="textarea"
            :rows="4"
            maxlength="2000"
            show-count
            placeholder="说明为什么需要删除该运维档案"
          />
        </NFormItem>
      </NForm>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="error" :disabled="!canSubmit" :loading="submitting" @click="submit">
          确认提交
        </NButton>
      </div>
    </template>
  </NModal>
</template>
