<script setup lang="ts">
import { useDialog, useMessage } from 'naive-ui'

import { bindFeedback } from '@/utils/feedback'

// 在 Provider 作用域内把 message / dialog 绑给全局，供请求拦截器等非组件代码使用。
bindFeedback(useMessage(), useDialog())
</script>

<template>
  <span />
</template>
