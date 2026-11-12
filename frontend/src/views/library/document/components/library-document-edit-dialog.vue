<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import { LIBRARY_CATEGORY_OPTIONS } from '@/constants/library';
import { updateLibraryDocument } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';

defineOptions({ name: 'LibraryDocumentEditDialog' });

const props = defineProps<{
  document: Api.Library.Detail;
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const metaStore = useMetaStore();

const form = reactive({
  title: '',
  project_id: null as number | null,
  category: 'other',
  description: ''
});
const saving = ref(false);

function resetForm() {
  Object.assign(form, {
    title: props.document.title,
    project_id: props.document.project_id ?? null,
    category: props.document.category,
    description: props.document.description ?? ''
  });
}

watch(visible, show => {
  if (show) resetForm();
});

function submit() {
  if (saving.value) return;
  const title = form.title.trim();
  if (!title) {
    window.$message?.warning('资料标题不能为空');
    return;
  }

  window.$dialog?.warning({
    title: '保存资料信息',
    content: '确认保存标题、项目和说明的修改？历史版本与文件内容不会被改动。',
    positiveText: '保存',
    negativeText: '取消',
    onPositiveClick: async () => {
      saving.value = true;
      try {
        const { error } = await updateLibraryDocument(props.document.id, {
          title,
          project_id: form.project_id,
          category: form.category,
          description: form.description.trim() || null
        });
        if (error) return;
        window.$message?.success('资料信息已保存');
        visible.value = false;
        emit('saved');
      } finally {
        saving.value = false;
      }
    }
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    title="编辑资料信息"
    :style="{ width: 'min(620px, calc(100vw - 32px))' }"
  >
    <div class="grid gap-14px">
      <NFormItem label="资料标题" :show-feedback="false">
        <NInput v-model:value="form.title" maxlength="255" />
      </NFormItem>
      <div class="grid gap-12px sm:grid-cols-2">
        <NFormItem label="所属项目" :show-feedback="false">
          <NSelect
            v-model:value="form.project_id"
            clearable
            filterable
            :options="metaStore.projectOptions"
            placeholder="未归类"
          />
        </NFormItem>
        <NFormItem label="资料类型" :show-feedback="false">
          <NSelect v-model:value="form.category" :options="LIBRARY_CATEGORY_OPTIONS" />
        </NFormItem>
      </div>
      <NFormItem label="资料说明" :show-feedback="false">
        <NInput
          v-model:value="form.description"
          type="textarea"
          :autosize="{ minRows: 3, maxRows: 7 }"
          maxlength="2000"
          show-count
        />
      </NFormItem>
    </div>
    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="saving" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="saving" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>
