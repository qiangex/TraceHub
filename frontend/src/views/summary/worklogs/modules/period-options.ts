export type WorklogPeriodMode = 'this_month' | 'last_month' | 'last_three_months' | 'custom' | 'all';

export const WORKLOG_PERIOD_OPTIONS: Array<{ label: string; value: WorklogPeriodMode }> = [
  { label: '本月', value: 'this_month' },
  { label: '上月', value: 'last_month' },
  { label: '近三个月', value: 'last_three_months' },
  { label: '自定义', value: 'custom' },
  { label: '全部时间', value: 'all' }
];
