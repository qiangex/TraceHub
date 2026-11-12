import { ref, watch } from 'vue';

const RECENT_SEARCHES_PREFIX = 'tracehub:ledger-search:recent';
const MAX_RECENT_QUESTIONS = 5;

function storageKeyOf(userId: string) {
  return `${RECENT_SEARCHES_PREFIX}:${userId || 'guest'}`;
}

/** 问答页的最近检索：按用户隔离，本地存储不可用时只保留当前会话。 */
export function useRecentQuestions(userId: () => string) {
  const recentQuestions = ref<string[]>([]);

  function load() {
    try {
      const stored = JSON.parse(localStorage.getItem(storageKeyOf(userId())) ?? '[]');
      if (Array.isArray(stored)) {
        recentQuestions.value = stored
          .filter((item): item is string => typeof item === 'string')
          .slice(0, MAX_RECENT_QUESTIONS);
      }
    } catch {
      recentQuestions.value = [];
    }
  }

  function rememberQuestion(value: string) {
    const next = [value, ...recentQuestions.value.filter(item => item !== value)].slice(
      0,
      MAX_RECENT_QUESTIONS
    );
    recentQuestions.value = next;

    try {
      localStorage.setItem(storageKeyOf(userId()), JSON.stringify(next));
    } catch {
      // 浏览器禁用本地存储时，最近检索只在当前页面会话内保留。
    }
  }

  function clearRecentQuestions() {
    recentQuestions.value = [];

    try {
      localStorage.removeItem(storageKeyOf(userId()));
    } catch {
      // 本地存储不可用时不阻断检索。
    }
  }

  watch(userId, load, { immediate: true });

  return {
    recentQuestions,
    rememberQuestion,
    clearRecentQuestions
  };
}
