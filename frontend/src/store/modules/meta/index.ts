import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { SetupStoreId } from '@/enum'
import { fetchProjects, fetchTags, fetchUserOptions } from '@/service/api'
import type { Project, Tag, UserBrief } from '@/typings/api'

/**
 * 项目 / 标签 / 成员三张字典表。
 *
 * 几乎每个页面都要用它们做下拉选项，放这里统一加载和缓存，
 * 避免各页面各请求一次、各自维护加载状态。
 */
export const useMetaStore = defineStore(SetupStoreId.Meta, () => {
  const projects = ref<Project[]>([])
  const tags = ref<Tag[]>([])
  const users = ref<UserBrief[]>([])
  const loaded = ref(false)
  const loading = ref(false)

  const projectOptions = computed(() => projects.value.map((item) => ({ label: item.name, value: item.id })))
  const userOptions = computed(() => users.value.map((item) => ({ label: item.display_name, value: item.id })))
  const tagOptions = computed(() => tags.value.map((item) => ({ label: item.name, value: item.id })))
  const projectNameMap = computed(() => new Map(projects.value.map((item) => [item.id, item.name])))
  const tagMap = computed(() => new Map(tags.value.map((item) => [item.id, item])))

  async function load(force = false) {
    if (loaded.value && !force) return
    loading.value = true
    try {
      const [projectList, tagList, userList] = await Promise.all([fetchProjects(), fetchTags(), fetchUserOptions()])
      projects.value = projectList
      tags.value = tagList
      users.value = userList
      loaded.value = true
    } finally {
      loading.value = false
    }
  }

  function resetStore() {
    projects.value = []
    tags.value = []
    users.value = []
    loaded.value = false
  }

  return {
    projects,
    tags,
    users,
    loaded,
    loading,
    projectOptions,
    userOptions,
    tagOptions,
    projectNameMap,
    tagMap,
    load,
    resetStore,
  }
})
