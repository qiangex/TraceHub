declare namespace Api {
  /**
   * namespace Reminder
   *
   * backend api module: "reminders"
   */
  namespace Reminder {
    type Kind = 'overdue' | 'due_today' | 'due_soon' | 'stale';

    type Level = 'danger' | 'warning' | 'info';

    interface Item {
      kind: Kind;
      level: Level;
      title: string;
      detail: string;
      item: Api.Item.ListItem;
    }

    interface Summary {
      total: number;
      overdue: number;
      due_today: number;
      due_soon: number;
      stale: number;
    }

    interface List {
      summary: Summary;
      items: Item[];
    }
  }
}
