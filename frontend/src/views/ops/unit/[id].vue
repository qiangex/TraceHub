<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useBoolean, useLoading } from '@sa/hooks';
import {
  cancelOpsDeleteRequest,
  deleteOpsUnit,
  fetchOpsAttachments,
  fetchOpsDatabases,
  fetchOpsDeployments,
  fetchOpsServers,
  fetchOpsUnitDetail,
  purgeOpsUnits,
  restoreOpsUnit
} from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import { useQueryEnum } from '@/hooks/common/route-query';
import { OPS_MENU_KEYS } from '@/constants/menu-access';
import {
  PERM_OPS_CHANGE_VIEW,
  PERM_OPS_UNIT_DELETE_APPROVE,
  PERM_OPS_UNIT_EDIT,
  PERM_OPS_UNIT_LOCK,
  PERM_OPS_UNIT_PURGE,
  PERM_OPS_UNIT_REMOVE,
  PERM_OPS_UNIT_RESTORE
} from '@/constants/permissions';
import { OPS_UNIT_STATUSES } from '@/constants/ops';
import { formatDateTime } from '@/utils/common';
import { colorOf, labelOf } from '@/utils/option';
import { opsRemainingDays } from '@/utils/ops';
import { opsChangedBus } from '@/utils/event-bus';
import OpsDeleteRequestDialog from '@/components/custom/ops-delete-request-dialog.vue';
import OpsUnitFormDialog from '@/components/custom/ops-unit-form-dialog.vue';
import OpsUnitAttachmentPanel from './components/ops-unit-attachment-panel.vue';
import OpsUnitChangePanel from './components/ops-unit-change-panel.vue';
import OpsUnitCopyDialog from './components/ops-unit-copy-dialog.vue';
import OpsUnitDatabasePanel from './components/ops-unit-database-panel.vue';
import OpsUnitDeploymentPanel from './components/ops-unit-deployment-panel.vue';
import OpsUnitLockDialog from './components/ops-unit-lock-dialog.vue';
import OpsUnitOverviewPanel from './components/ops-unit-overview-panel.vue';
import OpsUnitReviewDialog from './components/ops-unit-review-dialog.vue';
import OpsUnitServerPanel from './components/ops-unit-server-panel.vue';

const DETAIL_TABS = ['overview', 'servers', 'deployments', 'databases', 'attachments', 'changes'] as const;

/**
 * 运维档案详情：单位资料、服务器、程序部署、数据库、附件和变更时间线。
 * 待审批时冻结编辑，回收站状态只保留恢复、彻底删除和只读查看。
 */
const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();
const metaStore = useMetaStore();
const { hasAuth, hasMenuAccess } = useAuth();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();
const { bool: requestVisible, setTrue: openRequest } = useBoolean();
const { bool: lockVisible, setTrue: openLockDialog } = useBoolean();
const { bool: reviewVisible, setTrue: openReviewDialog } = useBoolean();
const { bool: copyVisible, setTrue: openCopyDialog } = useBoolean();

const unit = ref<Api.Ops.UnitDetail | null>(null);
const loadError = ref<'not-found' | 'error' | null>(null);
const activeTab = useQueryEnum('tab', DETAIL_TABS, 'overview');
const lockMode = ref<'lock' | 'unlock'>('lock');
const reviewMode = ref<'approve' | 'reject'>('approve');
let requestSequence = 0;

const unitId = computed(() => Number(route.params.id));
const currentUserId = computed(() => Number(authStore.userInfo.userId));
const isCreator = computed(() => unit.value?.created_by_id === currentUserId.value);
const isPending = computed(() => Boolean(unit.value?.delete_requested_at));
const isDeleted = computed(() => Boolean(unit.value?.deleted_at));
const isFrozen = computed(() => isPending.value || isDeleted.value);
const pendingRequest = computed(() => unit.value?.pending_delete_request ?? null);
const remainingDays = computed(() => opsRemainingDays(unit.value?.purge_after));
const unitStatusColor = computed(() =>
  unit.value ? colorOf(OPS_UNIT_STATUSES, unit.value.status) : 'var(--th-muted)'
);

