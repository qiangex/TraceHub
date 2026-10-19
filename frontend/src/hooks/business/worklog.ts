import { ref } from 'vue';
import { createWorklog, deleteWorklog, updateWorklog } from '@/service/api';

/**
 * 报工写操作的共享入口。
 *
 * 工时报工页和记录详情里的报工面板字段范围不同，但新增、修改、删除的提交态与失败判断一致，
 * 收在这里避免两套实现继续分叉。
 */
export function useWorklogMutations() {
  const saving = ref(false);
  const removing = ref(false);

  async function saveWorklog(
    id: number | null,
    createPayload: Api.Worklog.Payload,
    updatePayload?: Api.Worklog.UpdatePayload
  ) {
    saving.value = true;

    try {
      const { error } = id
        ? await updateWorklog(id, updatePayload ?? createPayload)
        : await createWorklog(createPayload);

      return !error;
    } finally {
      saving.value = false;
    }
  }

  async function removeWorklog(id: number) {
    removing.value = true;

    try {
      const { error } = await deleteWorklog(id);

      return !error;
    } finally {
      removing.value = false;
    }
  }

  return {
    saving,
    removing,
    saveWorklog,
    removeWorklog
  };
}
