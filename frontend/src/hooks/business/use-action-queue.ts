import { computed, onUnmounted, ref, watch } from 'vue';
import { useLoading } from '@sa/hooks';
import { REMINDER_PAGE_SIZE, fetchReminders } from '@/service/api';

export function useActionQueue(
  initialScope: Api.Reminder.Scope = 'mine',
  initialKind: 'all' | Api.Reminder.Kind = 'all'
) {
  const scope = ref<Api.Reminder.Scope>(initialScope);
  const activeKind = ref<'all' | Api.Reminder.Kind>(initialKind);
  const page = ref(1);
  const pageSize = REMINDER_PAGE_SIZE;
  const reminders = ref<Api.Reminder.List | null>(null);
  const failed = ref(false);
  const { loading, startLoading, endLoading } = useLoading();
  let requestSeq = 0;

  const total = computed(() => {
    const summary = reminders.value?.summary;
    return summary ? (activeKind.value === 'all' ? summary.total : summary[activeKind.value]) : 0;
  });
  const queryKey = computed(() => JSON.stringify([scope.value, activeKind.value, page.value]));

  async function reload() {
    const seq = ++requestSeq;
    const currentKey = queryKey.value;
    startLoading();
    failed.value = false;
    try {
      const { data, error } = await fetchReminders(scope.value, {
        kind: activeKind.value === 'all' ? undefined : activeKind.value,
        offset: (page.value - 1) * pageSize,
        limit: pageSize
      });
      if (seq !== requestSeq || currentKey !== queryKey.value) return;

      failed.value = Boolean(error) || !data;
      if (data && !error) reminders.value = data;
      if (data && !error) {
        const lastPage = Math.max(1, Math.ceil(total.value / pageSize));
        if (page.value > lastPage) page.value = lastPage;
      }
    } finally {
      if (seq === requestSeq) endLoading();
    }
  }

  function changeScope(value: Api.Reminder.Scope) {
    if (value === scope.value) return;
    // 切换数据范围时立即隐藏旧范围的汇总。分类、分页只替换队列内容。
    reminders.value = null;
    scope.value = value;
    activeKind.value = 'all';
    page.value = 1;
  }

  function changeKind(value: 'all' | Api.Reminder.Kind) {
    activeKind.value = value;
    page.value = 1;
  }

  watch(queryKey, reload, { immediate: true });
  onUnmounted(() => {
    requestSeq += 1;
  });

  return { scope, activeKind, page, pageSize, reminders, total, failed, loading, reload, changeScope, changeKind };
}
