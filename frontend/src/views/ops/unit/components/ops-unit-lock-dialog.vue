<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { lockOpsUnit, unlockOpsUnit } from '@/service/api';

defineOptions({
  name: 'OpsUnitLockDialog'
});

/** 锁定 / 解锁单位；管理员强制解锁必须填写原因。 */
const props = defineProps<{
  unit: Api.Ops.UnitDetail | null;
  mode: 'lock' | 'unlock';
  forceUnlock?: boolean;
}>();
const emit = defineEmits<{ changed: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const reason = ref('');
const submitting = ref(false);
const reasonRequired = computed(() => props.mode === 'unlock' && Boolean(props.forceUnlock));
const title = computed(() => (props.mode === 'lock' ? '锁定运维单位' : '解锁运维单位'));
const canSubmit = computed(() => !reasonRequired.value || reason.value.trim().length > 0);

watch(visible, open => {
  if (open) reason.value = '';
});

async function submit() {
  if (!props.unit || submitting.value || !canSubmit.value) return;

  submitting.value = true;
  try {
    const payload = { reason: reason.value.trim() || null };
    const { error } =
      props.mode === 'lock'
        ? await lockOpsUnit(props.unit.id, payload)
        : await unlockOpsUnit(props.unit.id, payload);
    if (error) return;

    window.$message?.success(props.mode === 'lock' ? '单位已锁定' : '单位已解锁');
    emit('changed');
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
    style="width: min(520px, calc(100vw - 32px))"
  >
    <div class="flex flex-col gap-12px">
      <NAlert :type="props.mode === 'lock' ? 'warning' : 'info'" :bordered="false">
        <template v-if="props.mode === 'lock'">
          锁定后普通用户不能删除「{{ props.unit?.name }}」及其服务器、程序、数据库和附件，
          但日常修改不受影响。
        </template>
        <template v-else-if="props.forceUnlock">
          你正在以系统管理员身份强制解锁。请填写原因，操作会写入变更记录。
        </template>
        <template v-else>确认解除「{{ props.unit?.name }}」的删除保护？</template>
      </NAlert>
      <NForm label-placement="top">
        <NFormItem :label="props.mode === 'lock' ? '锁定原因（可选）' : '解锁原因'" :required="reasonRequired">
          <NInput
            v-model:value="reason"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-count
            :placeholder="props.mode === 'lock' ? '说明锁定目的，便于后续追溯' : '说明解锁原因'"
          />
        </NFormItem>
      </NForm>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton
          :type="props.mode === 'lock' ? 'warning' : 'primary'"
          :disabled="!canSubmit"
          :loading="submitting"
          @click="submit"
        >
          确认
        </NButton>
      </div>
    </template>
  </NModal>
</template>
