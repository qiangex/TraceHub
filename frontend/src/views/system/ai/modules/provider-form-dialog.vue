<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { createAiProvider, updateAiProvider } from '@/service/api';

defineOptions({
  name: 'ProviderFormDialog'
});

const props = defineProps<{ provider?: Api.Ai.Provider | null }>();
const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const submitting = ref(false);
const clearApiKey = ref(false);
const form = reactive({
  name: '',
  provider_type: 'external' as Api.Ai.Provider['provider_type'],
  base_url: '',
  api_key: '',
  current_model: '',
  timeout_seconds: 60,
  is_active: true
});

const isEdit = computed(() => Boolean(props.provider));

const typeOptions = [
  { label: '外部模型', value: 'external' },
  { label: '本地模型', value: 'local' },
  { label: 'Magpie', value: 'magpie' }
];

const templates = [
  { label: 'Ollama', value: 'http://127.0.0.1:11434/v1' },
  { label: 'vLLM', value: 'http://127.0.0.1:8000/v1' },
  { label: 'Magpie', value: 'http://127.0.0.1:3425/v1' }
];

const modelOptions = computed(() =>
  (props.provider?.available_models ?? []).map(model => ({ label: model, value: model }))
);

const apiKeyPlaceholder = computed(() => {
  if (clearApiKey.value) return '保存后将清除已存储的 API Key';
  if (isEdit.value && props.provider?.has_api_key) {
    return `已保存 ${props.provider.api_key_masked}，留空不修改`;
  }
  return '本地模型可留空';
});

watch(visible, open => {
  if (!open) return;
  clearApiKey.value = false;
  Object.assign(form, {
    name: props.provider?.name ?? '',
    provider_type: props.provider?.provider_type ?? 'external',
    base_url: props.provider?.base_url ?? 'http://127.0.0.1:11434/v1',
    api_key: '',
    current_model: props.provider?.current_model ?? '',
    timeout_seconds: props.provider?.timeout_seconds ?? 60,
    is_active: props.provider?.is_active ?? true
  });
});

function toggleClearApiKey(checked: boolean) {
  if (checked) form.api_key = '';
}

function applyTemplate(value: string) {
  if (form.base_url.trim()) return;
  form.base_url = value;
}

async function save() {
  const name = form.name.trim();
  if (!name) {
    window.$message?.warning('请填写配置名称');
    return;
  }
  if (!form.base_url.trim()) {
    window.$message?.warning('请填写 Base URL');
    return;
  }

  submitting.value = true;
  try {
    const payload: Api.Ai.ProviderPayload = {
      name,
      provider_type: form.provider_type,
      base_url: form.base_url.trim(),
      current_model: form.current_model.trim() || null,
      timeout_seconds: form.timeout_seconds,
      is_active: form.is_active
    };
    if (clearApiKey.value) {
      payload.clear_api_key = true;
    } else if (form.api_key.trim()) {
      payload.api_key = form.api_key.trim();
    }

    const { error } = props.provider
      ? await updateAiProvider(props.provider.id, payload)
      : await createAiProvider(payload);
    if (error) return;

    window.$message?.success(props.provider ? '已保存' : '已创建');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (!form.name.trim() || !form.base_url.trim()) {
    void save();
    return;
  }
  if (!isEdit.value) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存模型配置「${form.name.trim()}」的修改？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: save
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :title="isEdit ? '编辑模型配置' : '新增模型配置'"
    style="width: min(620px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="top">
      <div class="grid gap-x-16px md:grid-cols-2">
        <NFormItem label="配置名称" required>
          <NInput v-model:value="form.name" maxlength="128" placeholder="例如：本地 Ollama" />
        </NFormItem>
        <NFormItem label="服务类型">
          <NSelect v-model:value="form.provider_type" :options="typeOptions" />
        </NFormItem>
      </div>

      <NFormItem label="Base URL" required>
        <NInput v-model:value="form.base_url" maxlength="512" placeholder="http://127.0.0.1:11434/v1" />
        <template #feedback>
          <div class="flex flex-wrap items-center gap-6px pt-2px">
            <button
              v-for="template in templates"
              :key="template.label"
              type="button"
              class="cursor-pointer rd-4px bg-sunken px-6px py-2px text-11px text-muted hover:text-primary"
              @click="applyTemplate(template.value)"
            >
              {{ template.label }}
            </button>
          </div>
        </template>
      </NFormItem>

      <div class="grid gap-x-16px md:grid-cols-2">
        <NFormItem label="API Key">
          <div class="w-full">
            <NInput
              v-model:value="form.api_key"
              type="password"
              show-password-on="click"
              :disabled="clearApiKey"
              :placeholder="apiKeyPlaceholder"
            />
            <NCheckbox
              v-if="isEdit && provider?.has_api_key"
              v-model:checked="clearApiKey"
              class="mt-6px"
              @update:checked="toggleClearApiKey"
            >
              清除已保存的 API Key
            </NCheckbox>
          </div>
        </NFormItem>
        <NFormItem label="超时秒数">
          <NInputNumber v-model:value="form.timeout_seconds" :min="1" :max="300" class="w-full" />
        </NFormItem>
      </div>

      <NFormItem label="当前模型">
        <NAutoComplete
          v-model:value="form.current_model"
          :options="modelOptions"
          clearable
          placeholder="可手填，或保存后拉取模型"
        />
      </NFormItem>

      <NFormItem label="状态">
        <div class="flex items-center gap-10px">
          <NSwitch v-model:value="form.is_active" />
          <span class="text-13px text-muted">{{ form.is_active ? '允许业务调用' : '暂停业务调用' }}</span>
        </div>
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
