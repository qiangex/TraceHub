import { ref } from 'vue'

/** 布尔开关的常用操作，避免每个页面都写一遍 toggle。 */
export function useBoolean(initial = false) {
  const bool = ref(initial)

  function setBool(value: boolean) {
    bool.value = value
  }

  function setTrue() {
    bool.value = true
  }

  function setFalse() {
    bool.value = false
  }

  function toggle() {
    bool.value = !bool.value
  }

  return { bool, setBool, setTrue, setFalse, toggle }
}