const serverSection = createSection(fetchOpsServers);
const deploymentSection = createSection(fetchOpsDeployments);
const databaseSection = createSection(fetchOpsDatabases);
const attachmentSection = createSection(fetchOpsAttachments);
const sections = [serverSection, deploymentSection, databaseSection, attachmentSection];
const { rows: servers, state: serverState } = serverSection;
const { rows: deployments } = deploymentSection;
const { rows: databases } = databaseSection;
const { rows: attachments, state: attachmentState } = attachmentSection;
const relatedSections = [serverSection, deploymentSection, databaseSection];
const relatedError = computed(() => relatedSections.some(section => section.state.value === 'error'));
const relatedReady = computed(() => relatedSections.every(section => section.state.value === 'ready'));
const canCopy = computed(() => relatedReady.value && attachmentState.value === 'ready');

const activeServerCount = computed(() => unit.value?.server_count ?? 0);
const activeDeploymentCount = computed(() => unit.value?.deployment_count ?? 0);
const activeDatabaseCount = computed(() => unit.value?.database_count ?? 0);
const activeAttachmentCount = computed(() =>
  attachmentState.value === 'ready' ? attachments.value.filter(item => !item.deleted_at).length : '—'
);

const canApproveDelete = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_DELETE_APPROVE)
);
const canEditUnit = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_EDIT) && !isFrozen.value
);
const canRemoveUnit = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_UNIT_REMOVE) &&
    !isFrozen.value &&
    (!unit.value?.is_locked || isCreator.value || canApproveDelete.value)
);
const canLockUnit = computed(() => {
  if (!hasMenuAccess(OPS_MENU_KEYS) || !hasAuth(PERM_OPS_UNIT_LOCK) || isFrozen.value || !unit.value) {
    return false;
  }
  return unit.value.is_locked ? isCreator.value || canApproveDelete.value : isCreator.value;
});
const canRestoreUnit = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_RESTORE) && isDeleted.value
);
const canPurgeUnit = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_PURGE) && isDeleted.value
);
const canWithdrawRequest = computed(
  () => isPending.value && pendingRequest.value?.requester_id === currentUserId.value
);
const canViewChanges = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_CHANGE_VIEW)
);
const forceUnlock = computed(
  () => lockMode.value === 'unlock' && Boolean(unit.value?.is_locked) && !isCreator.value
);
const deleteActionLabel = computed(() => (unit.value?.is_locked ? '申请删除' : '删除'));

function createSection<T>(fetchRows: (id: number, deleted: boolean) => Promise<{ data: T[] | null; error: unknown }>) {
  const rows = shallowRef<T[]>([]);
  const state = ref<'idle' | 'loading' | 'ready' | 'error'>('idle');
  let sequence = 0;

  async function loadRows(id = unitId.value) {
    if (state.value === 'loading') return;
    const request = ++sequence;
    state.value = 'loading';
    const result = await fetchRows(id, true);
    if (request !== sequence || id !== unitId.value) return;
    if (result.error) {
      state.value = 'error';
      return;
    }
    rows.value = result.data ?? [];
    state.value = 'ready';
  }

  function reset() {
    sequence += 1;
    state.value = 'idle';
    rows.value = [];
  }

  return { rows, state, load: loadRows, reset };
}

function retryRelated() {
  for (const section of relatedSections) {
    if (section.state.value === 'error') void section.load();
  }
}

async function load() {
  const sequence = ++requestSequence;
  const id = unitId.value;
  loadError.value = null;

  if (!Number.isInteger(id) || id <= 0) {
    unit.value = null;
    loadError.value = 'not-found';
    endLoading();
    return;
  }

  startLoading();
  try {
    const detail = await fetchOpsUnitDetail(id, true);
    if (sequence !== requestSequence) return;

    if (detail.error || !detail.data) {
      unit.value = null;
      loadError.value = detail.response?.status === 404 ? 'not-found' : 'error';
      return;
    }

    unit.value = detail.data;
    for (const section of sections) void section.load(id);

    if (!canViewChanges.value && activeTab.value === 'changes') {
      activeTab.value = 'overview';
    }
  } finally {
    if (sequence === requestSequence) endLoading();
  }
}

function backToList() {
  router.push({ name: 'ops_units' });
}

function editUnit() {
  openForm();
}

function changeLock() {
  if (!unit.value) return;
  lockMode.value = unit.value.is_locked ? 'unlock' : 'lock';
  openLockDialog();
}

function requestDelete() {
  if (!unit.value) return;
  openRequest();
}

