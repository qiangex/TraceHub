import dayjs from 'dayjs';
import {
  OPS_DATABASE_STATUSES,
  OPS_DATABASE_TYPES,
  OPS_DEPLOYMENT_STATUSES,
  OPS_ENVIRONMENT_TYPES,
  OPS_SERVER_STATUSES,
  OPS_SERVER_TYPES,
  OPS_UNIT_STATUSES,
  OPS_UNIT_TYPES
} from '@/constants/ops';
import { formatDateTime } from '@/utils/common';
import { labelOf } from '@/utils/option';

const NAIVE_UTC_DATETIME = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/;
const COPY_INDENT = '   ';

function parseOpsDateTime(value: string) {
  if (!NAIVE_UTC_DATETIME.test(value)) return dayjs(value);
  return dayjs(`${value.replace(' ', 'T')}Z`);
}

/** 后端 UTC 时间转成日期选择器需要的本地时间戳。 */
export function opsDateTimeToTimestamp(value?: string | null): number | null {
  if (!value) return null;
  const parsed = parseOpsDateTime(value);
  return parsed.isValid() ? parsed.valueOf() : null;
}

/** 日期选择器时间戳转成后端接受的 UTC ISO 字符串。 */
export function timestampToOpsDateTime(value?: number | null): string | null {
  if (value == null) return null;
  return new Date(value).toISOString();
}

/** 回收站剩余天数；不足一天按一天展示。 */
export function opsRemainingDays(purgeAfter?: string | null): number | null {
  if (!purgeAfter) return null;
  const due = parseOpsDateTime(purgeAfter);
  if (!due.isValid()) return null;
  return Math.max(0, Math.ceil(due.diff(dayjs(), 'day', true)));
}

