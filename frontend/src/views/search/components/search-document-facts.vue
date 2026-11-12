<script setup lang="ts">
import { ref, watch } from 'vue';
import { formatFileSize, libraryCategoryLabel } from '@/constants/library';
import { formatDateTime } from '@/utils/common';

defineOptions({
  name: 'SearchDocumentFacts'
});

const props = defineProps<{
  document: Api.Library.Document;
  version: Api.Library.Version | null;
  currentVersionLabel: string;
}>();

const expanded = ref(true);

watch([() => props.document.id, () => props.version?.id], () => {
  expanded.value = true;
});
</script>

<template>
  <section class="search-document-facts">
    <button
      type="button"
      class="search-document-facts__toggle"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <span>资料信息</span>
      <span class="search-document-facts__summary">
        {{ libraryCategoryLabel(document.category) }} · {{ currentVersionLabel }} ·
        {{ document.version_count }} 个版本
      </span>
      <SvgIcon
        class="search-document-facts__chevron"
        :icon="expanded ? 'mdi:chevron-up' : 'mdi:chevron-down'"
      />
    </button>

    <div v-show="expanded" class="search-document-facts__body">
      <dl class="search-document-facts__grid">
        <div>
          <dt>项目</dt>
          <dd>{{ document.project?.name ?? '未归类项目' }}</dd>
        </div>
        <div>
          <dt>资料分类</dt>
          <dd>{{ libraryCategoryLabel(document.category) }}</dd>
        </div>
        <div>
          <dt>当前版本</dt>
          <dd>{{ currentVersionLabel }}</dd>
        </div>
        <div>
          <dt>版本数量</dt>
          <dd>{{ document.version_count }} 个</dd>
        </div>
        <div>
          <dt>关联记录</dt>
          <dd>{{ document.link_count }} 条</dd>
        </div>
        <div>
          <dt>上传人</dt>
          <dd>{{ document.uploader?.display_name ?? '未知' }}</dd>
        </div>
        <div>
          <dt>创建时间</dt>
          <dd class="tabular-nums">{{ formatDateTime(document.created_at) }}</dd>
        </div>
        <div>
          <dt>最后更新</dt>
          <dd class="tabular-nums">{{ formatDateTime(document.updated_at) }}</dd>
        </div>
      </dl>

      <div v-if="document.description" class="search-document-facts__description">
        <h3>资料说明</h3>
        <p>{{ document.description }}</p>
      </div>

      <div v-if="version" class="search-document-facts__file">
        <span class="search-document-facts__file-icon">
          <SvgIcon icon="mdi:file-document-outline" />
        </span>
        <div>
          <strong>{{ version.original_filename }}</strong>
          <p>
            {{ version.extension.replace('.', '').toUpperCase() }} ·
            {{ formatFileSize(version.size) }}
            <template v-if="version.uploader"> · {{ version.uploader.display_name }}</template>
          </p>
        </div>
      </div>
    </div>
  </section>
</template>

<style src="@/styles/pages/search/search-document-facts.css"></style>

