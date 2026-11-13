import { computed, ref } from 'vue';
import { defineStore } from 'pinia';
import { fetchBusinessDeptOptions, fetchProjects, fetchTags, fetchUserOptions } from '@/service/api';
import { SetupStoreId } from '@/enum';
import { BUSINESS_MENU_KEYS } from '@/constants/menu-access';
import { useAuthStore } from '../auth';

const TAG_MENUS = [...BUSINESS_MENU_KEYS, 'sys_tag'];
const DEPT_MENUS = [...BUSINESS_MENU_KEYS, 'ops_units'];
const USER_MENUS = [...BUSINESS_MENU_KEYS, 'ops_units', 'sys_dept', 'sys_user'];

/**
 * 项目 / 标签 / 成员三张字典表。
 *
 * 几乎每个页面都要用它们做下拉选项，放这里统一加载和缓存，
 * 避免各页面各请求一次、各自维护加载状态。
 */
export const useMetaStore = defineStore(SetupStoreId.Meta, () => {
  const authStore = useAuthStore();
  const projects = ref<Api.Project.ListItem[]>([]);
  const depts = ref<Api.Dept.Brief[]>([]);
  const tags = ref<Api.Tag.ListItem[]>([]);
  const users = ref<Api.User.Brief[]>([]);
  const loaded = ref(false);
  const loadedFor = ref('');
  const loading = ref(false);

  const projectOptions = computed(() => projects.value.map(item => ({ label: item.name, value: item.id })));
  const userOptions = computed(() => users.value.map(item => ({ label: item.display_name, value: item.id })));
  const tagOptions = computed(() => tags.value.map(item => ({ label: item.name, value: item.id })));

  async function load(force = false) {
    const accessKey = `${authStore.userInfo.userId}:${authStore.userInfo.menuRouteKeys.join(',')}`;
    if (loaded.value && loadedFor.value === accessKey && !force) return;

    loading.value = true;
    try {
      const canAccess = (menuKeys: string[]) =>
        menuKeys.some(menuKey => authStore.userInfo.menuRouteKeys.includes(menuKey));
      const [projectList, deptList, tagList, userList] = await Promise.all([
        canAccess(BUSINESS_MENU_KEYS) ? fetchProjects() : null,
        canAccess(DEPT_MENUS) ? fetchBusinessDeptOptions() : null,
        canAccess(TAG_MENUS) ? fetchTags() : null,
        canAccess(USER_MENUS) ? fetchUserOptions() : null
      ]);

      projects.value = projectList?.data ?? [];
      depts.value = deptList?.data ?? [];
      tags.value = tagList?.data ?? [];
      users.value = userList?.data ?? [];
      loadedFor.value = accessKey;
      loaded.value = true;
    } finally {
      loading.value = false;
    }
  }

  function resetStore() {
    projects.value = [];
    depts.value = [];
    tags.value = [];
    users.value = [];
    loaded.value = false;
    loadedFor.value = '';
  }

  return {
    projects,
    depts,
    tags,
    users,
    loaded,
    loading,
    projectOptions,
    userOptions,
    tagOptions,
    load,
    resetStore
  };
});
