import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import type { ComputedRef } from 'vue';

/** 问答页搜索框的吸顶状态：用实际滚动位置判断，窗口尺寸变化时重新测量。 */
export function useSearchSticky(hasAnswer: ComputedRef<boolean>) {
  const pageRoot = ref<HTMLElement | null>(null);
  const searchCard = ref<HTMLElement | null>(null);
  const searchStuck = ref(false);
  let frame = 0;

  const searchCompact = computed(() => hasAnswer.value || searchStuck.value);

  function measure() {
    frame = 0;

    const root = pageRoot.value;
    const card = searchCard.value;
    const scroller = root?.closest('main');

    if (!root || !card || !scroller) return;

    const scrollerTop = scroller.getBoundingClientRect().top;
    searchStuck.value = hasAnswer.value && card.getBoundingClientRect().top <= scrollerTop + 0.5;
  }

  function scheduleMeasure() {
    if (frame) return;
    frame = requestAnimationFrame(measure);
  }

  function resetSearchStuck() {
    searchStuck.value = false;
  }

  function scrollToSearch() {
    searchCard.value?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  onMounted(() => {
    window.addEventListener('scroll', scheduleMeasure, { capture: true, passive: true });
    window.addEventListener('resize', scheduleMeasure, { passive: true });
    scheduleMeasure();
  });

  onBeforeUnmount(() => {
    window.removeEventListener('scroll', scheduleMeasure, true);
    window.removeEventListener('resize', scheduleMeasure);
    if (frame) cancelAnimationFrame(frame);
  });

  return {
    pageRoot,
    searchCard,
    searchCompact,
    scheduleMeasure,
    resetSearchStuck,
    scrollToSearch
  };
}
