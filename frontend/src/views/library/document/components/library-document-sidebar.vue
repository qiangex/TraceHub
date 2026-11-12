<script setup lang="ts">
import {
  formatFileSize,
  formatLocator,
  libraryRelationLabel
} from '@/constants/library';
import { formatDateTime } from '@/utils/common';
import { VERSION_STATUS_LABELS } from '../modules/document-labels';

defineOptions({ name: 'LibraryDocumentSidebar' });

defineProps<{
  currentVersion?: Api.Library.Version | null;
  links: Api.Library.Link[];
  canImportToLedger: boolean;
  creatingImport: boolean;
}>();

const emit = defineEmits<{
  preview: [versionId: number];
  download: [version: Api.Library.Version];
  importVersion: [version: Api.Library.Version];
  openItem: [item: Api.Library.LinkedItem];
}>();
</script>

<template>
  <aside class="library-rail">
    <section class="card library-section current-card">
      <div class="library-section__head">
        <h2>当前版本</h2>
      </div>
      <template v-if="currentVersion">
        <div class="current-version-summary">
          <span class="current-version-badge">V{{ currentVersion.version_no }}</span>
          <div class="current-version-copy">
            <p class="current-version-file">{{ currentVersion.original_filename }}</p>
            <p class="current-version-meta">
              {{ formatFileSize(currentVersion.size) }}
              · {{ VERSION_STATUS_LABELS[currentVersion.status] ?? currentVersion.status }}
              · {{ formatDateTime(currentVersion.created_at) }}
            </p>
          </div>
        </div>
        <div class="current-actions">
          <NButton size="small" type="primary" @click="emit('preview', currentVersion.id)">
            <template #icon><SvgIcon icon="mdi:eye-outline" /></template>
            在线预览
          </NButton>
          <NButton size="small" @click="emit('download', currentVersion)">下载原文件</NButton>
          <NButton
            v-if="canImportToLedger"
            class="current-actions__wide"
            size="small"
            secondary
            type="primary"
            :loading="creatingImport"
            @click="emit('importVersion', currentVersion)"
          >
            <template #icon><SvgIcon icon="mdi:database-arrow-right-outline" /></template>
            导入到记录台账
          </NButton>
        </div>
      </template>
      <div v-else class="library-empty">还没有可用版本。</div>
    </section>

    <section id="library-links" class="card library-section scroll-mt-16px">
      <div class="library-section__head">
        <h2>关联台账</h2>
        <span class="text-11px text-muted">{{ links.length }}</span>
      </div>

      <div v-if="!links.length" class="library-empty">
        这份资料还没有被台账记录引用。可以从某一版直接导入，或到记录详情里关联。
      </div>
      <ul v-else class="link-list">
        <li v-for="link in links" :key="link.id">
          <button type="button" @click="link.item && emit('openItem', link.item)">
            <span class="link-code">{{ link.item?.code ?? `#${link.item_id}` }}</span>
            <strong>{{ link.item?.title ?? '已删除记录' }}</strong>
            <small>
              V{{ link.version?.version_no ?? '?' }} · {{ libraryRelationLabel(link.relation_type) }}
              <template v-if="formatLocator(link.locator)"> · {{ formatLocator(link.locator) }}</template>
            </small>
          </button>
        </li>
      </ul>
    </section>
  </aside>
</template>
