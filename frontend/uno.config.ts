import { defineConfig, transformerDirectives, transformerVariantGroup, presetWind3 } from 'unocss';
import { presetSoybeanAdmin } from '@sa/uno-preset';
import { themeVars } from './src/theme/vars';

export default defineConfig({
  content: {
    pipeline: {
      exclude: ['node_modules', 'dist']
    }
  },
  theme: {
    ...themeVars,
    colors: {
      ...themeVars.colors,
      // TraceHub 语义色，取值见 src/styles/css/global.css
      panel: 'var(--th-panel)',
      sunken: 'var(--th-sunken)',
      line: 'var(--th-line)',
      'line-strong': 'var(--th-line-strong)',
      ink: 'var(--th-ink)',
      'ink-soft': 'var(--th-ink-soft)',
      muted: 'var(--th-muted)',
      danger: 'var(--th-danger)',
      'danger-soft': 'var(--th-danger-soft)',
      warn: 'var(--th-warn)',
      'warn-soft': 'var(--th-warn-soft)',
      ok: 'var(--th-ok)',
      'ok-soft': 'var(--th-ok-soft)'
    },
    fontSize: {
      'icon-xs': '0.875rem',
      'icon-small': '1rem',
      icon: '1.125rem',
      'icon-large': '1.5rem',
      'icon-xl': '2rem'
    }
  },
  shortcuts: {
    'card-wrapper': 'rd-8px shadow-sm',
    // TraceHub 页面骨架：一块白面 + 细边框，全站复用
    card: 'rd-10px border border-line bg-panel',
    'card-pad': 'card p-5',
    'field-label': 'mb-6px block text-12px text-muted'
  },
  transformers: [transformerDirectives(), transformerVariantGroup()],
  presets: [presetWind3({ dark: 'class' }), presetSoybeanAdmin()]
});
