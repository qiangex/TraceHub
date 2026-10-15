/**
 * 设计令牌。
 *
 * 「清爽蓝白」这套视觉的全部色值只在这里定义一份：
 * Naive UI 主题覆盖（theme/index.ts）和 Tailwind 语义类（styles/main.css）都从这里取值，
 * 因此不会出现"组件库一套色、CSS 另一套色"的情况。
 */
export const THEME_TOKENS = {
  paper: '#f4f6fa',
  panel: '#ffffff',
  sunken: '#f7f9fc',

  line: '#e4e9f2',
  lineStrong: '#cfd8e6',

  ink: '#0f1b2d',
  inkSoft: '#3d4a5c',
  muted: '#78879c',
  sidebarInk: '#5a6a80',

  danger: '#dc2626',
  dangerSoft: '#fdeaea',
  warn: '#b45309',
  warnSoft: '#fdf1e0',
  ok: '#15803d',
  okSoft: '#e8f6ee',
} as const

/** 用户可以改的主题设置，会持久化到 localStorage。 */
export interface ThemeSetting {
  /** 主色，同时驱动 Naive UI 与 Tailwind 的 accent 色 */
  themeColor: string
  /** 基础圆角（px） */
  themeRadius: number
  /** 是否显示多标签栏 */
  tabVisible: boolean
}

export const DEFAULT_THEME_SETTING: ThemeSetting = {
  themeColor: '#2563eb',
  themeRadius: 8,
  tabVisible: true,
}

/** 主题色候选：换主题点一下就行，不用记色值。 */
export const THEME_COLOR_PRESETS: { label: string; color: string }[] = [
  { label: '经典蓝', color: '#2563eb' },
  { label: '靛青', color: '#4f46e5' },
  { label: '青竹绿', color: '#0f9d58' },
  { label: '暖橙', color: '#ea580c' },
  { label: '朱红', color: '#dc2626' },
  { label: '石墨灰', color: '#475569' },
]
