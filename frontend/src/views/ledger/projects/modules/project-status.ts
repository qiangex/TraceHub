export const PROJECT_STATUS_OPTIONS: Array<{ label: string; value: Api.Project.Status }> = [
  { label: '进行中', value: 'active' },
  { label: '已归档', value: 'archived' }
];

export function projectStatusOf(status: string | null | undefined): Api.Project.Status {
  return status === 'archived' ? 'archived' : 'active';
}

export function projectStatusLabel(status: string | null | undefined) {
  return projectStatusOf(status) === 'archived' ? '已归档' : '进行中';
}