function removeUnit() {
  const target = unit.value;
  if (!target) return;

  if (target.is_locked) {
    requestDelete();
    return;
  }

  window.$dialog?.warning({
    title: '删除运维单位',
    content: `确认将「${target.name}」及其关联数据移入回收站？可在保留期内恢复。`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteOpsUnit(target.id);
      if (error) return;
      window.$message?.success('单位已移入回收站');
      router.push({ name: 'ops_units' });
    }
  });
}

function restoreUnit() {
  const target = unit.value;
  if (!target) return;

  window.$dialog?.warning({
    title: '恢复运维单位',
    content: `确认从回收站恢复「${target.name}」？恢复后保留期计时会清除。`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await restoreOpsUnit(target.id);
      if (error) return;
      window.$message?.success('单位已恢复');
      await load();
    }
  });
}

function purgeUnit() {
  const target = unit.value;
  if (!target) return;

  window.$dialog?.error({
    title: '彻底删除运维单位',
    content: `此操作不可恢复。确认永久删除「${target.name}」及其服务器、程序、数据库、附件和变更记录，并生成删除凭证？`,
    positiveText: '确认彻底删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await purgeOpsUnits({ ids: [target.id] });
      if (error) return;
      window.$message?.success('已彻底删除并生成删除凭证');
      router.push({ name: 'ops_units' });
    }
  });
}

function withdrawRequest() {
  const request = pendingRequest.value;
  if (!request) return;

  window.$dialog?.warning({
    title: '撤回删除申请',
    content: '确认撤回本次删除申请？单位会解除冻结并保持锁定。',
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await cancelOpsDeleteRequest(request.id, {});
      if (error) return;
      window.$message?.success('删除申请已撤回');
      opsChangedBus.emit(request.unit_id);
      await load();
    }
  });
}

function reviewDelete(mode: 'approve' | 'reject') {
  reviewMode.value = mode;
  openReviewDialog();
}

watch(unitId, () => {
  unit.value = null;
  loadError.value = null;
  activeTab.value = 'overview';
  for (const section of sections) section.reset();
  void load();
});

onMounted(() => {
  metaStore.load();
  void load();
});
</script>

