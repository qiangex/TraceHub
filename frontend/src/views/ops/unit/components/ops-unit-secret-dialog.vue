<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue';
import { revealOpsDatabaseSecret, revealOpsServerSecret } from '@/service/api';
import { copyText } from '@/utils/common';

defineOptions({
  name: 'OpsUnitSecretDialog'
});

/** 密码明文只存在于当前弹窗内存，关闭或超时后立即清空。 */
const props = defineProps<{
  kind: 'server' | 'database';
  targetId?: number | null;
  title: string;
}>();
const visible = defineModel<boolean>('visible', { required: true });

const loading = ref(false);
const secret = ref('');
const username = ref('');
const remaining = ref(60);
let hideTimer: ReturnType<typeof setInterval> | null = null;

watch(visible, open => {
  if (open && props.targetId) {
    void load();
    return;
  }
  clearSecret();
});

async function load() {
  if (!props.targetId) return;

  loading.value = true;
  secret.value = '';
  try {
    const { data, error } =
      props.kind === 'server'
        ? await revealOpsServerSecret(props.targetId)
        : await revealOpsDatabaseSecret(props.targetId);
    if (error || !data) return;

    secret.value = data.secret;
    username.value = data.username ?? '';
    startHideCountdown();
  } finally {
    loading.value = false;
  }
}

function startHideCountdown() {
  stopHideTimer();
  remaining.value = 60;
  hideTimer = setInterval(() => {
    remaining.value -= 1;
    if (remaining.value <= 0) {
      clearSecret();
      window.$message?.info('密码已自动隐藏');
    }
  }, 1000);
}

function stopHideTimer() {
  if (hideTimer) clearInterval(hideTimer);
  hideTimer = null;
}

function clearSecret() {
  stopHideTimer();
  secret.value = '';
  username.value = '';
}

async function copySecret() {
  if (!secret.value) return;
  const copied = await copyText(secret.value);
  if (copied) {
    window.$message?.success('密码已复制');
  } else {
    window.$message?.error('复制失败，请手动选择');
  }
}

onBeforeUnmount(clearSecret);
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :title="props.title"
    style="width: min(460px, calc(100vw - 32px))"
    @after-leave="clearSecret"
  >
    <div class="flex flex-col gap-12px">
      <NAlert type="warning" :bordered="false">
        查看明文会写入变更审计。密码不进入链接、缓存或导出文件，并将于
        <strong>{{ remaining }}</strong> 秒后自动隐藏。
      </NAlert>
      <NForm label-placement="left" label-width="66">
        <NFormItem label="登录账号">
          <NInput :value="username || '-'" readonly />
        </NFormItem>
        <NFormItem label="密码">
          <NInput
            :value="secret"
            type="password"
            show-password-on="click"
            readonly
            placeholder="正在读取..."
          />
        </NFormItem>
      </NForm>
      <div class="flex justify-end gap-8px">
        <NButton size="small" :loading="loading" @click="load">重新读取</NButton>
        <NButton size="small" type="primary" :disabled="!secret" @click="copySecret">
          <template #icon><SvgIcon icon="mdi:content-copy" /></template>
          复制密码
        </NButton>
      </div>
    </div>
  </NModal>
</template>
