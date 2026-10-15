import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { SetupStoreId } from '@/enum'
import { fetchLogin, fetchUserInfo } from '@/service/api'
import type { LoginPayload, User, UserRole } from '@/typings/api'
import { localStg } from '@/utils/storage'

import { useAppStore } from '../app'
import { useMetaStore } from '../meta'
import { useTabStore } from '../tab'

/** 登录态：token + 当前用户 + 由角色推导出的权限。 */
export const useAuthStore = defineStore(SetupStoreId.Auth, () => {
  const token = ref(localStg.get('token') ?? '')
  const userInfo = ref<User | null>(null)
  const loginLoading = ref(false)

  const isLogin = computed(() => Boolean(token.value))
  const role = computed<UserRole | null>(() => userInfo.value?.role ?? null)
  const isAdmin = computed(() => role.value === 'admin')
  /** 只读角色不能写：按钮显隐和接口拦截都看它 */
  const canWrite = computed(() => Boolean(userInfo.value) && role.value !== 'viewer')

  async function login(payload: LoginPayload) {
    loginLoading.value = true
    try {
      const data = await fetchLogin(payload)
      token.value = data.access_token
      localStg.set('token', data.access_token)
      userInfo.value = data.user
      return data.user
    } finally {
      loginLoading.value = false
    }
  }

  /** 刷新页面后取回用户信息；token 失效时清干净登录态。 */
  async function loadUserInfo() {
    if (!token.value) return null
    try {
      userInfo.value = await fetchUserInfo()
      return userInfo.value
    } catch {
      resetStore()
      return null
    }
  }

  function resetStore() {
    token.value = ''
    userInfo.value = null
    localStg.remove('token')
    useAppStore().resetStore()
    useMetaStore().resetStore()
    useTabStore().resetStore()
  }

  return { token, userInfo, loginLoading, isLogin, role, isAdmin, canWrite, login, loadUserInfo, resetStore }
})
