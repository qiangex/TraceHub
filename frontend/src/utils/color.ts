/** 十六进制颜色工具：主题色需要 hover / pressed / 浅底三档时用它推导。 */

function parseHex(hex: string): [number, number, number] | null {
  const normalized = hex.trim().replace('#', '')
  const full =
    normalized.length === 3
      ? normalized
          .split('')
          .map((char) => char + char)
          .join('')
      : normalized
  if (!/^[0-9a-f]{6}$/i.test(full)) return null
  return [
    Number.parseInt(full.slice(0, 2), 16),
    Number.parseInt(full.slice(2, 4), 16),
    Number.parseInt(full.slice(4, 6), 16),
  ]
}

function toHex(rgb: [number, number, number]): string {
  return `#${rgb.map((value) => Math.round(value).toString(16).padStart(2, '0')).join('')}`
}

/** 把 color 按 weight 混向 target（0 保持原色，1 完全变成 target）。 */
export function mix(color: string, target: string, weight: number): string {
  const from = parseHex(color)
  const to = parseHex(target)
  if (!from || !to) return color
  const ratio = Math.min(Math.max(weight, 0), 1)
  return toHex([
    from[0] + (to[0] - from[0]) * ratio,
    from[1] + (to[1] - from[1]) * ratio,
    from[2] + (to[2] - from[2]) * ratio,
  ])
}

export function lighten(color: string, weight: number): string {
  return mix(color, '#ffffff', weight)
}

export function darken(color: string, weight: number): string {
  return mix(color, '#000000', weight)
}

export function withAlpha(color: string, alpha: number): string {
  const rgb = parseHex(color)
  if (!rgb) return color
  return `rgba(${rgb[0]}, ${rgb[1]}, ${rgb[2]}, ${alpha})`
}
