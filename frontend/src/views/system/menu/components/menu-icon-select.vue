<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useWindowSize } from '@vueuse/core';
import SvgIcon from '@/components/common/svg-icon.vue';
import { OFFLINE_ICON_NAME_PATTERN, isIconAvailable } from '@/constants/offline-icons';

defineOptions({
  name: 'MenuIconSelect'
});

const model = defineModel<string>({ default: '' });

interface IconOption {
  value: string;
  label: string;
}

const iconOptions: IconOption[] = [
  { value: 'mdi:timeline-clock-outline', label: '今日行动' },
  { value: 'mdi:archive-arrow-down-outline', label: '记录管理' },
  { value: 'mdi:briefcase-variant-outline', label: '项目管理' },
  { value: 'mdi:notebook-edit-outline', label: '记录台账' },
  { value: 'mdi:file-search-outline', label: '智能检索' },
  { value: 'mdi:view-column-outline', label: '记录看板' },
  { value: 'mdi:chart-box-outline', label: '报表中心' },
  { value: 'mdi:calendar-week-outline', label: '周报汇总' },
  { value: 'mdi:clock-edit-outline', label: '工时统计' },
  { value: 'mdi:application-cog-outline', label: '系统管理' },
  { value: 'mdi:sitemap-outline', label: '组织架构' },
  { value: 'mdi:account-multiple-outline', label: '用户管理' },
  { value: 'mdi:shield-account-outline', label: '角色权限' },
  { value: 'mdi:file-tree-outline', label: '菜单权限' },
  { value: 'mdi:tag-outline', label: '标签管理' },
  { value: 'mdi:head-cog-outline', label: 'AI 能力' },
  { value: 'mdi:chart-timeline-variant', label: '调用记录' },
  { value: 'mdi:home-outline', label: '首页' },
  { value: 'mdi:view-dashboard-outline', label: '工作台' },
  { value: 'mdi:folder-outline', label: '目录' },
  { value: 'mdi:folder-cog-outline', label: '配置目录' },
  { value: 'mdi:file-document-outline', label: '文档' },
  { value: 'mdi:file-tree', label: '文件树' },
  { value: 'mdi:table-large', label: '数据表格' },
  { value: 'mdi:chart-line', label: '趋势分析' },
  { value: 'mdi:chart-donut', label: '统计分析' },
  { value: 'mdi:calendar-month-outline', label: '日历' },
  { value: 'mdi:clock-outline', label: '时间' },
  { value: 'mdi:bell-outline', label: '通知' },
  { value: 'mdi:database-outline', label: '数据' },
  { value: 'mdi:cog-outline', label: '设置' },
  { value: 'mdi:tune-variant', label: '参数配置' },
  { value: 'mdi:filter-variant', label: '筛选' },
  { value: 'mdi:magnify', label: '搜索' },
  { value: 'mdi:plus-box-outline', label: '新增' },
  { value: 'mdi:pencil-outline', label: '编辑' },
  { value: 'mdi:trash-can-outline', label: '删除' },
  { value: 'mdi:download-outline', label: '导出' },
  { value: 'mdi:upload-outline', label: '上传' },
  { value: 'mdi:link-variant', label: '链接' },
  { value: 'mdi:web', label: '页面' },
  { value: 'mdi:account-circle-outline', label: '个人中心' },
  { value: 'mdi:lock-outline', label: '安全' },
  { value: 'mdi:information-outline', label: '信息' },
  { value: 'mdi:help-circle-outline', label: '帮助' }
];

