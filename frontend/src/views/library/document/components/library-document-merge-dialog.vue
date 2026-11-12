<script setup lang="ts">
import { ref, watch } from 'vue';
import { fetchLibraryVersionCandidates, mergeLibraryDocument } from '@/service/api';

defineOptions({ name: 'LibraryDocumentMergeDialog' });

const props = defineProps<{
  document: Api.Library.Detail;
}>();

const emit = defineEmits<{ merged: [id: number] }>();
const visible = defineModel<boolean>('visible', { required: true });

const candidates = ref<Api.Library.VersionCandidate[]>([]);
const detecting = ref(false);
const mergingDocumentId = ref<number | null>(null);
let requestSequence = 0;

watch(visible, show => {
  if (!show) {
    requestSequence += 1;
    candidates.value = [];
    detecting.value = false;
    return;
  }
  void loadCandidates();
});

async function loadCandidates() {
  const sequence = ++requestSequence;
  detecting.value = true;
  try {
    const { data } = await fetchLibraryVersionCandidates(props.document.id);
    if (sequence === requestSequence) candidates.value = data ?? [];
  } finally {
    if (sequence === requestSequence) detecting.value = false;
  }
}

function requestMerge(candidate: Api.Library.VersionCandidate) {
  if (mergingDocumentId.value) return;
  window.$dialog?.warning({
    title: '并入为历史版本',
    content: `确认把「${props.document.title}」整体并入「${candidate.document.title}」？当前资料的版本、台账依据和审计记录都会保留。`,
    positiveText: '确认并入',
    negativeText: '取消',
    onPositiveClick: async () => {
      mergingDocumentId.value = candidate.document.id;
      try {
        const { data, error } = await mergeLibraryDocument(props.document.id, candidate.document.id);
        if (error || !data) return;
        visible.value = false;
        window.$message?.success('资料已并入，版本关系已重新整理');
        emit('merged', data.id);
      } finally {
        mergingDocumentId.value = null;
      }
    }
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    title="版本关系检测"
    :style="{ width: 'min(720px, calc(100vw - 32px))' }"
  >
    <div class="merge-dialog">
      <p class="merge-dialog__intro">
        重新比对资料库中的其他文件。选择正确资料后，当前资料的版本、台账依据和审计记录会整体并入。
      </p>
      <div v-if="detecting" class="merge-dialog__state">
        <NSpin size="small" />
        <span>正在比对文件名、正文、结构和语义相似度…</span>
      </div>
      <div v-else-if="candidates.length" class="merge-candidate-list">
        <article v-for="candidate in candidates" :key="candidate.document.id" class="merge-candidate">
          <div class="merge-candidate__main">
            <strong>{{ candidate.document.title }}</strong>
            <span>{{ candidate.document.current_version?.original_filename ?? '暂无当前版本' }}</span>
            <small>
              {{ candidate.document.project?.name ?? '未归类项目' }} ·
              {{ candidate.document.version_count }} 个版本
            </small>
          </div>
          <div class="merge-candidate__scores">
            <span>综合 {{ Math.round(candidate.score * 100) }}%</span>
            <span>正文 {{ Math.round(candidate.content_score * 100) }}%</span>
            <span>文件名 {{ Math.round(candidate.name_score * 100) }}%</span>
          </div>
          <NButton
            size="small"
            type="primary"
            secondary
            :loading="mergingDocumentId === candidate.document.id"
            :disabled="mergingDocumentId !== null"
            @click="requestMerge(candidate)"
          >
            并入为版本
          </NButton>
        </article>
      </div>
      <div v-else class="merge-dialog__state">
        <SvgIcon icon="mdi:source-branch-check" />
        <span>没有发现需要人工确认的疑似版本。</span>
      </div>
    </div>
    <template #footer>
      <div class="flex justify-end">
        <NButton @click="visible = false">关闭</NButton>
      </div>
    </template>
  </NModal>
</template>

