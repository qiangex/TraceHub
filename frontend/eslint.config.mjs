import { defineConfig } from '@soybeanjs/eslint-config-vue';

export default defineConfig(
  {
    overrides: {
      'vue/component-name-in-template-casing': [
        'warn',
        'PascalCase',
        {
          registeredComponentsOnly: false,
          ignores: ['/^icon-/']
        }
      ]
    }
  },
  {
    // 修改底座原因：file-viewer 插件会把 Worker/WASM 复制到这两个目录，属于构建产物，不参与 lint。
    ignores: ['dist/**', 'public/file-viewer/**']
  }
);
