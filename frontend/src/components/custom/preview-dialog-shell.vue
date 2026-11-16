<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { CSSProperties } from 'vue';

defineOptions({ name: 'PreviewDialogShell' });

const props = withDefaults(
  defineProps<{
    title?: string;
    sizeText?: string;
    tall?: boolean;
    maximizable?: boolean;
  }>(),
  {
    title: '',
    sizeText: '',
    tall: false,
    maximizable: true
  }
);

const visible = defineModel<boolean>('visible', { required: true });

const emit = defineEmits<{ closed: [] }>();

const maximized = ref(false);

const dialogStyle = computed(() => {
  if (maximized.value) {
    return { width: 'calc(100vw - 16px)', height: 'calc(100dvh - 16px)', maxHeight: 'none' };
  }
  if (props.tall) {
    return {
      width: 'min(1180px, calc(100vw - 40px))',
      height: 'min(860px, calc(100dvh - 40px))',
      maxHeight: 'none'
    };
  }
  return { width: 'min(980px, calc(100vw - 40px))', maxHeight: 'calc(100dvh - 40px)' };
});

const contentStyle = computed<CSSProperties>(() =>
  props.tall || maximized.value
    ? {
        display: 'flex',
        height: '100%',
        flex: '1 1 auto',
        flexDirection: 'column',
        minHeight: 0,
        padding: '0 16px 16px'
      }
    : { minHeight: 0, padding: '0 16px 16px' }
);

watch(visible, open => {
  if (!open) maximized.value = false;
});
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :style="dialogStyle"
    :header-style="{ padding: '9px 44px 8px 16px' }"
    :content-style="contentStyle"
    content-scrollable
    @after-leave="emit('closed')"
  >
    <template #header>
      <slot name="header">
        <div class="preview-dialog__heading">
          <span class="preview-dialog__title" :title="props.title">{{ props.title }}</span>
          <div v-if="props.sizeText" class="preview-dialog__facts">
            <span class="preview-dialog__fact">{{ props.sizeText }}</span>
          </div>
        </div>
      </slot>
      <!-- 工具条挂在头部，滚动内容时不跟着走 -->
      <div v-if="$slots['header-meta']" class="preview-dialog__meta">
        <slot name="header-meta" />
      </div>
    </template>

    <template #header-extra>
      <div class="preview-dialog__actions">
        <slot name="header-extra" />
        <NButton
          v-if="props.maximizable"
          quaternary
          circle
          size="tiny"
          :title="maximized ? '恢复初始窗口' : '最大化预览窗口'"
          :aria-label="maximized ? '恢复初始窗口' : '最大化预览窗口'"
          @click="maximized = !maximized"
        >
          <template #icon>
            <icon-gridicons-fullscreen-exit v-if="maximized" />
            <icon-gridicons-fullscreen v-else />
          </template>
        </NButton>
      </div>
    </template>

    <div class="preview-dialog__body" :class="{ 'is-tall': props.tall || maximized }">
      <slot />
    </div>
  </NModal>
</template>

<style scoped>
.preview-dialog__heading {
  display: flex;
  min-width: 0;
  flex-direction: column;
  align-items: stretch;
  gap: 2px;
  overflow: hidden;
}

.preview-dialog__title {
  width: 100%;
  overflow: hidden;
  font-size: 15px;
  font-weight: 650;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-dialog__facts {
  display: flex;
  min-width: 0;
  align-items: baseline;
  gap: 4px 12px;
  overflow: hidden;
}

.preview-dialog__fact {
  min-width: 28px;
  flex: 0 1 auto;
  overflow: hidden;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-dialog__actions {
  display: flex;
  align-items: center;
  gap: 2px;
}

.preview-dialog__body {
  position: relative;
  display: flex;
  min-height: 180px;
  flex-direction: column;
  overflow: hidden;
}

.preview-dialog__body.is-tall {
  height: 100%;
  min-height: 0;
  flex: 1;
}

.preview-dialog__meta {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  color: var(--th-muted);
  font-size: 11px;
}
</style>
