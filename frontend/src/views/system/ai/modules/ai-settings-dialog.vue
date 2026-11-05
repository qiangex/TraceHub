<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import { fetchAiSettings, updateAiSettings } from '@/service/api';

defineOptions({
  name: 'AiSettingsDialog'
});

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const loading = ref(false);
const submitting = ref(false);
const form = reactive<Api.Ai.SettingsPayload>({
  total_timeout_seconds: 25,
  log_capture_bodies: false,
  log_body_max_chars: 100_000
});

watch(visible, async open => {
  if (!open) return;
  loading.value = true;
  try {
    const { data, error } = await fetchAiSettings();
    if (error || !data) return;
    Object.assign(form, data);
  } finally {
    loading.value = false;
  }
});

async function save() {
  submitting.value = true;
  try {
    const { data, error } = await updateAiSettings({ ...form });
    if (error || !data) return;
    Object.assign(form, data);
    window.$message?.success('调用设置已保存');
    emit('saved');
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
    title="AI 调用设置"
    style="width: min(560px, calc(100vw - 32px))"
  >
    <NSpin :show="loading">
      <NForm label-placement="left" label-width="120">
        <NFormItem label="总超时预算">
          <div class="flex w-full items-center gap-8px">
            <NInputNumber
              v-model:value="form.total_timeout_seconds"
              :min="1"
              :max="300"
              class="min-w-0 flex-1"
            />
            <span class="shrink-0 text-13px text-muted">秒</span>
          </div>
          <template #feedback>
            <span class="text-11px text-muted">
              覆盖“默认模型 → 备用模型”整条降级链，建议小于前端请求超时 30 秒。
            </span>
          </template>
        </NFormItem>

        <NFormItem label="保存调用正文">
          <div class="flex items-center gap-10px">
            <NSwitch v-model:value="form.log_capture_bodies" />
            <span class="text-13px text-muted">
              {{ form.log_capture_bodies ? '保存 Prompt 和上游响应，便于排查' : '只记录用量与错误摘要' }}
            </span>
          </div>
        </NFormItem>

        <NFormItem label="正文最大字符数">
          <NInputNumber
            v-model:value="form.log_body_max_chars"
            :min="0"
            :max="10000000"
            :disabled="!form.log_capture_bodies"
            class="w-full"
          />
          <template #feedback>
            <span class="text-11px text-muted">
              单条请求或响应超过此长度时会截断；仅在保存调用正文时生效。
            </span>
          </template>
        </NFormItem>
      </NForm>
    </NSpin>

    <div class="rd-8px bg-sunken px-12px py-10px text-11px leading-5 text-muted">
      模型 API Key 的加密密钥来自部署环境变量
      <code class="font-mono">AI_CONFIG_ENCRYPTION_KEY</code>，不在页面中保存。
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" :disabled="loading" @click="save">保存</NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
