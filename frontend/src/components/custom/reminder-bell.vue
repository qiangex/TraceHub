<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useBoolean } from '@sa/hooks';
import { useDocumentVisibility, useEventListener, useIntervalFn } from '@vueuse/core';
import { itemChangedBus, opsChangedBus } from '@/utils/event-bus';
import {
  fetchOpsDeleteRequestNotices,
  fetchOpsDeleteRequests,
  fetchReminders,
  readOpsDeleteRequestNotice
} from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { ITEM_READ_MENU_KEYS, OPS_MENU_KEYS } from '@/constants/menu-access';
import { PERM_OPS_UNIT_DELETE_APPROVE } from '@/constants/permissions';
import { formatDateTime } from '@/utils/common';

/**
 * 顶部提醒铃。
 *
 * 记录提醒按当前状态实时计算；运维审批结果保留未读状态，点击后消除。
 * 数量为 0 时不显示角标，避免长期挂个红点让人麻木。
 */
defineOptions({
  name: 'ReminderBell'
});

const router = useRouter();
const { bool: open } = useBoolean();
const { hasAuth, hasMenuAccess } = useAuth();

const loading = ref(false);
const onlyMine = ref(true);
const summary = ref<Api.Reminder.Summary>({ total: 0, overdue: 0, due_today: 0, due_soon: 0, stale: 0 });
const items = ref<Api.Reminder.Entry[]>([]);
const opsRequests = ref<Api.Ops.DeleteRequest[]>([]);
const opsTotal = ref(0);
const opsNotices = ref<Api.Ops.DeleteRequest[]>([]);
const opsNoticeTotal = ref(0);
const documentVisibility = useDocumentVisibility();
const canViewItemReminders = computed(() => hasMenuAccess(ITEM_READ_MENU_KEYS));
const canViewOps = computed(() => hasMenuAccess(OPS_MENU_KEYS));
const canApproveOpsDelete = computed(() => hasAuth(PERM_OPS_UNIT_DELETE_APPROVE));

/** 后台刷新不需要每次都请求：聚焦、切回标签页、轮询共用同一个节流窗口。 */
const REFRESH_INTERVAL_MS = 5 * 60 * 1000;
const REFRESH_MIN_GAP_MS = 30 * 1000;
let lastLoadedAt = 0;
let loadSequence = 0;
let initialLoadDone = false;

const LEVEL_CLASS: Record<string, string> = {
  danger: 'bg-danger-soft text-danger',
  warning: 'bg-warn-soft text-warn',
  info: 'bg-primary-50 text-primary'
};

const total = computed(() => summary.value.total + opsTotal.value + opsNoticeTotal.value);
const hasAny = computed(() => total.value > 0);

async function load() {
  const sequence = ++loadSequence;
  loading.value = true;
  try {
    const reminderPromise = canViewItemReminders.value
      ? fetchReminders(onlyMine.value ? 'mine' : 'all')
      : Promise.resolve(null);
    const opsPromise =
      canViewOps.value && canApproveOpsDelete.value
        ? fetchOpsDeleteRequests({ status: 'pending', page: 1, pageSize: 5 })
        : Promise.resolve(null);
    const noticePromise = canViewOps.value
      ? fetchOpsDeleteRequestNotices(1, 5)
      : Promise.resolve(null);
    const [reminderResult, opsResult, noticeResult] = await Promise.allSettled([
      reminderPromise,
      opsPromise,
      noticePromise
    ]);

    if (sequence !== loadSequence) return;

    if (reminderResult.status === 'fulfilled' && reminderResult.value?.data) {
      summary.value = reminderResult.value.data.summary;
      items.value = reminderResult.value.data.items;
    }

    if (opsResult.status === 'fulfilled' && opsResult.value?.data) {
      opsRequests.value = opsResult.value.data.items;
      opsTotal.value = opsResult.value.data.total;
    } else {
      opsRequests.value = [];
      opsTotal.value = 0;
    }

    if (noticeResult.status === 'fulfilled' && noticeResult.value?.data) {
      opsNotices.value = noticeResult.value.data.items;
      opsNoticeTotal.value = noticeResult.value.data.total;
    } else {
      opsNotices.value = [];
      opsNoticeTotal.value = 0;
    }
    lastLoadedAt = Date.now();
  } finally {
    if (sequence === loadSequence) loading.value = false;
  }
}