/** 文件大小展示。 */
export function formatOpsFileSize(size?: number | null): string {
  const bytes = Math.max(Number(size) || 0, 0);
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** 只允许明确安全的类型在浏览器内嵌预览。 */
export function isOpsPreviewType(contentType?: string | null): boolean {
  const normalized = (contentType ?? '').split(';', 1)[0].trim().toLowerCase();
  return ['image/png', 'image/jpeg', 'image/gif', 'image/webp', 'application/pdf', 'text/plain', 'text/markdown'].includes(
    normalized
  );
}

export interface OpsUnitCopyData {
  unit: Api.Ops.UnitDetail;
  servers: Api.Ops.Server[];
  deployments: Api.Ops.Deployment[];
  databases: Api.Ops.Database[];
  attachments: Api.Ops.Attachment[];
}

function copyValue(value: string | number | null | undefined, fallback = '-'): string {
  if (value === null || value === undefined) return fallback;
  const text = String(value).trim();
  return text || fallback;
}

function copyField(label: string, value: string | number | null | undefined, fallback = '-'): string {
  return `${label}：${copyValue(value, fallback)}`;
}

function copyFields(fields: Array<[string, string | number | null | undefined]>): string[] {
  return fields.map(([label, value]) => copyField(label, value));
}

function copySection(title: string, lines: string[]): string[] {
  return [`【${title}】`, ...lines, ''];
}

function referencedName<T extends { id: number; deleted_at?: string | null }>(
  map: Map<number, T>,
  id: number,
  fallbackPrefix: string,
  getName: (item: T) => string
): string {
  const item = map.get(id);
  if (!item) return `${fallbackPrefix} #${id}`;
  const name = getName(item);
  return item.deleted_at ? `${name}（已删除）` : name;
}

/** 生成可发送给同事的完整运维单位信息，不包含任何密码明文。 */
export function buildOpsUnitCopyText(data: OpsUnitCopyData): string {
  const { unit } = data;
  const activeServers = data.servers.filter(item => !item.deleted_at);
  const activeDeployments = data.deployments.filter(item => !item.deleted_at);
  const activeDatabases = data.databases.filter(item => !item.deleted_at);
  const activeAttachments = data.attachments.filter(item => !item.deleted_at);
  const serverMap = new Map(data.servers.map(item => [item.id, item]));
  const deploymentMap = new Map(data.deployments.map(item => [item.id, item]));
  const databaseMap = new Map(data.databases.map(item => [item.id, item]));
  const lines: string[] = [
    `运维单位信息：${copyValue(unit.name)}`,
    '----------------------------------------',
    copyField('单位编码', unit.code),
    copyField('最后更新', formatDateTime(unit.updated_at)),
    `档案规模：服务器 ${activeServers.length} 台 / 程序部署 ${activeDeployments.length} 套 / 数据库 ${activeDatabases.length} 套 / 附件 ${activeAttachments.length} 个`,
    ''
  ];

  lines.push(
    ...copySection('单位资料', [
      ...copyFields([
        ['单位名称', unit.name],
        ['单位简称', unit.short_name],
        ['单位类型', labelOf(OPS_UNIT_TYPES, unit.unit_type, unit.unit_type)],
        ['所属行业', unit.industry],
        ['所在区域', unit.region],
        ['单位状态', labelOf(OPS_UNIT_STATUSES, unit.status)],
        ['单位地址', unit.address],
        ['联系人', unit.contact_name],
        ['联系电话', unit.contact_phone],
        ['联系邮箱', unit.contact_email],
        ['备注', unit.remark]
      ])
    ])
  );

  const ownershipLines = copyFields([
    ['归属部门', unit.dept_name],
    ['运维负责人', unit.owner?.display_name ?? '未指定'],
    ['创建人', unit.creator?.display_name],
    ['创建时间', formatDateTime(unit.created_at)]
  ]);
  lines.push(...copySection('运维归属', ownershipLines));

  const securityLines = copyFields([['删除保护', unit.is_locked ? '已锁定' : '未锁定']]);
  if (unit.is_locked) {
    securityLines.push(
      ...copyFields([
        ['锁定人', unit.locker?.display_name],
        ['锁定时间', formatDateTime(unit.locked_at)]
      ])
    );
  }
  if (unit.deleted_at) {
    securityLines.push(
      ...copyFields([
        ['回收站状态', '已删除'],
        ['删除人', unit.deleter?.display_name],
        ['删除时间', formatDateTime(unit.deleted_at)],
        ['剩余保留', `${opsRemainingDays(unit.purge_after) ?? 0} 天`]
      ])
    );
  }
  if (unit.pending_delete_request) {
    const request = unit.pending_delete_request;
    securityLines.push(
      ...copyFields([
        ['删除申请', '待管理员确认'],
        ['申请人', request.requester_name],
        ['申请时间', formatDateTime(request.requested_at)],
        ['申请原因', request.reason]
      ])
    );
  }
  lines.push(...copySection('安全状态', securityLines));

  const serverLines = activeServers.length
    ? activeServers.flatMap((server, index) => [
        `${index + 1}. ${copyValue(server.name)}`,
        `${COPY_INDENT}环境类型：${labelOf(OPS_ENVIRONMENT_TYPES, server.environment_type)}`,
        `${COPY_INDENT}服务器类型：${labelOf(OPS_SERVER_TYPES, server.server_type, server.server_type)}`,
        `${COPY_INDENT}地址：${copyValue(server.host)}:${server.ssh_port}`,
        `${COPY_INDENT}操作系统：${copyValue(server.os)}`,
        `${COPY_INDENT}登录账号：${copyValue(server.login_username, '未填写')}`,
        `${COPY_INDENT}密码：${server.has_secret ? '已保存（不展示明文）' : '未保存'}`,
        `${COPY_INDENT}状态：${labelOf(OPS_SERVER_STATUSES, server.status)}`,
        `${COPY_INDENT}备注：${copyValue(server.remark)}`,
        `${COPY_INDENT}更新时间：${formatDateTime(server.updated_at)}`,
        ''
      ])
    : ['暂无服务器记录。', ''];
  lines.push(...copySection(`服务器（${activeServers.length} 台）`, serverLines));

  const deploymentLines = activeDeployments.length
    ? activeDeployments.flatMap((deployment, index) => {
        const serverName = referencedName(serverMap, deployment.server_id, '服务器', item => item.name);
        const databaseNames = deployment.database_ids.length
          ? deployment.database_ids.map(id => referencedName(databaseMap, id, '数据库', item => item.name)).join('、')
          : '未关联';
        return [
          `${index + 1}. ${copyValue(deployment.app_name)}${deployment.app_version ? `（${deployment.app_version}）` : ''}`,
          `${COPY_INDENT}所在服务器：${serverName}`,
          `${COPY_INDENT}安装位置：${copyValue(deployment.install_path)}`,
          `${COPY_INDENT}部署人：${copyValue(deployment.deployer_name)}`,
          `${COPY_INDENT}部署时间：${formatDateTime(deployment.deployed_at)}`,
          `${COPY_INDENT}关联数据库：${databaseNames}`,
          `${COPY_INDENT}状态：${labelOf(OPS_DEPLOYMENT_STATUSES, deployment.status)}`,
          `${COPY_INDENT}备注：${copyValue(deployment.remark)}`,
          `${COPY_INDENT}更新时间：${formatDateTime(deployment.updated_at)}`,
          ''
        ];
      })
    : ['暂无程序部署记录。', ''];
  lines.push(...copySection(`程序部署（${activeDeployments.length} 套）`, deploymentLines));

  const databaseLines = activeDatabases.length
    ? activeDatabases.flatMap((database, index) => {
        const serverName = database.server_id
          ? referencedName(serverMap, database.server_id, '服务器', item => item.name)
          : '独立 / 云数据库';
        const deploymentNames = database.deployment_ids.length
          ? database.deployment_ids
              .map(id => referencedName(deploymentMap, id, '部署', item => item.app_name))
              .join('、')
          : '未关联';
        return [
          `${index + 1}. ${copyValue(database.name)}（${labelOf(
            OPS_DATABASE_TYPES,
            database.db_type,
            database.db_type
          )}${database.version ? ` ${database.version}` : ''}）`,
          `${COPY_INDENT}连接地址：${copyValue(database.host)}:${database.port}`,
          `${COPY_INDENT}数据库名：${copyValue(database.database_name)}`,
          `${COPY_INDENT}登录账号：${copyValue(database.username, '未填写')}`,
          `${COPY_INDENT}密码：${database.has_secret ? '已保存（不展示明文）' : '未保存'}`,
          `${COPY_INDENT}所在服务器：${serverName}`,
          `${COPY_INDENT}用途：${copyValue(database.purpose)}`,
          `${COPY_INDENT}备份策略：${copyValue(database.backup_policy)}`,
          `${COPY_INDENT}最近备份：${formatDateTime(database.last_backup_at)}`,
          `${COPY_INDENT}关联部署：${deploymentNames}`,
          `${COPY_INDENT}状态：${labelOf(OPS_DATABASE_STATUSES, database.status)}`,
          `${COPY_INDENT}备注：${copyValue(database.remark)}`,
          `${COPY_INDENT}更新时间：${formatDateTime(database.updated_at)}`,
          ''
        ];
      })
    : ['暂无数据库记录。', ''];
  lines.push(...copySection(`数据库（${activeDatabases.length} 套）`, databaseLines));

  const attachmentLines = activeAttachments.length
    ? activeAttachments.flatMap((attachment, index) => [
        `${index + 1}. ${copyValue(attachment.filename)}`,
        `${COPY_INDENT}大小：${formatOpsFileSize(attachment.size)}`,
        `${COPY_INDENT}类型：${copyValue(attachment.content_type, '未知类型')}`,
        `${COPY_INDENT}上传人：${copyValue(attachment.uploader?.display_name, '未知上传人')}`,
        `${COPY_INDENT}上传时间：${formatDateTime(attachment.created_at)}`,
        ''
      ])
    : ['暂无附件记录。', ''];
  lines.push(...copySection(`附件（${activeAttachments.length} 个）`, attachmentLines));

  lines.push('说明：以上仅包含未删除记录，服务器和数据库密码不展示明文。');

  return lines.join('\n');
}
