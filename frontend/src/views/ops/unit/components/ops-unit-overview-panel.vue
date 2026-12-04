<script setup lang="ts">
import { computed } from 'vue';
import { OPS_UNIT_STATUSES, OPS_UNIT_TYPES } from '@/constants/ops';
import { formatDateTime } from '@/utils/common';
import { colorOf, labelOf } from '@/utils/option';
import { opsRemainingDays } from '@/utils/ops';

defineOptions({
  name: 'OpsUnitOverviewPanel'
});

const props = defineProps<{
  unit: Api.Ops.UnitDetail;
  serverCount: number;
  deploymentCount: number;
  databaseCount: number;
  attachmentCount: number | '—';
}>();

const statusColor = computed(() => colorOf(OPS_UNIT_STATUSES, props.unit.status));
const remainingDays = computed(() => opsRemainingDays(props.unit.purge_after));
</script>

<template>
  <section class="ops-tab-panel">
    <header class="ops-tab-panel__head">
      <div class="ops-tab-panel__title">
        <span class="ops-tab-panel__icon"><SvgIcon icon="mdi:information-outline" /></span>
        <div>
          <h2>单位概览</h2>
          <p>被运维单位资料、我方责任归属和当前档案规模。</p>
        </div>
      </div>
    </header>

    <div class="ops-overview">
      <div class="ops-overview__stats">
        <article class="ops-stat-card">
          <span class="ops-stat-card__icon"><SvgIcon icon="mdi:layers-triple-outline" /></span>
          <div>
            <strong>{{ serverCount }}</strong>
            <span>服务器</span>
          </div>
        </article>
        <article class="ops-stat-card">
          <span class="ops-stat-card__icon"><SvgIcon icon="mdi:playlist-check" /></span>
          <div>
            <strong>{{ deploymentCount }}</strong>
            <span>程序部署</span>
          </div>
        </article>
        <article class="ops-stat-card">
          <span class="ops-stat-card__icon"><SvgIcon icon="mdi:database-outline" /></span>
          <div>
            <strong>{{ databaseCount }}</strong>
            <span>数据库</span>
          </div>
        </article>
        <article class="ops-stat-card">
          <span class="ops-stat-card__icon"><SvgIcon icon="mdi:paperclip" /></span>
          <div>
            <strong>{{ attachmentCount }}</strong>
            <span>附件</span>
          </div>
        </article>
      </div>

      <div class="ops-overview__grid">
        <article class="ops-info-card">
          <header>
            <span><SvgIcon icon="mdi:briefcase-outline" /></span>
            <h3>单位资料</h3>
          </header>
          <dl class="ops-info-grid">
            <div>
              <dt>单位编码</dt>
              <dd class="font-mono">{{ props.unit.code || '-' }}</dd>
            </div>
            <div>
              <dt>单位简称</dt>
              <dd>{{ props.unit.short_name ?? '-' }}</dd>
            </div>
            <div>
              <dt>单位类型</dt>
              <dd>{{ labelOf(OPS_UNIT_TYPES, props.unit.unit_type, props.unit.unit_type) }}</dd>
            </div>
            <div>
              <dt>所属行业</dt>
              <dd>{{ props.unit.industry ?? '-' }}</dd>
            </div>
            <div>
              <dt>所在区域</dt>
              <dd>{{ props.unit.region ?? '-' }}</dd>
            </div>
            <div>
              <dt>单位状态</dt>
              <dd>
                <span class="ops-inline-status" :style="{ color: statusColor, background: `${statusColor}14` }">
                  {{ labelOf(OPS_UNIT_STATUSES, props.unit.status) }}
                </span>
              </dd>
            </div>
            <div class="is-wide">
              <dt>单位地址</dt>
              <dd>{{ props.unit.address ?? '-' }}</dd>
            </div>
            <div>
              <dt>联系人</dt>
              <dd>{{ props.unit.contact_name ?? '-' }}</dd>
            </div>
            <div>
              <dt>联系电话</dt>
              <dd>{{ props.unit.contact_phone ?? '-' }}</dd>
            </div>
            <div class="is-wide">
              <dt>联系邮箱</dt>
              <dd>{{ props.unit.contact_email ?? '-' }}</dd>
            </div>
            <div class="is-wide">
              <dt>备注</dt>
              <dd class="leading-relaxed whitespace-pre-wrap">{{ props.unit.remark ?? '-' }}</dd>
            </div>
          </dl>
        </article>

        <article class="ops-info-card">
          <header>
            <span><SvgIcon icon="mdi:account-check-outline" /></span>
            <h3>运维归属</h3>
          </header>
          <dl class="ops-info-list">
            <div>
              <dt>归属部门</dt>
              <dd>{{ props.unit.dept_name ?? '-' }}</dd>
            </div>
            <div>
              <dt>运维负责人</dt>
              <dd>{{ props.unit.owner?.display_name ?? '未指定' }}</dd>
            </div>
            <div>
              <dt>创建人</dt>
              <dd>{{ props.unit.creator?.display_name ?? '-' }}</dd>
            </div>
            <div>
              <dt>创建时间</dt>
              <dd class="tabular-nums">{{ formatDateTime(props.unit.created_at) }}</dd>
            </div>
            <div>
              <dt>最后更新</dt>
              <dd class="tabular-nums">{{ formatDateTime(props.unit.updated_at) }}</dd>
            </div>
          </dl>
        </article>

        <article class="ops-info-card">
          <header>
            <span><SvgIcon icon="mdi:shield-lock-outline" /></span>
            <h3>安全状态</h3>
          </header>
          <dl class="ops-info-list">
            <div>
              <dt>删除保护</dt>
              <dd>{{ props.unit.is_locked ? '已锁定' : '未锁定' }}</dd>
            </div>
            <template v-if="props.unit.is_locked">
              <div>
                <dt>锁定人</dt>
                <dd>{{ props.unit.locker?.display_name ?? '-' }}</dd>
              </div>
              <div>
                <dt>锁定时间</dt>
                <dd class="tabular-nums">{{ formatDateTime(props.unit.locked_at) }}</dd>
              </div>
            </template>
            <template v-if="props.unit.deleted_at">
              <div>
                <dt>删除人</dt>
                <dd>{{ props.unit.deleter?.display_name ?? '-' }}</dd>
              </div>
              <div>
                <dt>进入回收站</dt>
                <dd class="tabular-nums">{{ formatDateTime(props.unit.deleted_at) }}</dd>
              </div>
              <div>
                <dt>剩余保留</dt>
                <dd class="text-warn">{{ remainingDays ?? 0 }} 天</dd>
              </div>
            </template>
          </dl>
          <div class="ops-security-note">
            <SvgIcon icon="mdi:shield-key-outline" />
            <span>服务器和数据库密码加密保存，列表只显示掩码；查看明文会写入审计。</span>
          </div>
        </article>
      </div>
    </div>
  </section>
</template>
