<script setup lang="ts">
import type { DropdownOption } from 'naive-ui';
import { formatFileSize } from '@/constants/library';
import { formatDateTime } from '@/utils/common';
import {
  INDEX_STATUS_LABELS,
  OCR_STATUS_LABELS,
  VERSION_STATUS_LABELS,
  versionStatusType
} from '../modules/document-labels';

defineOptions({ name: 'LibraryDocumentVersionPanel' });

defineProps<{
  versions: Api.Library.Version[];
  currentVersionId?: number | null;
  canEditDocument: boolean;
  canImportToLedger: boolean;
  actionPending: number | null;
  moreOptions: (version: Api.Library.Version) => DropdownOption[];
}>();

const emit = defineEmits<{
  preview: [versionId: number];
  download: [version: Api.Library.Version];
  versionMore: [key: string | number, version: Api.Library.Version];
}>();
</script>

<template>
  <section class="card library-section">
    <div class="library-section__head">
      <h2>版本历史</h2>
      <span class="text-11px text-muted">记录关联固定到具体版本，不随“当前版本”变化</span>
    </div>

    <div class="version-list">
      <article
        v-for="version in versions"
        :key="version.id"
        class="version-row"
        :class="{ 'version-row--current': version.id === currentVersionId }"
      >
        <div class="version-marker">
          <span>V{{ version.version_no }}</span>
          <i v-if="version.id === currentVersionId" />
        </div>
        <div class="version-main">
          <div class="flex flex-wrap items-center gap-6px">
            <strong :title="version.original_filename">{{ version.original_filename }}</strong>
            <NTag size="tiny" :type="versionStatusType(version.status)" :bordered="false">
              {{ VERSION_STATUS_LABELS[version.status] ?? version.status }}
            </NTag>
            <NTag v-if="version.id === currentVersionId" size="tiny" type="info" :bordered="false">
              当前版本
            </NTag>
          </div>
          <p class="version-note">
            {{ version.version_note || '无版本说明' }}
          </p>
          <div class="version-facts">
            <span>{{ version.extension.replace('.', '').toUpperCase() }}</span>
            <span>{{ formatFileSize(version.size) }}</span>
            <span>{{ version.uploader?.display_name ?? '未知上传人' }}</span>
            <span>{{ formatDateTime(version.created_at) }}</span>
            <span>OCR {{ OCR_STATUS_LABELS[version.ocr_status] ?? version.ocr_status }}</span>
            <span>{{ INDEX_STATUS_LABELS[version.index_status] ?? `索引 ${version.index_status}` }}</span>
          </div>
          <p v-if="version.match_score" class="version-match">
            归并判断 {{ Math.round(version.match_score * 100) }}%
          </p>
        </div>
        <div class="version-actions">
          <NButton size="tiny" @click="emit('preview', version.id)">预览</NButton>
          <NButton size="tiny" quaternary @click="emit('download', version)">下载</NButton>
          <NDropdown
            v-if="canEditDocument || canImportToLedger"
            trigger="click"
            :options="moreOptions(version)"
            @select="key => emit('versionMore', key, version)"
          >
            <NButton size="tiny" quaternary :loading="actionPending === version.id">更多</NButton>
          </NDropdown>
        </div>
      </article>
    </div>
  </section>
</template>
