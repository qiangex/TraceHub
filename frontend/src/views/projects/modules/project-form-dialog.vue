<script setup lang="ts">
import { NButton, NForm, NFormItem, NInput, NModal, NSelect } from 'naive-ui'
import { computed, reactive, ref, watch } from 'vue'

import { createProject, updateProject } from '@/service/api'
import { useMetaStore } from '@/store/modules/meta'
import type { Project, ProjectPayload } from '@/typings/api'
import { message } from '@/utils/feedback'

/** 项目新建 / 编辑表单。页面只负责开关，字段和提交都在这里。 */
const props = defineProps<{ project?: Project | null }>()
const emit = defineEmits<{ saved: [] }>()
const visible = defineModel<boolean>({ required: true })

const metaStore = useMetaStore()
const submitting = ref(false)

const form = reactive<ProjectPayload & { name: string }>({
  name: '',
  description: '',
  owner_id: null,
})

const isEdit = computed(() => Boolean(props.project))

watch(visible, (open) => {
  if (!open) return
  Object.assign(form, {
    name: props.project?.name ?? '',
    description: props.project?.description ?? '',
    owner_id: props.project?.owner?.id ?? null,
  })
})

async function submit() {
  if (!form.name.trim()) {
    message()?.warning('请填写项目名称')
    return
  }

  submitting.value = true
  try {
    const payload: ProjectPayload = {
      name: form.name.trim(),
      description: form.description || null,
      owner_id: form.owner_id,
    }
    if (props.project) {
      await updateProject(props.project.id, payload)
      message()?.success('已保存')
    } else {
      await createProject(payload as ProjectPayload & { name: string })
      message()?.success('已创建')
    }
    emit('saved')
    visible.value = false
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :title="isEdit ? '编辑项目' : '新建项目'"
    style="max-width: 480px"
  >
    <NForm label-placement="left" label-width="72">
      <NFormItem label="名称" required>
        <NInput v-model:value="form.name" maxlength="60" placeholder="例如：客户 A 交付" />
      </NFormItem>
      <NFormItem label="描述">
        <NInput v-model:value="form.description" type="textarea" :rows="3" />
      </NFormItem>
      <NFormItem label="负责人">
        <NSelect v-model:value="form.owner_id" :options="metaStore.userOptions" clearable filterable />
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-2">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>
