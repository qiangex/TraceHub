export interface BatchDraft {
  status: Api.Item.Status | null;
  project_id: number | null;
  assignee_id: number | null;
  clear_assignee: boolean;
  add_tag_ids: number[];
}

export function createBatchDraft(): BatchDraft {
  return {
    status: null,
    project_id: null,
    assignee_id: null,
    clear_assignee: false,
    add_tag_ids: []
  };
}

export function hasBatchChanges(draft: BatchDraft) {
  return Boolean(
    draft.status ||
      draft.project_id !== null ||
      draft.assignee_id !== null ||
      draft.clear_assignee ||
      draft.add_tag_ids.length
  );
}

export function getBatchPayload(draft: BatchDraft): Omit<Api.Item.BatchUpdatePayload, 'ids'> {
  const payload: Omit<Api.Item.BatchUpdatePayload, 'ids'> = {};

  if (draft.status) payload.status = draft.status;
  if (draft.project_id !== null) payload.project_id = draft.project_id;
  if (draft.clear_assignee) payload.clear_assignee = true;
  else if (draft.assignee_id !== null) payload.assignee_id = draft.assignee_id;
  if (draft.add_tag_ids.length) payload.add_tag_ids = [...draft.add_tag_ids];

  return payload;
}