const open = ref(false);
const keyword = ref('');
const customIcon = ref('');
const { width: viewportWidth } = useWindowSize();
const popoverWidth = computed(() => Math.max(240, Math.min(440, viewportWidth.value - 48)));
const modelAvailable = computed(() => !model.value || isIconAvailable(model.value));
const customIconHint = computed(() => {
  const icon = customIcon.value.trim();
  if (!icon) return '';
  if (!OFFLINE_ICON_NAME_PATTERN.test(icon)) return '图标格式应为 prefix:name';
  if (!isIconAvailable(icon)) return '该图标不在当前图标源中，请重新选择';
  return '';
});
const filteredIcons = computed(() => {
  const query = keyword.value.trim().toLowerCase();
  if (!query) return iconOptions;
  return iconOptions.filter(icon => icon.label.toLowerCase().includes(query) || icon.value.includes(query));
});

watch(open, value => {
  if (!value) return;
  keyword.value = '';
  customIcon.value = model.value?.includes(':') ? model.value : '';
});

function selectIcon(icon: string) {
  model.value = icon;
  open.value = false;
}

function clearIcon() {
  model.value = '';
}

function applyCustomIcon() {
  const icon = customIcon.value.trim();
  if (!icon) return;

  if (customIconHint.value) {
    window.$message?.warning(customIconHint.value);
    return;
  }

  selectIcon(icon);
}
</script>

<template>
  <NPopover v-model:show="open" trigger="click" placement="bottom-start" :width="popoverWidth">
    <template #trigger>
      <NInput :value="model" readonly placeholder="点击选择图标">
        <template #prefix>
          <SvgIcon v-if="model && modelAvailable" :icon="model" class="text-16px text-primary" />
          <SvgIcon v-else-if="model" icon="mdi:help-circle-outline" class="text-16px text-muted" />
          <SvgIcon v-else icon="mdi:image-outline" class="text-16px text-muted" />
        </template>
        <template #suffix>
          <button
            v-if="model"
            type="button"
            class="h-18px w-18px cursor-pointer border-0 bg-transparent p-0 text-muted hover:text-ink"
            title="清除图标"
            aria-label="清除图标"
            @click.stop="clearIcon"
          >
            <SvgIcon icon="mdi:close-circle-outline" />
          </button>
          <SvgIcon v-else icon="mdi:chevron-down" class="text-muted" />
        </template>
      </NInput>
    </template>

    <div class="flex flex-col gap-10px">
      <NInput v-model:value="keyword" size="small" clearable placeholder="搜索业务图标" />
      <div class="max-h-300px overflow-auto">
        <div class="grid grid-cols-5 gap-6px sm:grid-cols-8">
          <button
            v-for="icon in filteredIcons"
            :key="icon.value"
            type="button"
            class="flex h-42px cursor-pointer flex-col items-center justify-center gap-2px border border-line bg-panel rd-8px px-2px text-muted transition hover:border-primary hover:bg-primary-soft hover:text-primary"
            :class="{ 'border-primary bg-primary-soft text-primary': model === icon.value }"
            :title="`${icon.label}（${icon.value}）`"
            @click="selectIcon(icon.value)"
          >
            <SvgIcon :icon="icon.value" class="text-18px" />
            <span class="w-full truncate text-center text-10px">{{ icon.label }}</span>
          </button>
        </div>
        <p v-if="!filteredIcons.length" class="m-0 py-16px text-center text-12px text-muted">
          没有匹配的图标
        </p>
      </div>
      <div class="border-t border-line pt-10px">
        <p class="mb-6px mt-0 text-12px font-500 text-ink">自定义 Iconify 图标</p>
        <div class="flex items-center gap-8px">
          <NInput
            v-model:value="customIcon"
            size="small"
            clearable
            placeholder="例如：mdi:account-circle-outline"
            @keyup.enter="applyCustomIcon"
          />
          <NButton
            size="small"
            type="primary"
            secondary
            :disabled="!customIcon.trim() || Boolean(customIconHint)"
            @click="applyCustomIcon"
          >
            使用
          </NButton>
        </div>
        <p v-if="customIconHint" class="mb-0 mt-6px text-12px text-danger">{{ customIconHint }}</p>
      </div>
    </div>
  </NPopover>
</template>
