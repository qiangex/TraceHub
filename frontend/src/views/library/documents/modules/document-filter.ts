export interface DocumentFilterState {
  keyword: string;
  project_id: number | null;
  category: string | null;
}

export function createDocumentFilters(): DocumentFilterState {
  return {
    keyword: '',
    project_id: null,
    category: null
  };
}
