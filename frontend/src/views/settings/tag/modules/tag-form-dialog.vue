<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { createTag, updateTag } from '@/service/api';

defineOptions({
  name: 'TagFormDialog'
});

/**
 * 标签新建 / 编辑表单。
 *
 * 建标签是偶发动作，收回弹窗里，页面只留一张列表和右上角一个「新建标签」按钮。
 */
const props = defineProps<{ tag?: Api.Tag.ListItem | null }>();

const emit = defineEmits<{ saved: [] }>();

const visible = defineModel<boolean>('visible', { required: true });

const submitting = ref(false);
const form = reactive({ name: '', color: '#2563eb' });

const isEdit = computed(() => Boolean(props.tag));

watch(visible, open => {
  if (!open) return;

  Object.assign(form, {
    name: props.tag?.name ?? '',
    color: props.tag?.color ?? '#2563eb'
  });
});

async function save() {
  const name = form.name.trim();

  if (!name) return;

  submitting.value = true;
  try {
    const { error } = props.tag
      ? await updateTag(props.tag.id, { name, color: form.color })
      : await createTag({ name, color: form.color });

    if (error) return;

    window.$message?.success(props.tag ? '已保存' : '已创建');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}

function submit() {
  const name = form.name.trim();

  if (!name) {
    window.$message?.warning('请填写标签名');
    return;
  }

  if (!props.tag) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存标签「${name}」的修改？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: async () => {
      await save();
    }
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :title="isEdit ? '编辑标签' : '新建标签'"
    style="width: min(420px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="left" label-width="60">
      <NFormItem label="名称" required>
        <NInput v-model:value="form.name" maxlength="20" placeholder="例如：性能" />
      </NFormItem>
      <NFormItem label="颜色">
        <NColorPicker v-model:value="form.color" :show-alpha="false" :modes="['hex']" />
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
