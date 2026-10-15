<script setup lang="ts">
import { NButton, NDrawer, NDrawerContent, NSlider, NSwitch } from 'naive-ui'
import { Check } from 'lucide-vue-next'
import { computed } from 'vue'

import { useAppStore } from '@/store/modules/app'
import { useThemeStore } from '@/store/modules/theme'
import { THEME_COLOR_PRESETS } from '@/theme/settings'

/** 外观设置抽屉：只放真的会影响观感的三个开关，不做"主题市场"。 */
const appStore = useAppStore()
const themeStore = useThemeStore()

const settings = computed(() => themeStore.settings)
</script>

<template>
  <NDrawer v-model:show="appStore.themeDrawerVisible" :width="300" placement="right">
    <NDrawerContent title="外观设置" closable>
      <div class="flex flex-col gap-6">
        <section>
          <h3 class="mb-2.5 text-[13px] font-semibold text-ink">主色</h3>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="preset in THEME_COLOR_PRESETS"
              :key="preset.color"
              type="button"
              class="flex cursor-pointer items-center gap-1.5 rounded-[var(--radius-base)] border px-2.5 py-1.5 text-xs transition-colors"
              :class="settings.themeColor === preset.color ? 'border-accent text-accent' : 'border-line text-ink-soft'"
              @click="themeStore.setThemeColor(preset.color)"
            >
              <span class="size-3 rounded-full" :style="{ background: preset.color }" />
              {{ preset.label }}
              <Check v-if="settings.themeColor === preset.color" :size="12" />
            </button>
          </div>
        </section>

        <section>
          <h3 class="mb-2.5 text-[13px] font-semibold text-ink">圆角</h3>
          <NSlider
            :value="settings.themeRadius"
            :min="2"
            :max="16"
            :step="1"
            :format-tooltip="(value: number) => `${value}px`"
            @update:value="themeStore.setThemeRadius"
          />
        </section>

        <section class="flex items-center justify-between">
          <h3 class="m-0 text-[13px] font-semibold text-ink">多标签栏</h3>
          <NSwitch :value="settings.tabVisible" @update:value="themeStore.setTabVisible" />
        </section>

        <NButton size="small" @click="themeStore.resetStore">恢复默认</NButton>
      </div>
    </NDrawerContent>
  </NDrawer>
</template>
