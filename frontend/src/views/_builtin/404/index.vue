<script setup lang="ts">
import { NButton } from 'naive-ui'
import { useRouter } from 'vue-router'

defineOptions({ name: 'NotFound' })

const router = useRouter()
</script>

<template>
  <div class="grid min-h-screen place-items-center bg-paper">
    <div class="text-center">
      <div class="font-mono text-[64px] leading-none font-semibold text-accent">404</div>
      <p class="mt-4 mb-6 text-sm text-muted">这个地址没有对应的页面，可能是链接过期了。</p>
      <NButton type="primary" @click="router.replace('/inbox')">回到待办中心</NButton>
    </div>
  </div>
</template>
