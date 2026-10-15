<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import PageHeader from '@/components/common/page-header/index.vue'

import AiPanel from './modules/ai-panel.vue'
import TagPanel from './modules/tag-panel.vue'
import UserPanel from './modules/user-panel.vue'

defineOptions({ name: 'settings' })

/**
 * 系统设置。
 *
 * 三个子页面各自是侧边栏里的一个二级菜单，共用一个入口组件：
 * 具体看哪一屏由当前路由 name 决定，页面之间不再用 Tab 二次切换。
 */
type SectionKey = 'tags' | 'users' | 'ai'

const SECTIONS: Record<SectionKey, { title: string; subtitle: string }> = {
  tags: { title: '标签管理', subtitle: '给记录打标签，方便按主题检索' },
  users: { title: '成员管理', subtitle: '成员负责记录，管理员可以维护账号' },
  ai: { title: 'AI 能力', subtitle: '大模型接入状态与降级说明' },
}

const SECTION_BY_ROUTE: Record<string, SectionKey> = {
  'settings-tags': 'tags',
  'settings-users': 'users',
  'settings-ai': 'ai',
}

const route = useRoute()

const section = computed<SectionKey>(() => SECTION_BY_ROUTE[String(route.name)] ?? 'tags')
const sectionMeta = computed(() => SECTIONS[section.value])
</script>

<template>
  <div class="page">
    <PageHeader :title="sectionMeta.title" :subtitle="sectionMeta.subtitle" />

    <TagPanel v-if="section === 'tags'" />
    <UserPanel v-else-if="section === 'users'" />
    <AiPanel v-else />
  </div>
</template>
