import { ref } from 'vue';
import type { FormInst } from 'naive-ui';
import { $t } from '@/locales';

export function useFormRules() {
  const lengthRules = {
    userName: {
      max: 64,
      message: $t('form.userName.invalid'),
      trigger: 'change'
    },
    pwd: {
      max: 128,
      message: $t('form.pwd.invalid'),
      trigger: 'change'
    }
  } satisfies Record<string, App.Global.FormRule>;

  const formRules = {
    userName: [createRequiredRule($t('form.userName.required')), lengthRules.userName],
    pwd: [createRequiredRule($t('form.pwd.required')), lengthRules.pwd]
  } satisfies Record<string, App.Global.FormRule[]>;

  /** the default required rule */
  const defaultRequiredRule = createRequiredRule($t('form.required'));

  function createRequiredRule(message: string): App.Global.FormRule {
    return {
      required: true,
      message
    };
  }

  return {
    formRules,
    defaultRequiredRule,
    createRequiredRule
  };
}

export function useNaiveForm() {
  const formRef = ref<FormInst | null>(null);

  async function validate() {
    await formRef.value?.validate();
  }

  async function restoreValidation() {
    formRef.value?.restoreValidation();
  }

  return {
    formRef,
    validate,
    restoreValidation
  };
}
