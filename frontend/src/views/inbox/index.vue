<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import dayjs from 'dayjs';
import { useBoolean, useLoading } from '@sa/hooks';
import { OPEN_STATUSES } from '@/constants/business';
import { itemChangedBus } from '@/utils/event-bus';
import { fetchItemList, fetchOverview } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';

/**
 * 待办中心：只回答"我现在该处理什么"。
 *
 * 顶部三个数字给出量级，下面按三种口径各列一段，链接都指向记录台账并带上筛选参数。
 */
interface Bucket {
  key: string;
  title: string;
  hint: string;
  query: Record<string, string>;
  items: Api.Item.ListItem[];
}

const authStore = useAuthStore();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();

const overview = ref<Api.Stats.Overview | null>(null);

const buckets = ref<Bucket[]>([
  { key: 'overdue', title: '已超期', hint: '过了截止日期还没结束', query: { view: 'overdue' }, items: [] },
  { key: 'due_today', title: '今日到期', hint: '今天该有结果', query: {}, items: [] },
  { key: 'mine', title: '我负责的', hint: '指派给我且未闭环', query: { view: 'mine' }, items: [] }
]);

const metrics = computed(() => [
  { label: '未闭环', value: overview.value?.open_total ?? 0, tone: 'primary' as const },
  { label: '已超期', value: overview.value?.overdue ?? 0, tone: 'danger' as const },
  { label: '今日到期', value: overview.value?.due_today ?? 0, tone: 'primary' as const }
]);

const isEmpty = computed(() => buckets.value.every(bucket => bucket.items.length === 0));

async function load() {
  startLoading();
  try {
    const today = dayjs().format('YYYY-MM-DD');
    const [overviewRes, overdueRes, dueTodayRes, mineRes] = await Promise.all([
      fetchOverview(),
      fetchItemList({ overdue_only: true, pageSize: 6, sort: 'due_date' }),
      fetchItemList({ due_before: today, due_after: today, pageSize: 6, sort: 'due_date' }),
      fetchItemList({
        assignee_id: Number(authStore.userInfo.userId) || null,
        status: OPEN_STATUSES,
        pageSize: 6,
        sort: '-last_activity_at'
      })
    ]);

    overview.value = overviewRes.data;
    buckets.value[0].items = overdueRes.data?.items ?? [];
    buckets.value[1].items = dueTodayRes.data?.items ?? [];
    buckets.value[2].items = mineRes.data?.items ?? [];
    // 今日到期的"查看全部"要带上具体日期，链接在渲染时才拼
    buckets.value[1].query = { due_after: today, due_before: today };
  } finally {
    endLoading();
  }
}

onMounted(load);
itemChangedBus.on(load);
</script>

<template>
  <div class="flex flex-col">
    <PageHeader title="待办中心" subtitle="与今天有关的记录，按紧要程度从上往下">
      <template #actions>
        <NButton type="primary" @click="openForm">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建记录
        </NButton>
      </template>
    </PageHeader>

    <div class="grid gap-16px sm:grid-cols-3">
      <MetricCard
        v-for="metric in metrics"
        :key="metric.label"
        :label="metric.label"
        :value="metric.value"
        :tone="metric.tone"
      />
    </div>

    <NSpin :show="loading">
      <NEmpty v-if="isEmpty && !loading" class="py-80px" description="暂时没有需要处理的记录" />

      <div v-else class="mt-16px flex flex-col gap-16px">
        <section v-for="bucket in buckets" :key="bucket.key" class="card overflow-hidden">
          <header class="flex items-baseline gap-10px border-b border-line px-20px py-14px">
            <h3 class="m-0 text-15px font-600 text-ink">{{ bucket.title }}</h3>
            <span class="text-12px text-muted">{{ bucket.hint }}</span>
            <RouterLink class="ml-auto text-12px" :to="{ name: 'ledger', query: bucket.query }">查看全部</RouterLink>
          </header>

          <p v-if="!bucket.items.length" class="m-0 py-16px text-center text-12px text-muted">没有</p>
          <div v-else class="py-6px">
            <ItemRow v-for="item in bucket.items" :key="item.id" :item="item" />
          </div>
        </section>
      </div>
    </NSpin>

    <ItemFormDialog v-model:visible="formVisible" @saved="load" />
  </div>
</template>

<style scoped></style>
