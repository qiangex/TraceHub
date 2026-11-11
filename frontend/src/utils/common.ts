import dayjs from 'dayjs';
import { $t } from '@/locales';

/**
 * Transform record to option
 *
 * @example
 *   ```ts
 *   const record = {
 *     key1: 'label1',
 *     key2: 'label2'
 *   };
 *   const options = transformRecordToOption(record);
 *   // [
 *   //   { value: 'key1', label: 'label1' },
 *   //   { value: 'key2', label: 'label2' }
 *   // ]
 *   ```;
 *
 * @param record
 */
export function transformRecordToOption<T extends Record<string, string>>(record: T) {
  return Object.entries(record).map(([value, label]) => ({
    value,
    label
  })) as CommonType.Option<keyof T, T[keyof T]>[];
}

/**
 * Translate options
 *
 * @param options
 */
export function translateOptions(options: CommonType.Option<string, App.I18n.I18nKey>[]) {
  return options.map(option => ({
    ...option,
    label: $t(option.label)
  }));
}

/**
 * Toggle html class
 *
 * @param className
 */
export function toggleHtmlClass(className: string) {
  function add() {
    document.documentElement.classList.add(className);
  }

  function remove() {
    document.documentElement.classList.remove(className);
  }

  return {
    add,
    remove
  };
}

const NAIVE_UTC_DATETIME = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/;

/** 后端时间列是 UTC 无时区；浏览器默认会把它当本地时间，展示前需补上 UTC 标记。 */
function parseDateTime(value: string) {
  if (!NAIVE_UTC_DATETIME.test(value)) return dayjs(value);

  return dayjs(`${value.replace(' ', 'T')}Z`);
}

/** 日期格式化：页面上到处都是，集中一份，避免各写各的格式。 */
export function formatDate(value?: string | null, fallback = '-'): string {
  return value ? parseDateTime(value).format('YYYY-MM-DD') : fallback;
}

export function formatDateTime(value?: string | null, fallback = '-'): string {
  return value ? parseDateTime(value).format('YYYY-MM-DD HH:mm') : fallback;
}

/** 调用审计需要精确到秒，便于和上游请求日志对齐。 */
export function formatDateTimeSeconds(value?: string | null, fallback = '-'): string {
  return value ? parseDateTime(value).format('YYYY-MM-DD HH:mm:ss') : fallback;
}

/** 工时展示：日期用报工日期，时分秒用录入时间，避免同一条记录显示两行日期。 */
export function formatWorklogTime(workDate?: string | null, createdAt?: string | null): string {
  if (!workDate) return formatDateTimeSeconds(createdAt);

  const created = formatDateTimeSeconds(createdAt, '');
  return created ? `${workDate} ${created.slice(11)}` : workDate;
}

/** 后台任务用相对时间说明等待了多久，避免用户反复猜测是否卡住。 */
export function formatElapsed(value?: string | null): string {
  if (!value) return '-';

  const minutes = Math.max(0, dayjs().diff(parseDateTime(value), 'minute'));
  if (minutes < 1) return '刚刚';
  if (minutes < 60) return `${minutes} 分钟前`;

  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} 小时前`;

  return formatDateTime(value);
}

/** 调用耗时统一按秒展示，避免毫秒大数字影响横向比较。 */
export function formatLatencySeconds(value?: number | null, digits = 2): string {
  return `${(Math.max(Number(value) || 0, 0) / 1000).toFixed(digits)} s`;
}

/** 只有上游返回费用时才展示；金额很小时保留足够精度。 */
export function formatCostAmount(
  value?: string | number | null,
  currency?: string | null,
  fallback = '-'
): string {
  if (value == null || value === '') return fallback;
  const amount = Number(value);
  if (!Number.isFinite(amount)) return fallback;

  const normalizedCurrency = currency?.toUpperCase() || '';
  const symbol = normalizedCurrency === 'USD' ? '$' : normalizedCurrency === 'CNY' ? '¥' : '';
  const formatted = amount.toLocaleString('zh-CN', {
    maximumFractionDigits: 8,
    minimumFractionDigits: 0
  });
  return symbol ? `${symbol}${formatted}` : `${formatted}${normalizedCurrency ? ` ${normalizedCurrency}` : ''}`;
}

/** 距离今天还有几天（负数表示已经过了）。 */
export function daysFromToday(value?: string | null): number | null {
  if (!value) return null;

  return dayjs(value).startOf('day').diff(dayjs().startOf('day'), 'day');
}

/** 触发浏览器下载，下载逻辑不散落在页面里。 */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  window.URL.revokeObjectURL(url);
}

/** 复制文本到剪贴板，失败时回退到 textarea + execCommand。 */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);

    return true;
  } catch {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(textarea);

    return ok;
  }
}