function refreshIfStale() {
  if (!initialLoadDone || loading.value) return;
  if (Date.now() - lastLoadedAt < REFRESH_MIN_GAP_MS) return;
  void load();
}

async function toggleScope(value: boolean) {
  onlyMine.value = value;
  await load();
}

function openItem(reminder: Api.Reminder.Entry) {
  open.value = false;
  router.push({ name: 'ledger_item', params: { id: reminder.item.id } });
}

function openOpsRequest(request: Api.Ops.DeleteRequest) {
  open.value = false;
  router.push({ name: 'ops_unit', params: { id: request.unit_id } });
}

async function openOpsNotice(notice: Api.Ops.DeleteRequest) {
  open.value = false;
  const { error } = await readOpsDeleteRequestNotice(notice.id);
  if (!error) {
    opsNotices.value = opsNotices.value.filter(item => item.id !== notice.id);
    opsNoticeTotal.value = Math.max(0, opsNoticeTotal.value - 1);
  }
  router.push({ name: 'ops_unit', params: { id: notice.unit_id } });
}

onMounted(async () => {
  try {
    await load();
  } finally {
    initialLoadDone = true;
  }
});
// 记录有变动就重新算一次，不用等用户手动刷新
itemChangedBus.on(load);
opsChangedBus.on(load);
// 用户切回窗口或标签页时补一次，避免开着页面却看不到新的超期提醒
useEventListener(window, 'focus', refreshIfStale);
watch(documentVisibility, value => {
  if (value === 'visible') refreshIfStale();
});
useIntervalFn(() => {
  if (documentVisibility.value === 'visible') refreshIfStale();
}, REFRESH_INTERVAL_MS);
onUnmounted(() => {
  itemChangedBus.off(load);
  opsChangedBus.off(load);
});
</script>