<template>
  <NSpin :show="loading">
    <PageError
      v-if="loadError"
      :title="loadError === 'not-found' ? '运维单位不存在或不可访问' : '运维档案加载失败'"
      :message="
        loadError === 'not-found'
          ? '该单位可能已被删除，或不在你的数据范围内。'
          : '请检查网络连接或后端服务后重试。'
      "
      :retry-text="loadError === 'not-found' ? '重新加载' : '重试'"
      :tone="loadError === 'not-found' ? 'warning' : 'danger'"
      @retry="load"
    >
      <NButton size="small" @click="backToList">返回运维档案</NButton>
    </PageError>

    <div
      v-else-if="unit"
      class="ops-unit-page"
      :class="{ 'is-pending': isPending, 'is-deleted': isDeleted }"
    >
      <header class="card ops-unit-hero">
        <div class="ops-unit-hero__head">
          <div class="ops-unit-identity">
            <div class="ops-unit-eyebrow">
              <span class="ops-unit-code">{{ unit.code || '-' }}</span>
              <span
                class="ops-unit-status"
                :style="{ color: unitStatusColor, background: `${unitStatusColor}16` }"
              >
                {{ labelOf(OPS_UNIT_STATUSES, unit.status) }}
              </span>
              <NTag v-if="unit.is_locked" size="small" type="warning" :bordered="false">
                <template #icon><SvgIcon icon="mdi:lock-outline" /></template>
                已锁定
              </NTag>
              <NTag v-if="isPending" size="small" type="error" :bordered="false">待管理员确认删除</NTag>
              <NTag v-if="isDeleted" size="small" :bordered="false">回收站</NTag>
            </div>
            <h1>{{ unit.name }}</h1>
            <div class="ops-unit-meta">
              <span><SvgIcon icon="mdi:sitemap-outline" />{{ unit.dept_name ?? '未归属部门' }}</span>
              <span><SvgIcon icon="mdi:account-outline" />{{ unit.owner?.display_name ?? '未指定负责人' }}</span>
              <span><SvgIcon icon="mdi:account-check-outline" />{{ unit.creator?.display_name ?? '-' }} 创建</span>
              <span><SvgIcon icon="mdi:clock-outline" />{{ formatDateTime(unit.updated_at) }} 更新</span>
            </div>
          </div>

          <div class="ops-unit-actions">
            <NButton size="small" quaternary @click="backToList">
              <template #icon><SvgIcon icon="mdi:chevron-left" /></template>
              返回
            </NButton>
            <NButton size="small" quaternary :disabled="!canCopy" @click="openCopyDialog">
              <template #icon><SvgIcon icon="mdi:content-copy" /></template>
              复制信息
            </NButton>
            <NButton v-if="canEditUnit" size="small" @click="editUnit">
              <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
              编辑
            </NButton>
            <NButton v-if="canLockUnit" size="small" :type="unit.is_locked ? 'primary' : 'warning'" secondary @click="changeLock">
              <template #icon><SvgIcon icon="mdi:lock-outline" /></template>
              {{ unit.is_locked ? '解锁' : '锁定' }}
            </NButton>
            <NButton v-if="canRemoveUnit" size="small" type="error" secondary @click="removeUnit">
              <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
              {{ deleteActionLabel }}
            </NButton>
            <NButton v-if="canRestoreUnit" size="small" type="primary" @click="restoreUnit">
              <template #icon><SvgIcon icon="mdi:restore" /></template>
              恢复
            </NButton>
            <NButton v-if="canPurgeUnit" size="small" type="error" @click="purgeUnit">
              <template #icon><SvgIcon icon="mdi:delete-forever-outline" /></template>
              彻底删除
            </NButton>
          </div>
        </div>
      </header>

      <NAlert v-if="isDeleted" type="warning" :bordered="false" class="ops-unit-alert">
        <div class="ops-unit-alert__content">
          <div>
            <strong>单位在回收站中，剩余 {{ remainingDays ?? 0 }} 天</strong>
            <p>
              {{ formatDateTime(unit.deleted_at) }} 由 {{ unit.deleter?.display_name ?? '未知用户' }} 删除，
              计划于 {{ formatDateTime(unit.purge_after) }} 自动清理。
            </p>
          </div>
          <div class="ops-unit-alert__actions">
            <NButton v-if="canRestoreUnit" size="small" type="primary" @click="restoreUnit">恢复单位</NButton>
            <NButton v-if="canPurgeUnit" size="small" type="error" secondary @click="purgeUnit">彻底删除</NButton>
          </div>
        </div>
      </NAlert>

      <NAlert v-else-if="isPending" type="error" :bordered="false" class="ops-unit-alert">
        <div class="ops-unit-alert__content">
          <div>
            <strong>单位正在等待管理员确认删除，编辑和附件操作已冻结</strong>
            <p>
              {{ pendingRequest?.requester_name ?? '创建人' }} 于
              {{ formatDateTime(pendingRequest?.requested_at) }} 提交：{{ pendingRequest?.reason ?? '-' }}
            </p>
          </div>
          <div class="ops-unit-alert__actions">
            <NButton v-if="canWithdrawRequest" size="small" @click="withdrawRequest">撤回申请</NButton>
            <template v-if="canApproveDelete">
              <NButton size="small" type="primary" @click="reviewDelete('approve')">审批通过</NButton>
              <NButton size="small" type="error" secondary @click="reviewDelete('reject')">驳回</NButton>
            </template>
          </div>
        </div>
      </NAlert>

      <NAlert v-else-if="unit.is_locked" type="info" :bordered="false" class="ops-unit-alert">
        单位已锁定，普通用户不能删除单位及其关联数据，但日常编辑不受影响。
        如需删除，由创建人提交申请并经系统管理员审批。
      </NAlert>

      <section class="card ops-unit-workspace">
        <NTabs v-model:value="activeTab" type="line" class="ops-unit-tabs">
          <NTabPane name="overview">
            <template #tab>
              <span class="ops-tab-label"><SvgIcon icon="mdi:information-outline" />概览</span>
            </template>
            <OpsUnitOverviewPanel
              :unit="unit"
              :server-count="activeServerCount"
              :deployment-count="activeDeploymentCount"
              :database-count="activeDatabaseCount"
              :attachment-count="activeAttachmentCount"
            />
          </NTabPane>

          <NTabPane name="servers">
            <template #tab>
              <span class="ops-tab-label">
                <SvgIcon icon="mdi:layers-triple-outline" />服务器
                <em>{{ activeServerCount }}</em>
              </span>
            </template>
            <NAlert v-if="serverState === 'error'" type="error" :bordered="false">
              服务器加载失败。
              <NButton size="tiny" text type="primary" @click="serverSection.load()">重试</NButton>
            </NAlert>
            <NSpin v-else-if="serverState !== 'ready'" description="正在加载服务器" />
            <OpsUnitServerPanel
              v-else
              :unit-id="unit.id"
              :servers="servers"
              :unit-locked="unit.is_locked"
              :unit-pending="isPending"
              :unit-deleted="isDeleted"
              @changed="load"
            />
          </NTabPane>

          <NTabPane name="deployments">
            <template #tab>
              <span class="ops-tab-label">
                <SvgIcon icon="mdi:playlist-check" />程序部署
                <em>{{ activeDeploymentCount }}</em>
              </span>
            </template>
            <NAlert v-if="relatedError" type="error" :bordered="false">
              关联档案加载失败。
              <NButton size="tiny" text type="primary" @click="retryRelated()">重试</NButton>
            </NAlert>
            <NSpin v-else-if="!relatedReady" description="正在加载程序部署" />
            <OpsUnitDeploymentPanel
              v-else
              :deployments="deployments"
              :servers="servers"
              :databases="databases"
              :unit-locked="unit.is_locked"
              :unit-pending="isPending"
              :unit-deleted="isDeleted"
              @changed="load"
            />
          </NTabPane>

          <NTabPane name="databases">
            <template #tab>
              <span class="ops-tab-label">
                <SvgIcon icon="mdi:database-outline" />数据库
                <em>{{ activeDatabaseCount }}</em>
              </span>
            </template>
            <NAlert v-if="relatedError" type="error" :bordered="false">
              关联档案加载失败。
              <NButton size="tiny" text type="primary" @click="retryRelated()">重试</NButton>
            </NAlert>
            <NSpin v-else-if="!relatedReady" description="正在加载数据库" />
            <OpsUnitDatabasePanel
              v-else
              :unit-id="unit.id"
              :databases="databases"
              :servers="servers"
              :deployments="deployments"
              :unit-locked="unit.is_locked"
              :unit-pending="isPending"
              :unit-deleted="isDeleted"
              @changed="load"
            />
          </NTabPane>

          <NTabPane name="attachments">
            <template #tab>
              <span class="ops-tab-label">
                <SvgIcon icon="mdi:paperclip" />附件
                <em>{{ activeAttachmentCount }}</em>
              </span>
            </template>
            <NAlert v-if="attachmentState === 'error'" type="error" :bordered="false">
              附件加载失败。
              <NButton size="tiny" text type="primary" @click="attachmentSection.load()">重试</NButton>
            </NAlert>
            <NSpin v-else-if="attachmentState !== 'ready'" description="正在加载附件" />
            <OpsUnitAttachmentPanel
              v-else
              :unit-id="unit.id"
              :attachments="attachments"
              :unit-locked="unit.is_locked"
              :unit-pending="isPending"
              :unit-deleted="isDeleted"
              @changed="load"
            />
          </NTabPane>

          <NTabPane v-if="canViewChanges" name="changes">
            <template #tab>
              <span class="ops-tab-label"><SvgIcon icon="mdi:history" />变更记录</span>
            </template>
            <OpsUnitChangePanel :unit-id="unit.id" />
          </NTabPane>
        </NTabs>
      </section>

      <OpsUnitFormDialog v-if="canEditUnit" v-model:visible="formVisible" :unit="unit" @saved="load" />
      <OpsDeleteRequestDialog
        v-model:visible="requestVisible"
        :unit="unit"
        @submitted="load"
      />
      <OpsUnitLockDialog
        v-model:visible="lockVisible"
        :unit="unit"
        :mode="lockMode"
        :force-unlock="forceUnlock"
        @changed="load"
      />
      <OpsUnitReviewDialog
        v-model:visible="reviewVisible"
        :unit="unit"
        :request="pendingRequest"
        :mode="reviewMode"
        @reviewed="load"
      />
      <OpsUnitCopyDialog
        v-model:visible="copyVisible"
        :unit="unit"
        :servers="servers"
        :deployments="deployments"
        :databases="databases"
        :attachments="attachments"
      />
    </div>
  </NSpin>
</template>

<style src="@/styles/pages/ops/unit.css"></style>
