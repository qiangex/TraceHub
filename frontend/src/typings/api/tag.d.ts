declare namespace Api {
  /**
   * namespace Tag
   *
   * backend api module: "tags"
   */
  namespace Tag {
    interface ListItem {
      id: number;
      name: string;
      color: string;
    }

    interface CreatePayload {
      name: string;
      color?: string;
    }

    type UpdatePayload = Partial<CreatePayload>;
  }
}
