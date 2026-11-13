import dayjs from 'dayjs';

const NAIVE_UTC_DATETIME = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/;

function parseOpsDateTime(value: string) {
  if (!NAIVE_UTC_DATETIME.test(value)) return dayjs(value);
  return dayjs(`${value.replace(' ', 'T')}Z`);
}

/** 后端 UTC 时间转成日期选择器需要的本地时间戳。 */
export function opsDateTimeToTimestamp(value?: string | null): number | null {
  if (!value) return null;
  const parsed = parseOpsDateTime(value);
  return parsed.isValid() ? parsed.valueOf() : null;
}

/** 日期选择器时间戳转成后端接受的 UTC ISO 字符串。 */
export function timestampToOpsDateTime(value?: number | null): string | null {
  if (value == null) return null;
  return new Date(value).toISOString();
}

/** 回收站剩余天数；不足一天按一天展示。 */
export function opsRemainingDays(purgeAfter?: string | null): number | null {
  if (!purgeAfter) return null;
  const due = parseOpsDateTime(purgeAfter);
  if (!due.isValid()) return null;
  return Math.max(0, Math.ceil(due.diff(dayjs(), 'day', true)));
}

/** 文件大小展示。 */
export function formatOpsFileSize(size?: number | null): string {
  const bytes = Math.max(Number(size) || 0, 0);
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** 只允许明确安全的类型在浏览器内嵌预览。 */
export function isOpsPreviewType(contentType?: string | null): boolean {
  const normalized = (contentType ?? '').split(';', 1)[0].trim().toLowerCase();
  return ['image/png', 'image/jpeg', 'image/gif', 'image/webp', 'application/pdf', 'text/plain', 'text/markdown'].includes(
    normalized
  );
}
