import { computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';

type QueryPatch = Record<string, string | number | null | undefined>;

/** 从路由查询参数读取枚举值，未知值回退到默认项。 */
export function readQueryEnum<T extends string>(
  value: unknown,
  options: readonly T[],
  fallback: T
): T {
  const raw = Array.isArray(value) ? value[0] : value;

  return typeof raw === 'string' && (options as readonly string[]).includes(raw)
    ? (raw as T)
    : fallback;
}

/** 把视图选项同步到 URL，刷新和前进后退都能恢复。 */
export function useQueryEnum<T extends string>(
  key: string,
  options: readonly T[],
  fallback: T
) {
  const route = useRoute();
  const router = useRouter();

  return computed({
    get: () => readQueryEnum(route.query[key], options, fallback),
    set: (value: T) => {
      if (route.query[key] === value) return;

      const query = { ...route.query };
      if (value === fallback) delete query[key];
      else query[key] = value;
      void router.replace({ query });
    }
  });
}

/** 批量更新当前路由的查询参数，空值会从地址栏移除。 */
export function useQueryWriter() {
  const route = useRoute();
  const router = useRouter();

  return function writeQuery(patch: QueryPatch) {
    const query = { ...route.query };
    let changed = false;

    Object.entries(patch).forEach(([key, value]) => {
      if (value === null || value === undefined || value === '') {
        if (key in query) {
          delete query[key];
          changed = true;
        }
        return;
      }

      const next = String(value);
      if (query[key] !== next) {
        query[key] = next;
        changed = true;
      }
    });

    if (changed) void router.replace({ query });
    return query;
  };
}
