export type ProjectStatus = 'active' | 'archived';

export const PROJECT_STATUS_OPTIONS: { label: string; value: ProjectStatus }[] = [
  { label: '进行中', value: 'active' },
  { label: '已归档', value: 'archived' }
];

export function projectStatusOf(status: string | null | undefined): ProjectStatus {
  return status === 'archived' ? 'archived' : 'active';
}

export function projectStatusLabel(status: string | null | undefined) {
  return projectStatusOf(status) === 'archived' ? '已归档' : '进行中';
}
