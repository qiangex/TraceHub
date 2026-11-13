declare namespace Api {
  /**
   * namespace Ops
   *
   * backend api module: "ops"
   */
  namespace Ops {
    type UnitStatus = 'active' | 'maintenance' | 'inactive';
    type EnvironmentType = 'production' | 'staging' | 'test' | 'development';
    type ServerStatus = 'running' | 'maintenance' | 'offline' | 'retired';
    type DeploymentStatus = 'running' | 'stopped' | 'abnormal' | 'archived';
    type DatabaseStatus = 'running' | 'maintenance' | 'offline' | 'retired';
    type DeleteRequestStatus = 'pending' | 'approved' | 'rejected' | 'cancelled';

    /** 被运维单位列表行。 */
    interface UnitBrief {
      id: number;
      code?: string | null;
      name: string;
      short_name?: string | null;
      unit_type: string;
      industry?: string | null;
      region?: string | null;
      status: UnitStatus;
      dept_id: number;
      dept_name?: string | null;
      owner?: Api.User.Brief | null;
      created_by_id?: number | null;
      is_locked: boolean;
      locked_at?: string | null;
      delete_requested_at?: string | null;
      deleted_at?: string | null;
      purge_after?: string | null;
      server_count: number;
      deployment_count: number;
      database_count: number;
      created_at: string;
      updated_at: string;
    }

    interface DeleteRequest {
      id: number;
      unit_id: number;
      unit_code?: string | null;
      unit_name?: string | null;
      requester_id?: number | null;
      requester_name: string;
      reason: string;
      status: DeleteRequestStatus;
      reviewer_id?: number | null;
      reviewer_name?: string | null;
      reviewed_at?: string | null;
      review_note?: string | null;
      requester_read_at?: string | null;
      is_self_approved: boolean;
      requested_at: string;
    }

    /** 被运维单位详情。 */
    interface UnitDetail extends UnitBrief {
      contact_name?: string | null;
      contact_phone?: string | null;
      contact_email?: string | null;
      address?: string | null;
      remark?: string | null;
      creator?: Api.User.Brief | null;
      locked_by_id?: number | null;
      locker?: Api.User.Brief | null;
      deleted_by_id?: number | null;
      deleter?: Api.User.Brief | null;
      pending_delete_request?: DeleteRequest | null;
    }

    interface UnitCreatePayload {
      code?: string | null;
      name: string;
      short_name?: string | null;
      unit_type?: string;
      industry?: string | null;
      region?: string | null;
      status?: UnitStatus;
      dept_id?: number | null;
      owner_id?: number | null;
      contact_name?: string | null;
      contact_phone?: string | null;
      contact_email?: string | null;
      address?: string | null;
      remark?: string | null;
    }

    type UnitUpdatePayload = Partial<UnitCreatePayload>;

    interface UnitFilters {
      keyword?: string;
      dept_id?: number | null;
      owner_id?: number | null;
      status?: UnitStatus | null;
      environment_type?: EnvironmentType | null;
      database_type?: string | null;
      locked?: boolean | null;
      deleted?: boolean;
      pending_delete?: boolean;
      sort?: string;
      page?: number;
      pageSize?: number;
    }

    interface LockPayload {
      reason?: string | null;
    }

    interface Server {
      id: number;
      unit_id: number;
      name: string;
      environment_type: EnvironmentType;
      server_type: string;
      host: string;
      ssh_port: number;
      os?: string | null;
      login_username?: string | null;
      has_secret: boolean;
      secret_masked?: string | null;
      secret_updated_at?: string | null;
      status: ServerStatus;
      remark?: string | null;
      deleted_at?: string | null;
      created_at: string;
      updated_at: string;
    }

    interface ServerCreatePayload {
      name: string;
      environment_type: EnvironmentType;
      server_type: string;
      host: string;
      ssh_port: number;
      os?: string | null;
      login_username?: string | null;
      secret?: string | null;
      status: ServerStatus;
      remark?: string | null;
    }

    interface ServerUpdatePayload extends Partial<ServerCreatePayload> {
      clear_secret?: boolean;
    }

    interface Deployment {
      id: number;
      unit_id: number;
      server_id: number;
      app_name: string;
      app_version?: string | null;
      install_path?: string | null;
      deployer_id?: number | null;
      deployer_name?: string | null;
      deployed_at?: string | null;
      status: DeploymentStatus;
      remark?: string | null;
      database_ids: number[];
      deleted_at?: string | null;
      created_at: string;
      updated_at: string;
    }

    interface DeploymentCreatePayload {
      app_name: string;
      app_version?: string | null;
      install_path?: string | null;
      deployer_id?: number | null;
      deployed_at?: string | null;
      status: DeploymentStatus;
      remark?: string | null;
      database_ids: number[];
    }

    type DeploymentUpdatePayload = Partial<DeploymentCreatePayload>;

    interface Database {
      id: number;
      unit_id: number;
      server_id?: number | null;
      name: string;
      db_type: string;
      host: string;
      port: number;
      database_name: string;
      username?: string | null;
      has_secret: boolean;
      secret_masked?: string | null;
      secret_updated_at?: string | null;
      version?: string | null;
      purpose?: string | null;
      backup_policy?: string | null;
      last_backup_at?: string | null;
      status: DatabaseStatus;
      remark?: string | null;
      deployment_ids: number[];
      deleted_at?: string | null;
      created_at: string;
      updated_at: string;
    }

    interface DatabaseCreatePayload {
      server_id?: number | null;
      name: string;
      db_type: string;
      host: string;
      port: number;
      database_name: string;
      username?: string | null;
      secret?: string | null;
      version?: string | null;
      purpose?: string | null;
      backup_policy?: string | null;
      last_backup_at?: string | null;
      status: DatabaseStatus;
      remark?: string | null;
      deployment_ids: number[];
    }

    interface DatabaseUpdatePayload extends Partial<DatabaseCreatePayload> {
      clear_secret?: boolean;
    }

    interface Secret {
      server_id?: number;
      database_id?: number;
      username?: string | null;
      secret: string;
    }

    interface Attachment {
      id: number;
      unit_id: number;
      filename: string;
      content_type?: string | null;
      size: number;
      sha256: string;
      uploader?: Api.User.Brief | null;
      deleted_at?: string | null;
      created_at: string;
    }

    interface ChangeLog {
      id: number;
      unit_id: number;
      entity_type: 'unit' | 'server' | 'deployment' | 'database' | 'attachment';
      entity_id: number;
      entity_label: string;
      change_group_id: string;
      action: string;
      field?: string | null;
      label?: string | null;
      old_value?: string | null;
      new_value?: string | null;
      is_secret: boolean;
      actor_id?: number | null;
      actor_name: string;
      occurred_at: string;
    }

    interface ChangeFilters {
      entity_type?: ChangeLog['entity_type'] | null;
      actor_id?: number | null;
      occurred_after?: string | null;
      occurred_before?: string | null;
      limit?: number;
    }

    interface DeleteRequestCreatePayload {
      reason: string;
    }

    interface DeleteRequestActionPayload {
      note?: string | null;
    }

    interface PurgePayload {
      ids: number[];
      purge_all?: boolean;
    }

    interface PurgeResult {
      purged: number;
      missing: number[];
    }

    interface PurgeRecord {
      id: number;
      certificate_no: string;
      unit_id_snapshot: number;
      unit_code_snapshot?: string | null;
      unit_name_snapshot: string;
      request_id_snapshot?: number | null;
      requester_id?: number | null;
      requester_name?: string | null;
      requested_at?: string | null;
      reason?: string | null;
      reviewer_id?: number | null;
      reviewer_name?: string | null;
      reviewed_at?: string | null;
      review_note?: string | null;
      is_self_approved: boolean;
      purged_by_id?: number | null;
      purged_by_name: string;
      purged_at: string;
      server_count: number;
      deployment_count: number;
      database_count: number;
      attachment_count: number;
      change_log_count: number;
    }
  }
}
