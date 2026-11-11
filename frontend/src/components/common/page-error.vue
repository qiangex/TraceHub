<script setup lang="ts">
import { computed } from 'vue';

defineOptions({
  name: 'PageError'
});

interface Props {
  title?: string;
  message?: string;
  retryText?: string;
  retryVisible?: boolean;
  tone?: 'danger' | 'warning' | 'info';
}

const props = withDefaults(defineProps<Props>(), {
  title: '页面加载失败',
  message: '请稍后重试，或刷新页面。',
  retryText: '重试',
  retryVisible: true,
  tone: 'danger'
});

const emit = defineEmits<{ retry: [] }>();
const slots = defineSlots<{ default?: () => any }>();

const toneMeta = computed(() => {
  if (props.tone === 'warning') {
    return { icon: 'mdi:alert-outline', className: 'bg-warn-soft text-warn' };
  }

  if (props.tone === 'info') {
    return { icon: 'mdi:information-outline', className: 'bg-primary-soft text-primary' };
  }

  return { icon: 'mdi:cloud-alert-outline', className: 'bg-danger-soft text-danger' };
});
</script>

<template>
  <section class="card flex min-h-220px flex-col items-center justify-center gap-12px px-20px py-36px text-center">
    <span class="grid h-44px w-44px flex-none place-items-center rd-full text-22px" :class="toneMeta.className">
      <SvgIcon :icon="toneMeta.icon" />
    </span>

    <div class="max-w-460px">
      <h3 class="m-0 text-14px font-600 text-ink">{{ title }}</h3>
      <p class="m-0 mt-6px text-12px leading-relaxed text-muted">{{ message }}</p>
    </div>

    <div v-if="retryVisible || slots.default" class="flex flex-wrap items-center justify-center gap-8px">
      <NButton v-if="retryVisible" size="small" type="primary" @click="emit('retry')">
        {{ retryText }}
      </NButton>
      <slot />
    </div>
  </section>
</template>

<style scoped></style>
