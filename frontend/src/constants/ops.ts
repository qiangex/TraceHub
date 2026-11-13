import type { OptionMeta } from '@/utils/option';

export const OPS_UNIT_STATUSES: OptionMeta<Api.Ops.UnitStatus>[] = [
  { value: 'active', label: '正常', color: 'var(--th-success)' },
  { value: 'maintenance', label: '维护中', color: 'var(--th-warn)' },
  { value: 'inactive', label: '停用', color: 'var(--th-muted)' }
];

export const OPS_ENVIRONMENT_TYPES: OptionMeta<Api.Ops.EnvironmentType>[] = [
  { value: 'production', label: '生产', color: 'var(--th-danger)' },
  { value: 'staging', label: '预发', color: 'var(--th-warn)' },
  { value: 'test', label: '测试', color: 'var(--th-info)' },
  { value: 'development', label: '开发', color: 'var(--th-muted)' }
];

export const OPS_SERVER_STATUSES: OptionMeta<Api.Ops.ServerStatus>[] = [
  { value: 'running', label: '运行中', color: 'var(--th-success)' },
  { value: 'maintenance', label: '维护中', color: 'var(--th-warn)' },
  { value: 'offline', label: '离线', color: 'var(--th-danger)' },
  { value: 'retired', label: '停用', color: 'var(--th-muted)' }
];

export const OPS_DEPLOYMENT_STATUSES: OptionMeta<Api.Ops.DeploymentStatus>[] = [
  { value: 'running', label: '运行中', color: 'var(--th-success)' },
  { value: 'stopped', label: '已停止', color: 'var(--th-muted)' },
  { value: 'abnormal', label: '异常', color: 'var(--th-danger)' },
  { value: 'archived', label: '已归档', color: 'var(--th-muted)' }
];

export const OPS_DATABASE_STATUSES: OptionMeta<Api.Ops.DatabaseStatus>[] = [
  { value: 'running', label: '运行中', color: 'var(--th-success)' },
  { value: 'maintenance', label: '维护中', color: 'var(--th-warn)' },
  { value: 'offline', label: '离线', color: 'var(--th-danger)' },
  { value: 'retired', label: '停用', color: 'var(--th-muted)' }
];

export const OPS_DATABASE_TYPES = [
  { label: 'PostgreSQL', value: 'postgresql' },
  { label: 'MySQL', value: 'mysql' },
  { label: 'SQL Server', value: 'sqlserver' },
  { label: 'Oracle', value: 'oracle' },
  { label: 'Redis', value: 'redis' },
  { label: 'MongoDB', value: 'mongodb' },
  { label: '其他', value: 'other' }
];

export const OPS_UNIT_TYPES = [
  { label: '客户单位', value: 'client' },
  { label: '合作单位', value: 'partner' },
  { label: '内部单位', value: 'internal' },
  { label: '其他', value: 'other' }
];

export const OPS_SERVER_TYPES = [
  { label: '虚拟机', value: 'vm' },
  { label: '物理机', value: 'physical' },
  { label: '云主机', value: 'cloud' },
  { label: '数据库实例', value: 'database' },
  { label: '其他', value: 'other' }
];

export const OPS_UNIT_VIEWS = [
  { value: 'all', label: '全部', hint: '查看当前数据范围内的全部被运维单位' },
  { value: 'pending', label: '待我审批', hint: '锁定单位的删除申请在这里处理' },
  { value: 'trash', label: '回收站', hint: '删除的单位会在这里保留一段时间' },
  { value: 'purge', label: '删除凭证', hint: '彻底删除后保留的安全追责记录' }
] as const;

export type OpsUnitView = (typeof OPS_UNIT_VIEWS)[number]['value'];

export const OPS_ENTITY_TYPES = [
  { label: '单位', value: 'unit' },
  { label: '服务器', value: 'server' },
  { label: '程序部署', value: 'deployment' },
  { label: '数据库', value: 'database' },
  { label: '附件', value: 'attachment' }
];

export const OPS_CHANGE_ACTIONS = [
  { label: '创建', value: 'create' },
  { label: '修改', value: 'update' },
  { label: '锁定', value: 'lock' },
  { label: '解锁', value: 'unlock' },
  { label: '移入回收站', value: 'delete' },
  { label: '恢复', value: 'restore' },
  { label: '提交删除申请', value: 'delete_request' },
  { label: '审批通过删除', value: 'delete_approve' },
  { label: '驳回删除申请', value: 'delete_reject' },
  { label: '撤回删除申请', value: 'delete_cancel' },
  { label: '上传附件', value: 'attachment_add' },
  { label: '删除附件', value: 'attachment_remove' },
  { label: '恢复附件', value: 'attachment_restore' },
  { label: '查看密码', value: 'secret_view' }
];
