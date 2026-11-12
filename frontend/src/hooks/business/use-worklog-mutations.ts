import { ref } from 'vue';
import { batchDeleteWorklogs, createWorklog, deleteWorklog, updateWorklog } from '@/service/api';

/**
 * 报工写操作的共享入口。
 *
 * 工时报工页和记录详情里的报工面板字段范围不同，但新增、修改、删除的提交态与失败判断一致，
 * 收在这里避免两套实现继续分叉。
 */
export function useWorklogMutations() {
  const saving = ref(false);
  const removing = ref(false);
  const batchRemoving = ref(false);

  async function saveWorklog(
    id: number | null,
    createPayload: Api.Worklog.CreatePayload,
    updatePayload?: Api.Worklog.UpdatePayload
  ) {
    if (saving.value) return false;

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

  async function removeWorklogs(ids: number[]) {
    if (!ids.length) return null;

    batchRemoving.value = true;

    try {
      const { data, error } = await batchDeleteWorklogs({ ids });

      return error ? null : data;
    } finally {
      batchRemoving.value = false;
    }
  }

  return {
    saving,
    removing,
    batchRemoving,
    saveWorklog,
    removeWorklog,
    removeWorklogs
  };
}
