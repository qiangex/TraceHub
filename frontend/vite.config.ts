import process from 'node:process';
import { fileURLToPath, URL } from 'node:url';
import { defineConfig, loadEnv } from 'vite-plus';
import { fmt, lint } from '@soybeanjs/oxc-config';
import { createViteProxy, getBuildTime } from './build/config';
import { setupVitePlugins } from './build/plugins';
import { getWebPort } from './build/config/server';

export default defineConfig(configEnv => {
  const viteEnv = loadEnv(configEnv.mode, process.cwd()) as unknown as Env.ImportMeta;

  const buildTime = getBuildTime();

  const enableProxy = configEnv.command === 'serve' && !configEnv.isPreview;

  return {
    base: viteEnv.VITE_BASE_URL,
    staged: {
      '*': 'vp check --fix'
    },
    // 修改底座原因：file-viewer 插件会把 Worker/WASM 复制到这两个目录，属于构建产物，不参与检查。
    lint: {
      ...lint,
      ignorePatterns: ['dist/**', 'public/file-viewer/**']
    },
    fmt: {
      ...fmt,
      ignorePatterns: [
        'CHANGELOG.md',
        'src/typings/components.d.ts',
        'src/typings/elegant-router.d.ts',
        'src/router/elegant',
        'dist/**',
        'public/file-viewer/**'
      ]
    },
    resolve: {
      // 修改底座原因：Excel 预览链里的 jszip 会探测 Node 的 stream.Readable。
      // Node 内置模块被 Vite 外置后，该探测会在开发控制台刷 "externalized for browser
      // compatibility" 警告，违反"控制台 0 warning"。这里指向空实现，让探测结果为 false。
      alias: [
        {
          find: /^stream$/,
          replacement: fileURLToPath(new URL('./src/shims/stream.ts', import.meta.url))
        }
      ],
      tsconfigPaths: true
    },
    css: {
      preprocessorOptions: {
        scss: {
          api: 'modern-compiler',
          additionalData: `@use "@/styles/scss/global.scss" as *;`
        }
      }
    },
    plugins: setupVitePlugins(viteEnv, buildTime),
    define: {
      BUILD_TIME: JSON.stringify(buildTime)
    },
    server: {
      host: '0.0.0.0',
      port: getWebPort(),
      strictPort: true,
      open: false,
      proxy: createViteProxy(viteEnv, enableProxy)
    },
    preview: {
      port: 9725
    },
    build: {
      reportCompressedSize: false,
      sourcemap: viteEnv.VITE_SOURCE_MAP === 'Y',
      commonjsOptions: {
        ignoreTryCatch: false
      }
    }
  };
});
