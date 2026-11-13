<script setup lang="ts">
defineOptions({
  name: 'OpsUnitsTableToolbar'
});

withDefaults(
  defineProps<{
    selectedCount?: number;
  }>(),
  {
    selectedCount: 0
  }
);

const columns = defineModel<NaiveUI.TableColumnCheck[]>('columns', { required: true });
const density = defineModel<'small' | 'medium' | 'large'>('density', { default: 'small' });

const densityOptions = [
  { label: '紧凑', key: 'small' },
  { label: '标准', key: 'medium' },
  { label: '宽松', key: 'large' }
];

function selectDensity(key: string | number) {
  density.value = key as 'small' | 'medium' | 'large';
}
</script>

<template>
  <div class="ops-table-toolbar">
    <div class="flex min-w-0 flex-wrap items-center gap-8px">
      <span v-if="selectedCount" class="ops-table-toolbar__selected">已选 {{ selectedCount }} 项</span>
      <slot />
    </div>

    <div class="ml-auto flex flex-wrap items-center gap-6px">
      <slot name="actions" />
      <NDropdown trigger="click" :options="densityOptions" @select="selectDensity">
        <NButton size="small" quaternary title="表格密度">
          <template #icon><SvgIcon icon="mdi:format-line-spacing" /></template>
        </NButton>
      </NDropdown>
      <TableColumnSetting v-model:columns="columns" />
    </div>
  </div>
</template>
