<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { createCodeRepository, updateCodeRepository } from "@/service/api";
import { useMetaStore } from "@/store/modules/meta";

defineOptions({
  name: "RepositoryFormDialog",
});

const props = defineProps<{ repository?: Api.CodeRepository.Repository | null }>();
const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>("visible", { required: true });

const metaStore = useMetaStore();
const submitting = ref(false);

const form = reactive({
  name: "",
  repository_key: "",
  svn_url: "",
  svn_username: "",
  project_id: null as number | null,
  include_paths: "",
  exclude_paths: "",
  is_active: true,
});

const isEdit = computed(() => Boolean(props.repository));

/** 每行一个路径前缀，前后空白在处理时统一清掉。 */
function splitPaths(value: string) {
  return value
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);
}

watch(visible, (open) => {
  if (!open) return;
  Object.assign(form, {
    name: props.repository?.name ?? "",
    repository_key: props.repository?.repository_key ?? "",
    svn_url: props.repository?.svn_url ?? "",
    svn_username: props.repository?.svn_username ?? "",
    project_id: props.repository?.project_id ?? null,
    include_paths: (props.repository?.include_paths ?? []).join("\n"),
    exclude_paths: (props.repository?.exclude_paths ?? []).join("\n"),
    is_active: props.repository?.is_active ?? true,
  });
});

async function save() {
  submitting.value = true;
  try {
    const payload: Api.CodeRepository.RepositoryPayload = {
      name: form.name.trim(),
      svn_url: form.svn_url.trim() || null,
      svn_username: form.svn_username.trim() || null,
      project_id: form.project_id,
      include_paths: splitPaths(form.include_paths),
      exclude_paths: splitPaths(form.exclude_paths),
      is_active: form.is_active,
    };

    const { error } = props.repository
      ? await updateCodeRepository(props.repository.id, payload)
      : await createCodeRepository({
          ...payload,
          name: form.name.trim(),
          repository_key: form.repository_key.trim(),
        });

    if (error) return;

    window.$message?.success(props.repository ? "已保存" : "已创建");
    emit("saved");
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (!form.name.trim()) {
    window.$message?.warning("请填写仓库名称");
    return;
  }
  if (!isEdit.value && !form.repository_key.trim()) {
    window.$message?.warning("请填写仓库标识");
    return;
  }
  if (!isEdit.value) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: "确认保存修改",
    content: `确认保存仓库「${form.name.trim()}」的修改？`,
    positiveText: "确认保存",
    negativeText: "取消",
    onPositiveClick: save,
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :title="isEdit ? '编辑代码仓库' : '新增代码仓库'"
    style="width: min(620px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="top">
      <div class="grid gap-x-16px md:grid-cols-2">
        <NFormItem label="仓库名称" required>
          <NInput v-model:value="form.name" maxlength="128" placeholder="例如：客户平台 SVN" />
        </NFormItem>
        <NFormItem label="仓库标识" required>
          <NInput
            v-model:value="form.repository_key"
            :disabled="isEdit"
            maxlength="64"
            placeholder="例如：customer-platform"
          />
        </NFormItem>
      </div>

      <div class="grid gap-x-16px md:grid-cols-2">
        <NFormItem label="SVN 地址">
          <NInput
            v-model:value="form.svn_url"
            maxlength="512"
            placeholder="svn://svn.example.com/project"
          />
        </NFormItem>
        <NFormItem label="SVN 账号">
          <NInput
            v-model:value="form.svn_username"
            maxlength="128"
            placeholder="例如：svn-service"
          />
        </NFormItem>
      </div>

      <NFormItem label="关联项目">
        <NSelect
          v-model:value="form.project_id"
          :options="metaStore.projectOptions"
          clearable
          filterable
          placeholder="选择项目"
        />
      </NFormItem>

      <div class="grid gap-x-16px md:grid-cols-2">
        <NFormItem label="只统计这些路径">
          <NInput
            v-model:value="form.include_paths"
            type="textarea"
            :rows="4"
            placeholder="/trunk/src&#10;留空表示全部"
          />
        </NFormItem>
        <NFormItem label="排除这些路径">
          <NInput
            v-model:value="form.exclude_paths"
            type="textarea"
            :rows="4"
            placeholder="/trunk/src/generated&#10;/trunk/vendor"
          />
        </NFormItem>
      </div>

      <NFormItem label="状态">
        <div class="flex items-center gap-10px">
          <NSwitch v-model:value="form.is_active" />
          <span class="text-13px text-muted">{{ form.is_active ? "启用采集" : "暂停采集" }}</span>
        </div>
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
