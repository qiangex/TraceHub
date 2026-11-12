import { computed, ref } from 'vue';
import { useRouter } from 'vue-router';
import type { ComputedRef, Ref } from 'vue';
import type { DropdownOption } from 'naive-ui';
import {
  createLibraryImportTasks,
  downloadLibraryVersion,
  deleteLibraryDocument,
  reprocessLibraryVersion,
  restoreLibraryDocument,
  setCurrentLibraryVersion,
  splitLibraryVersion
} from '@/service/api';

interface DocumentActionOptions {
  documentId: ComputedRef<number>;
  documentDetail: Ref<Api.Library.Detail | null>;
  canEditDocument: ComputedRef<boolean>;
  canRemoveDocument: ComputedRef<boolean>;
  canUploadVersion: ComputedRef<boolean>;
  canImportToLedger: ComputedRef<boolean>;
  reload: () => Promise<void>;
}

export function useDocumentActions(options: DocumentActionOptions) {
  const router = useRouter();
  const previewVisible = ref(false);
  const previewVersionId = ref<number | null>(null);
  const editVisible = ref(false);
  const mergeVisible = ref(false);
  const uploadVisible = ref(false);
  const actionPending = ref<number | null>(null);
  const creatingImport = ref(false);

  const currentVersion = computed(() => options.documentDetail.value?.current_version ?? null);
  const heroMoreOptions = computed<DropdownOption[]>(() => {
    if (options.documentDetail.value?.status !== 'active') return [];

    return [
      ...(options.canEditDocument.value ? [{ label: '版本归并', key: 'merge' }] : []),
      ...(options.canRemoveDocument.value
        ? [
            {
              label: '移入回收站',
              key: 'recycle',
              props: { style: { color: 'var(--th-danger)' } }
            }
          ]
        : [])
    ];
  });

  function versionMoreOptions(version: Api.Library.Version): DropdownOption[] {
    const items: DropdownOption[] = [];

    if (
      options.canEditDocument.value &&
      version.id !== options.documentDetail.value?.current_version_id &&
      version.status === 'ready'
    ) {
      items.push({ label: '设为当前版本', key: 'current' });
    }

    if (options.canImportToLedger.value) {
      items.push({
        label: '从这一版导入台账',
        key: 'import',
        disabled: version.status !== 'ready'
      });
    }

    if (options.canEditDocument.value) {
      items.push(
        { label: '重新处理', key: 'reprocess' },
        { label: '拆分为独立资料', key: 'split' }
      );
    }

    return items;
  }

  function handleVersionMore(key: string | number, version: Api.Library.Version) {
    if (key === 'current') {
      requestSetCurrent(version);
    } else if (key === 'import') {
      importToLedger(version);
    } else if (key === 'reprocess') {
      requestReprocess(version);
    } else if (key === 'split') {
      requestSplit(version);
    }
  }

  function preview(versionId?: number | null) {
    previewVersionId.value = versionId ?? currentVersion.value?.id ?? null;
    previewVisible.value = true;
  }

  function download(version?: Api.Library.Version | null) {
    const target = version ?? currentVersion.value;
    if (target) void downloadLibraryVersion(target.id);
  }

  function openUpload() {
    if (options.canUploadVersion.value) uploadVisible.value = true;
  }

  function openEdit() {
    if (options.canEditDocument.value && options.documentDetail.value) editVisible.value = true;
  }

  function requestSetCurrent(version: Api.Library.Version) {
    if (!options.canEditDocument.value) return;
    if (version.id === currentVersion.value?.id || actionPending.value) return;

    window.$dialog?.warning({
      title: '切换当前版本',
      content: `确认将 V${version.version_no}「${version.original_filename}」设为当前版本？新检索和记录关联会默认使用这一版，已有记录仍固定引用原版本。`,
      positiveText: '设为当前',
      negativeText: '取消',
      onPositiveClick: async () => {
        actionPending.value = version.id;
        try {
          const { error } = await setCurrentLibraryVersion(options.documentId.value, version.id);
          if (error) return;
          window.$message?.success(`当前版本已切换为 V${version.version_no}`);
          await options.reload();
        } finally {
          actionPending.value = null;
        }
      }
    });
  }

  function requestReprocess(version: Api.Library.Version) {
    if (!options.canEditDocument.value) return;

    window.$dialog?.warning({
      title: '重新处理版本',
      content: `将重新执行转换、OCR 和索引：V${version.version_no}。已有台账引用不会改变。`,
      positiveText: '重新处理',
      negativeText: '取消',
      onPositiveClick: async () => {
        actionPending.value = version.id;
        try {
          const { error } = await reprocessLibraryVersion(options.documentId.value, version.id);
          if (error) return;
          window.$message?.success('已加入后台处理队列');
          await options.reload();
        } finally {
          actionPending.value = null;
        }
      }
    });
  }

  function requestSplit(version: Api.Library.Version) {
    if (!options.canEditDocument.value) return;

    window.$dialog?.warning({
      title: '拆分为独立资料',
      content: `确认将 V${version.version_no} 从「${options.documentDetail.value?.title ?? '当前资料'}」拆出，成为一份独立资料？已有台账引用会改指向拆出的版本。`,
      positiveText: '拆分版本',
      negativeText: '取消',
      positiveButtonProps: { type: 'error' },
      onPositiveClick: async () => {
        actionPending.value = version.id;
        try {
          const { data, error } = await splitLibraryVersion(options.documentId.value, version.id);
          if (error || !data) return;
          window.$message?.success('版本已拆分为独立资料');
          await router.push({ name: 'library_document', params: { id: data.id } });
        } finally {
          actionPending.value = null;
        }
      }
    });
  }

  function requestRecycle() {
    if (!options.canRemoveDocument.value || !options.documentDetail.value) return;

    window.$dialog?.warning({
      title: '移入回收站',
      content: `确认将「${options.documentDetail.value.title}」移入回收站？台账记录不会删除，资料关联仍在回收站保留。`,
      positiveText: '移入回收站',
      negativeText: '取消',
      onPositiveClick: async () => {
        if (!options.documentDetail.value) return;
        const { error } = await deleteLibraryDocument(options.documentDetail.value.id);
        if (error) return;
        window.$message?.success('已移入回收站');
        await router.push({ name: 'library_documents' });
      }
    });
  }

  function requestRestore() {
    if (!options.canEditDocument.value || !options.documentDetail.value) return;

    window.$dialog?.warning({
      title: '恢复资料',
      content: `确认恢复「${options.documentDetail.value.title}」？`,
      positiveText: '恢复资料',
      negativeText: '取消',
      onPositiveClick: async () => {
        if (!options.documentDetail.value) return;
        const { error } = await restoreLibraryDocument(options.documentDetail.value.id);
        if (error) return;
        window.$message?.success('资料已恢复');
        await options.reload();
      }
    });
  }

  function importToLedger(version?: Api.Library.Version | null) {
    const target = version ?? currentVersion.value;
    if (
      !options.canImportToLedger.value ||
      !target ||
      !options.documentDetail.value ||
      creatingImport.value
    ) {
      return;
    }

    window.$dialog?.warning({
      title: '导入到记录台账',
      content: `确认从「${options.documentDetail.value.title}」V${target.version_no} 创建导入任务？解析会进入后台队列，完成后可逐条核对再生成记录；来源会固定在这一版。`,
      positiveText: '继续导入',
      negativeText: '取消',
      onPositiveClick: async () => {
        creatingImport.value = true;
        try {
          const { data, error } = await createLibraryImportTasks({
            version_ids: [target.id],
            mode: 'auto',
            project_id: options.documentDetail.value?.project_id ?? null,
            create_worklogs: true
          });
          if (error || !data) return;

          window.$message?.success('导入任务已创建，解析完成后可继续核对');
          const task = data.tasks[0];
          await router.push({
            name: 'library_imports',
            query: {
              batch_id: data.batch_id,
              ...(task ? { task_id: String(task.id) } : {})
            }
          });
        } finally {
          creatingImport.value = false;
        }
      }
    });
  }

  function handleHeroMore(key: string | number) {
    if (key === 'merge') {
      mergeVisible.value = true;
    } else if (key === 'recycle') {
      requestRecycle();
    }
  }

  function handleMerged(id: number) {
    void router.push({ name: 'library_document', params: { id } });
  }

  function openItem(item?: Api.Library.LinkedItem | null) {
    if (item) void router.push({ name: 'ledger_item', params: { id: item.id } });
  }

  return {
    previewVisible,
    previewVersionId,
    editVisible,
    mergeVisible,
    uploadVisible,
    actionPending,
    creatingImport,
    heroMoreOptions,
    versionMoreOptions,
    handleVersionMore,
    preview,
    download,
    openUpload,
    openEdit,
    requestSetCurrent,
    requestReprocess,
    requestSplit,
    requestRecycle,
    requestRestore,
    importToLedger,
    handleHeroMore,
    handleMerged,
    openItem
  };
}
