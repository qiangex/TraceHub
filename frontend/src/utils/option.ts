export interface OptionMeta<T extends string> {
  value: T;
  label: string;
  color: string;
}

export function labelOf<T extends string>(
  list: { value: T; label: string }[],
  value: T | null | undefined,
  fallback = '-'
): string {
  return list.find(entry => entry.value === value)?.label ?? fallback;
}

export function colorOf<T extends string>(
  list: { value: T; color: string }[],
  value: T | null | undefined,
  fallback = '#6b7280'
): string {
  return list.find(entry => entry.value === value)?.color ?? fallback;
}