<template>
  <NPopover v-model:show="open" trigger="click" placement="bottom-end" :width="400" :padding="0">
    <template #trigger>
      <NButton quaternary circle title="提醒" :loading="loading">
        <template #icon>
          <NBadge :value="total" :max="99" :show="hasAny" dot-type="error">
            <SvgIcon icon="mdi:bell-outline" class="text-icon" />
          </NBadge>
        </template>
      </NButton>
    </template>

    <div class="border-b border-line px-16px py-12px">
      <div class="flex items-center justify-between gap-12px">
        <strong class="text-13px text-ink">提醒</strong>
        <label
          v-if="canViewItemReminders"
          class="flex cursor-pointer items-center gap-6px text-12px text-muted"
        >
          只看我的
          <NSwitch :value="onlyMine" size="small" @update:value="toggleScope" />
        </label>
      </div>
      <div class="mt-8px flex flex-wrap gap-x-12px gap-y-4px text-12px text-muted">
        <template v-if="canViewItemReminders">
          <span :class="summary.overdue ? 'font-500 text-danger' : ''">超期 {{ summary.overdue }}</span>
          <span :class="summary.due_today ? 'font-500 text-warn' : ''">今日 {{ summary.due_today }}</span>
          <span>即将到期 {{ summary.due_soon }}</span>
          <span>停滞 {{ summary.stale }}</span>
        </template>
        <span v-if="opsNoticeTotal" class="font-500 text-danger">运维结果 {{ opsNoticeTotal }}</span>
        <span v-if="opsTotal" class="font-500 text-warn">运维待审批 {{ opsTotal }}</span>
      </div>
    </div>

    <NSpin :show="loading">
      <p v-if="!hasAny" class="m-0 py-40px text-center text-14px text-muted">没有需要关注的记录</p>
      <template v-else>
        <div v-if="opsNotices.length" class="border-b border-line px-6px py-6px">
          <div class="px-10px pb-4px pt-2px text-12px text-muted">运维档案 · 申请结果</div>
          <ul class="m-0 list-none p-0">
            <li v-for="notice in opsNotices" :key="`ops-notice-${notice.id}`">
              <button
                type="button"
                class="flex w-full cursor-pointer items-start gap-10px rd-8px px-10px py-8px text-left transition-colors hover:bg-sunken"
                @click="openOpsNotice(notice)"
              >
                <span
                  class="mt-2px shrink-0 rd px-6px text-11px leading-19px"
                  :class="
                    notice.status === 'rejected'
                      ? 'bg-danger-soft text-danger'
                      : 'bg-success/10 text-success'
                  "
                >
                  {{ notice.status === 'rejected' ? '已驳回' : '已通过' }}
                </span>
                <span class="min-w-0 flex-1">
                  <span class="block truncate text-13px text-ink">
                    {{ notice.unit_name || notice.unit_code || `单位 #${notice.unit_id}` }}
                  </span>
                  <span class="mt-2px block truncate text-12px text-muted">
                    {{ notice.reviewer_name || '管理员' }}
                    {{ notice.status === 'rejected' ? '驳回' : '通过' }}
                    · {{ formatDateTime(notice.reviewed_at) }}
                  </span>
                  <span
                    v-if="notice.review_note"
                    class="mt-2px block truncate text-11px text-muted"
                    :title="notice.review_note"
                  >
                    说明：{{ notice.review_note }}
                  </span>
                </span>
              </button>
            </li>
          </ul>
        </div>
        <div v-if="opsRequests.length" class="border-b border-line px-6px py-6px">
          <div class="px-10px pb-4px pt-2px text-12px text-muted">运维档案 · 待我审批</div>
          <ul class="m-0 list-none p-0">
            <li v-for="request in opsRequests" :key="`ops-${request.id}`">
              <button
                type="button"
                class="flex w-full cursor-pointer items-start gap-10px rd-8px px-10px py-8px text-left transition-colors hover:bg-sunken"
                :title="request.reason"
                @click="openOpsRequest(request)"
              >
                <span class="mt-2px shrink-0 rd bg-warn-soft px-6px text-11px leading-19px text-warn">运维</span>
                <span class="min-w-0 flex-1">
                  <span class="block truncate text-13px text-ink">
                    {{ request.unit_name || request.unit_code || `单位 #${request.unit_id}` }}
                  </span>
                  <span class="mt-2px block truncate text-12px text-muted">
                    {{ request.requester_name }} 申请删除 · {{ formatDateTime(request.requested_at) }}
                  </span>
                </span>
              </button>
            </li>
          </ul>
        </div>
        <ul v-if="items.length" class="m-0 max-h-360px list-none overflow-y-auto p-6px">
          <li v-for="entry in items" :key="`${entry.kind}-${entry.item.id}`">
            <button
              type="button"
              class="flex w-full cursor-pointer items-start gap-10px rd-8px px-10px py-8px text-left transition-colors hover:bg-sunken"
              @click="openItem(entry)"
            >
              <span class="mt-2px shrink-0 rd px-6px text-11px leading-19px" :class="LEVEL_CLASS[entry.level]">
                {{ entry.item.code }}
              </span>
              <span class="min-w-0 flex-1">
                <span class="block truncate text-13px text-ink">{{ entry.detail }}</span>
                <span class="mt-2px block text-12px text-muted">{{ entry.title }}</span>
              </span>
            </button>
          </li>
        </ul>
      </template>
    </NSpin>
  </NPopover>
</template>

<style scoped></style>
