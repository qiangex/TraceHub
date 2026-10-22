<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { updateUser } from '@/service/api';
import { isProtectedAdminRole, isProtectedAdminUser } from '@/constants/rbac';

defineOptions({
  name: 'UserAuthRoleDialog'
});

const props = defineProps<{
  user?: Api.User.User | null;
  roleOptions: Api.Role.Brief[];
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const submitting = ref(false);
const roleIds = ref<number[]>([]);

const roleCheckOptions = computed(() =>
  props.roleOptions.map(role => ({
    label: role.status === '0' ? role.role_name : `${role.role_name}（已停用）`,
    value: role.id,
    disabled: Boolean(props.user && isProtectedAdminUser(props.user) && isProtectedAdminRole(role.role_key))
  }))
);

watch(visible, open => {
  if (!open) return;
  roleIds.value = props.user?.roles.map(role => role.id) ?? [];
});

async function save() {
  if (!props.user) return;
  if (!props.roleOptions.length) {
    window.$message?.warning('暂无可分配的角色');
    return;
  }

  submitting.value = true;
  try {
    const nextRoleIds = new Set(roleIds.value);
    if (isProtectedAdminUser(props.user)) {
      props.user.roles
        .filter(role => isProtectedAdminRole(role.role_key))
        .forEach(role => nextRoleIds.add(role.id));
    }

    const { error } = await updateUser(props.user.id, { role_ids: [...nextRoleIds] });
    if (error) return;

    window.$message?.success('角色已更新');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :auto-focus="false"
    :close-on-esc="!submitting"
    :mask-closable="!submitting"
    :title="user ? `分配角色 · ${user.display_name}` : '分配角色'"
    style="width: min(480px, calc(100vw - 32px))"
  >
    <p class="mb-12px mt-0 text-12px text-muted">
      勾选该账号拥有的角色，保存后立即生效；未勾选表示暂不授予任何角色。
    </p>
    <div
      v-if="roleCheckOptions.length"
      class="max-h-380px overflow-auto rd-10px border border-line p-12px"
    >
      <NCheckboxGroup v-model:value="roleIds" class="flex flex-col gap-10px">
        <NCheckbox
          v-for="role in roleCheckOptions"
          :key="role.value"
          :value="role.value"
          :disabled="role.disabled"
          :label="role.label"
        />
      </NCheckboxGroup>
    </div>
    <div v-else class="rd-10px border border-line px-16px py-24px text-center text-13px text-muted">
      暂无可分配的角色
    </div>

    <template #footer>
      <div class="flex items-center justify-between gap-8px">
        <span class="text-12px text-muted">已选择 {{ roleIds.length }} 个角色</span>
        <div class="flex gap-8px">
          <NButton :disabled="submitting" @click="visible = false">取消</NButton>
          <NButton
            type="primary"
            :disabled="!roleCheckOptions.length"
            :loading="submitting"
            @click="save"
          >
            保存分配
          </NButton>
        </div>
      </div>
    </template>
  </NModal>
</template>
