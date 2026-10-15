<script setup lang="ts">
import { NButton, NForm, NFormItem, NInput } from 'naive-ui'
import { reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useLoading } from '@/hooks/common/use-loading'
import { useAuthStore } from '@/store/modules/auth'
import { message } from '@/utils/feedback'

defineOptions({ name: 'Login' })

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const { loading, withLoading } = useLoading()

const form = reactive({ username: '', password: '' })

async function submit() {
  if (!form.username || !form.password) {
    message()?.warning('请填写账号和密码')
    return
  }

  await withLoading(async () => {
    await authStore.login({ username: form.username, password: form.password })
    message()?.success('欢迎回来')

    const redirect = route.query.redirect
    router.push(typeof redirect === 'string' ? redirect : '/inbox')
  })
}
</script>

<template>
  <div
    class="grid min-h-screen place-items-center bg-paper"
    style="
      background-image:
        radial-gradient(circle at 12% 20%, rgb(37 99 235 / 18%), transparent 42%),
        radial-gradient(circle at 88% 78%, rgb(15 27 45 / 12%), transparent 46%);
    "
  >
    <div class="w-[380px] border border-line bg-panel px-[34px] pt-9 pb-[30px] shadow-2xl" style="border-radius: 16px">
      <div class="mb-6 text-center">
        <span class="inline-grid size-11 place-items-center rounded-xl bg-accent text-sm font-bold text-white">TH</span>
        <h1 class="mt-3 mb-1.5 text-xl font-semibold text-ink">TraceHub</h1>
        <p class="m-0 text-xs leading-relaxed text-muted">
          把各项目的需求和日常整改问题记到一个地方，随手能记、随时能查。
        </p>
      </div>

      <NForm :show-label="false" @submit.prevent="submit">
        <NFormItem>
          <NInput
            v-model:value="form.username"
            size="large"
            placeholder="账号"
            autocomplete="username"
            @keyup.enter="submit"
          />
        </NFormItem>
        <NFormItem>
          <NInput
            v-model:value="form.password"
            size="large"
            type="password"
            show-password-on="click"
            placeholder="密码"
            autocomplete="current-password"
            @keyup.enter="submit"
          />
        </NFormItem>
        <NButton type="primary" size="large" block :loading="loading" @click="submit">登录</NButton>
      </NForm>
    </div>
  </div>
</template>
