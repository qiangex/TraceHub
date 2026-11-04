<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import {
  createAiProvider,
  fetchAiProviderModels,
  setAiProviderDefault,
  setAiProviderFallback,
  updateAiProvider
} from '@/service/api';

defineOptions({
  name: 'ProviderFormDialog'
});

const props = defineProps<{
  provider?: Api.Ai.Provider | null;
  allowPullModels?: boolean;
}>();
const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const submitting = ref(false);
const pullingModels = ref(false);
const settingRole = ref<'default' | 'fallback' | null>(null);
const clearApiKey = ref(false);
const savedProvider = ref<Api.Ai.Provider | null>(null);
const availableModels = ref<string[]>([]);
const form = reactive({
  name: '',
  provider_type: 'external' as Api.Ai.Provider['provider_type'],
  base_url: '',
  api_key: '',
  current_model: '',
  timeout_seconds: 60,
  max_tokens: 2048,
  is_active: true
});

const currentProvider = computed(() => savedProvider.value ?? props.provider ?? null);
const isEdit = computed(() => Boolean(currentProvider.value));
const roleLabel = computed(() => {
  if (currentProvider.value?.role === 'default') return '默认模型';
  if (currentProvider.value?.role === 'fallback') return '备用模型';
  return '未分配';
});
const canPullModels = computed(
  () => Boolean(props.allowPullModels && form.name.trim() && form.base_url.trim())
);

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

