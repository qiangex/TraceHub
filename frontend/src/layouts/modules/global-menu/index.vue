<script setup lang="ts">
import type { MenuOption } from 'naive-ui'
import { NIcon, NMenu } from 'naive-ui'
import { computed, h, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useRouteStore, type MenuItem } from '@/store/modules/route'

import { MENU_ICONS } from './icon-map'

defineProps<{ collapsed?: boolean }>()

const route = useRoute()
const router = useRouter()
const routeStore = useRouteStore()

const expandedKeys = ref<string[]>([])

const activeKey = computed(() => route.meta.activeMenu ?? route.path)

const menuOptions = computed<MenuOption[]>(() => routeStore.menus.map(toOption))

function renderIcon(name?: string) {
  const icon = name ? MENU_ICONS[name] : null
  return icon ? () => h(NIcon, null, { default: () => h(icon) }) : undefined
}

function toOption(item: MenuItem): MenuOption {
  return {
    key: item.key,
    label: item.title,
    icon: renderIcon(item.icon),
    children: item.children?.map(toOption),
  }
}

/** 找到包含目标菜单的分组，用来决定默认展开哪一组。 */
function findGroupKey(items: MenuItem[], target: string): string | null {
  for (const item of items) {
    if (!item.children?.length) continue
    if (item.children.some((child) => child.key === target)) return item.key
    const nested = findGroupKey(item.children, target)
    if (nested) return item.key
  }
  return null
}

watch(
  activeKey,
  (key) => {
    const groupKey = findGroupKey(routeStore.menus, key)
    if (groupKey && !expandedKeys.value.includes(groupKey)) {
      expandedKeys.value = [...expandedKeys.value, groupKey]
    }
  },
  { immediate: true },
)

function handleSelect(key: string) {
  if (key.startsWith('/') && key !== route.path) {
    router.push(key)
  }
}
</script>

<template>
  <NMenu
    v-model:expanded-keys="expandedKeys"
    :value="activeKey"
    :options="menuOptions"
    :collapsed="collapsed"
    :collapsed-width="64"
    :collapsed-icon-size="18"
    :indent="18"
    :root-indent="14"
    :icon-size="16"
    @update:value="handleSelect"
  />
</template>
