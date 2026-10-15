import type { GlobalThemeOverrides } from 'naive-ui'

import { darken, lighten, withAlpha } from '@/utils/color'

import { THEME_TOKENS, type ThemeSetting } from './settings'

/**
 * 由主题设置推导 Naive UI 的 themeOverrides。
 * 只走官方覆盖机制，不改组件库源码，也不用 SCSS 变量穿透。
 */
export function createThemeOverrides(setting: ThemeSetting): GlobalThemeOverrides {
  const { themeColor, themeRadius } = setting
  const tokens = THEME_TOKENS

  return {
    common: {
      primaryColor: themeColor,
      primaryColorHover: lighten(themeColor, 0.12),
      primaryColorPressed: darken(themeColor, 0.12),
      primaryColorSuppl: lighten(themeColor, 0.12),
      infoColor: themeColor,
      successColor: tokens.ok,
      warningColor: tokens.warn,
      errorColor: tokens.danger,

      textColorBase: tokens.ink,
      textColor1: tokens.ink,
      textColor2: tokens.inkSoft,
      textColor3: tokens.muted,

      borderColor: tokens.line,
      dividerColor: tokens.line,
      bodyColor: tokens.paper,
      cardColor: tokens.panel,
      modalColor: tokens.panel,
      popoverColor: tokens.panel,
      tableColor: tokens.panel,
      inputColor: tokens.panel,
      hoverColor: tokens.sunken,

      borderRadius: `${themeRadius}px`,
      borderRadiusSmall: `${Math.max(themeRadius - 2, 2)}px`,
      fontSize: '14px',
      fontSizeSmall: '13px',
      fontWeightStrong: '600',

      boxShadow1: '0 1px 3px rgba(15, 27, 45, 0.06)',
      boxShadow2: '0 8px 24px rgba(15, 27, 45, 0.10)',
      boxShadow3: '0 20px 48px rgba(15, 27, 45, 0.14)',
    },
    Button: {
      textColorGhost: tokens.inkSoft,
      border: `1px solid ${tokens.line}`,
      paddingMedium: '0 16px',
      heightMedium: '34px',
      heightSmall: '28px',
      fontWeight: '500',
    },
    Input: {
      border: `1px solid ${tokens.line}`,
      borderHover: `1px solid ${tokens.lineStrong}`,
      borderFocus: `1px solid ${themeColor}`,
      boxShadowFocus: `0 0 0 3px ${withAlpha(themeColor, 0.12)}`,
      heightMedium: '34px',
    },
    Select: {
      peers: {
        InternalSelection: {
          border: `1px solid ${tokens.line}`,
          borderHover: `1px solid ${tokens.lineStrong}`,
          borderFocus: `1px solid ${themeColor}`,
          borderActive: `1px solid ${themeColor}`,
          boxShadowFocus: `0 0 0 3px ${withAlpha(themeColor, 0.12)}`,
          heightMedium: '34px',
        },
      },
    },
    Card: {
      borderColor: tokens.line,
      paddingMedium: '20px 22px',
      titleFontSizeMedium: '15px',
    },
    Table: {
      thColor: tokens.sunken,
      thTextColor: tokens.inkSoft,
      thFontWeight: '600',
      borderColor: tokens.line,
      tdTextColor: tokens.ink,
      thPaddingMedium: '11px 14px',
      tdPaddingMedium: '12px 14px',
    },
    Tag: {
      borderRadius: `${Math.max(themeRadius - 2, 2)}px`,
    },
    Dialog: {
      titleFontSize: '15px',
    },
    Pagination: {
      itemBorderRadius: `${Math.max(themeRadius - 2, 2)}px`,
    },
    Tabs: {
      tabTextColorLine: tokens.muted,
      tabTextColorActiveLine: themeColor,
      tabTextColorHoverLine: tokens.ink,
      barColor: themeColor,
    },
    Menu: {
      itemTextColor: tokens.sidebarInk,
      itemTextColorActive: themeColor,
      itemTextColorActiveHover: themeColor,
      itemTextColorHover: tokens.ink,
      itemIconColor: tokens.muted,
      itemIconColorActive: themeColor,
      itemIconColorHover: tokens.ink,
      itemIconColorActiveHover: themeColor,
      itemColorActive: withAlpha(themeColor, 0.08),
      itemColorActiveHover: withAlpha(themeColor, 0.12),
      itemColorActiveCollapsed: withAlpha(themeColor, 0.08),
      arrowColor: tokens.muted,
      borderRadius: `${themeRadius}px`,
    },
    Message: {
      borderRadius: `${themeRadius + 2}px`,
    },
  }
}

/** 主题色同时写进 CSS 变量，让 Tailwind 侧的语义类跟着变。 */
export function applyCssVariables(setting: ThemeSetting): void {
  const root = document.documentElement
  const tokens = THEME_TOKENS

  root.style.setProperty('--color-accent', setting.themeColor)
  root.style.setProperty('--color-accent-hover', lighten(setting.themeColor, 0.12))
  root.style.setProperty('--color-accent-soft', withAlpha(setting.themeColor, 0.08))

  root.style.setProperty('--radius-base', `${setting.themeRadius}px`)
  root.style.setProperty('--radius-card', `${setting.themeRadius + 4}px`)

  root.style.setProperty('--color-paper', tokens.paper)
  root.style.setProperty('--color-panel', tokens.panel)
  root.style.setProperty('--color-sunken', tokens.sunken)
  root.style.setProperty('--color-line', tokens.line)
  root.style.setProperty('--color-line-strong', tokens.lineStrong)
  root.style.setProperty('--color-ink', tokens.ink)
  root.style.setProperty('--color-ink-soft', tokens.inkSoft)
  root.style.setProperty('--color-muted', tokens.muted)
  root.style.setProperty('--color-sidebar-ink', tokens.sidebarInk)
  root.style.setProperty('--color-danger', tokens.danger)
  root.style.setProperty('--color-danger-soft', tokens.dangerSoft)
  root.style.setProperty('--color-warn', tokens.warn)
  root.style.setProperty('--color-warn-soft', tokens.warnSoft)
  root.style.setProperty('--color-ok', tokens.ok)
  root.style.setProperty('--color-ok-soft', tokens.okSoft)
}
