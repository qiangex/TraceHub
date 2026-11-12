<script setup lang="ts">
defineOptions({
  name: 'ItemDrawerFollowupPane'
});

defineProps<{ item: Api.Item.Detail }>();
</script>

<template>
  <section
    id="item-drawer-pane-followup"
    class="item-drawer__pane"
    role="tabpanel"
    aria-labelledby="item-drawer-tab-followup"
  >
    <section class="item-drawer__section">
      <div class="item-drawer__section-head">
        <h3>跟进记录</h3>
        <span>{{ item.logs.length }} 条</span>
      </div>
      <div v-if="item.logs.length" class="item-drawer__timeline">
        <ItemTimeline :logs="item.logs" />
      </div>
      <div v-else class="item-drawer__empty-state">
        <SvgIcon icon="mdi:timeline-clock-outline" />
        <span>暂无跟进记录</span>
      </div>
    </section>
  </section>
</template>

<style scoped>
.item-drawer__timeline {
  border: 1px solid var(--th-line);
  border-radius: 9px;
  padding: 12px;
}
</style>
