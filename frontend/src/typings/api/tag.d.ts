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

    interface Payload {
      name?: string;
      color?: string;
    }
  }
}
