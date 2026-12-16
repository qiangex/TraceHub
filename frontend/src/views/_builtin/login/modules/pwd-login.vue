<script setup lang="ts">
import { computed, reactive } from 'vue';
import { isDev } from '@/constants/env';
import { $t } from '@/locales';
import { useAuthStore } from '@/store/modules/auth';
import { useFormRules, useNaiveForm } from '@/hooks/common/form';

defineOptions({
  name: 'PwdLogin'
});

const authStore = useAuthStore();
const { formRef, validate } = useNaiveForm();

interface FormModel {
  userName: string;
  password: string;
}

const model: FormModel = reactive({
  userName: isDev ? 'admin' : '',
  password: isDev ? 'tracehub!123' : ''
});

const rules = computed<Record<keyof FormModel, App.Global.FormRule[]>>(() => {
  // inside computed to make locale reactive, if not apply i18n, you can define it without computed
  const { formRules } = useFormRules();

  return {
    userName: formRules.userName,
    password: formRules.pwd
  };
});

async function handleSubmit() {
  if (authStore.loginLoading) return;

  try {
    await validate();
  } catch {
    return;
  }

  await authStore.login(model.userName, model.password);
}

const submitText = computed(() =>
  authStore.loginLoading ? $t('page.login.common.signingIn') : $t('page.login.common.signIn')
);
</script>

<template>
  <NForm
    ref="formRef"
    class="login-form"
    :model="model"
    :rules="rules"
    size="large"
    :show-label="false"
    @keyup.enter="handleSubmit"
  >
    <div class="login-field">
      <label class="login-field__label" for="login-user-name">{{ $t('page.login.common.userNameLabel') }}</label>
      <NFormItem path="userName">
        <NInput
          v-model:value="model.userName"
          class="login-input"
          :input-props="{
            id: 'login-user-name',
            autocomplete: 'username',
            autocapitalize: 'off',
            spellcheck: false
          }"
          :placeholder="$t('page.login.common.userNamePlaceholder')"
        >
          <template #prefix>
            <SvgIcon icon="mdi:account-outline" />
          </template>
        </NInput>
      </NFormItem>
    </div>

    <div class="login-field">
      <label class="login-field__label" for="login-password">{{ $t('page.login.common.passwordLabel') }}</label>
      <NFormItem path="password">
        <NInput
          v-model:value="model.password"
          class="login-input"
          type="password"
          show-password-on="click"
          :input-props="{ id: 'login-password', autocomplete: 'current-password' }"
          :placeholder="$t('page.login.common.passwordPlaceholder')"
        >
          <template #prefix>
            <SvgIcon icon="mdi:lock-outline" />
          </template>
        </NInput>
      </NFormItem>
    </div>

    <NButton
      class="login-submit"
      type="primary"
      size="large"
      block
      :loading="authStore.loginLoading"
      @click="handleSubmit"
    >
      <span class="login-submit__content">
        <span>{{ submitText }}</span>
        <SvgIcon v-if="!authStore.loginLoading" icon="mdi:arrow-right" />
      </span>
    </NButton>
  </NForm>
</template>