const modelOptions = computed(() => availableModels.value.map(model => ({ label: model, value: model })));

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
  settingRole.value = null;
  savedProvider.value = props.provider ?? null;
  availableModels.value = [...(props.provider?.available_models ?? [])];
  Object.assign(form, {
    name: props.provider?.name ?? '',
    provider_type: props.provider?.provider_type ?? 'external',
    base_url: props.provider?.base_url ?? 'http://127.0.0.1:11434/v1',
    api_key: '',
    current_model: props.provider?.current_model ?? '',
    timeout_seconds: props.provider?.timeout_seconds ?? 60,
    max_tokens: props.provider?.max_tokens ?? 2048,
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

function connectionPayload(): Api.Ai.ProviderPayload | null {
  const name = form.name.trim();
  if (!name) {
    window.$message?.warning('请填写配置名称');
    return null;
  }
  if (!form.base_url.trim()) {
    window.$message?.warning('请填写 Base URL');
    return null;
  }

  const payload: Api.Ai.ProviderPayload = {
    name,
    provider_type: form.provider_type,
    base_url: form.base_url.trim(),
    current_model: form.current_model.trim() || null,
    timeout_seconds: form.timeout_seconds,
    max_tokens: form.max_tokens,
    is_active: form.is_active
  };
  if (clearApiKey.value) {
    payload.clear_api_key = true;
  } else if (form.api_key.trim()) {
    payload.api_key = form.api_key.trim();
  }
  return payload;
}

async function persist() {
  const payload = connectionPayload();
  if (!payload) return null;

  submitting.value = true;
  try {
    const { data, error } = currentProvider.value
      ? await updateAiProvider(currentProvider.value.id, payload)
      : await createAiProvider(payload);
    if (error || !data) return null;

    savedProvider.value = data;
    availableModels.value = [...data.available_models];
    return data;
  } finally {
    submitting.value = false;
  }
}

async function save() {
  const wasEdit = isEdit.value;
  const provider = await persist();
  if (!provider) return;

  window.$message?.success(wasEdit ? '已保存' : '已创建');
  emit('saved');
  visible.value = false;
}

async function pullModels() {
  if (!canPullModels.value || pullingModels.value) return;

  const provider = await persist();
  if (!provider) return;
  emit('saved');

  pullingModels.value = true;
  try {
    const { data, error } = await fetchAiProviderModels(provider.id);
    if (error || !data) return;

    availableModels.value = data.models;
    if (!form.current_model.trim() && data.current_model) {
      form.current_model = data.current_model;
    }
    window.$message?.success(`已拉取 ${data.models.length} 个模型`);
  } finally {
    pullingModels.value = false;
  }
}

function confirmRoleChange(role: 'default' | 'fallback') {
  const provider = currentProvider.value;
  if (!provider || provider.role === role || settingRole.value) return;
  const label = role === 'default' ? '默认模型' : '备用模型';

  window.$dialog?.warning({
    title: `设为${label}`,
    content: `确认把「${form.name.trim() || provider.name}」设为${label}？同一角色只会保留这一个配置。`,
    positiveText: '确认设置',
    negativeText: '取消',
    onPositiveClick: async () => {
      settingRole.value = role;
      try {
        const saved = await persist();
        if (!saved) return;
        emit('saved');

        const { data, error } =
          role === 'default'
            ? await setAiProviderDefault(saved.id)
            : await setAiProviderFallback(saved.id);
        if (error || !data) return;

        savedProvider.value = data;
        emit('saved');
        window.$message?.success(`已设为${label}`);
      } finally {
        settingRole.value = null;
      }
    }
  });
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

      <NFormItem label="API Key">
        <NInput
          v-model:value="form.api_key"
          type="password"
          show-password-on="click"
          :disabled="clearApiKey"
          :placeholder="apiKeyPlaceholder"
        />
      </NFormItem>

      <div class="grid gap-x-16px md:grid-cols-2">
        <NFormItem label="超时秒数">
          <NInputNumber v-model:value="form.timeout_seconds" :min="1" :max="300" class="w-full" />
        </NFormItem>
        <NFormItem label="最大输出 Token">
          <NInputNumber v-model:value="form.max_tokens" :min="1" :max="32768" class="w-full" />
          <template #feedback>
            <span class="text-11px text-muted">限制单次回复长度；文档导入等长文本场景可能临时覆盖。</span>
          </template>
        </NFormItem>
      </div>
      <div v-if="isEdit && provider?.has_api_key" class="mb-16px -mt-4px">
        <NCheckbox v-model:checked="clearApiKey" @update:checked="toggleClearApiKey">
          清除已保存的 API Key
        </NCheckbox>
      </div>

      <NFormItem label="当前模型">
        <div class="flex w-full items-center gap-8px max-sm:flex-col max-sm:items-stretch">
          <NAutoComplete
            v-model:value="form.current_model"
            :options="modelOptions"
            clearable
            class="min-w-0 flex-1"
            placeholder="可手填，或填写配置后拉取模型"
          />
          <NButton
            v-if="allowPullModels"
            type="primary"
            secondary
            :loading="pullingModels"
            :disabled="!canPullModels || submitting"
            @click="pullModels"
          >
            <template #icon><SvgIcon icon="mdi:cloud-download-outline" /></template>
            拉取模型
          </NButton>
        </div>
        <template #feedback>
          <span v-if="allowPullModels" class="text-11px text-muted">拉取前会先保存当前配置。</span>
        </template>
      </NFormItem>

      <NFormItem label="状态">
        <div class="flex items-center gap-10px">
          <NSwitch v-model:value="form.is_active" />
          <span class="text-13px text-muted">{{ form.is_active ? '允许业务调用' : '暂停业务调用' }}</span>
        </div>
      </NFormItem>

      <NFormItem v-if="isEdit" label="模型角色">
        <div class="flex w-full flex-wrap items-center gap-8px">
          <NTag
            size="small"
            :bordered="false"
            :type="
              currentProvider?.role === 'default'
                ? 'success'
                : currentProvider?.role === 'fallback'
                  ? 'warning'
                  : 'default'
            "
          >
            {{ roleLabel }}
          </NTag>
          <NButton
            size="small"
            type="primary"
            secondary
            :loading="settingRole === 'default'"
            :disabled="currentProvider?.role === 'default' || Boolean(settingRole) || pullingModels"
            @click="confirmRoleChange('default')"
          >
            <template #icon><SvgIcon icon="mdi:star-outline" /></template>
            设为默认
          </NButton>
          <NButton
            size="small"
            type="primary"
            secondary
            :loading="settingRole === 'fallback'"
            :disabled="currentProvider?.role === 'fallback' || Boolean(settingRole) || pullingModels"
            @click="confirmRoleChange('fallback')"
          >
            <template #icon><SvgIcon icon="mdi:shield-sync-outline" /></template>
            设为备用
          </NButton>
        </div>
        <template #feedback>
          <span class="text-11px text-muted">设置前会先保存当前配置，默认与备用模型全局各保留一个。</span>
        </template>
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="pullingModels || Boolean(settingRole)" @click="visible = false">取消</NButton>
        <NButton
          type="primary"
          :loading="submitting"
          :disabled="pullingModels || Boolean(settingRole)"
          @click="submit"
        >
          保存
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
