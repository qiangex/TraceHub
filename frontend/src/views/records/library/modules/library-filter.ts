export interface LibraryFilterState {
  keyword: string;
  project_id: number | null;
  category: string | null;
}

export function createLibraryFilters(): LibraryFilterState {
  return {
    keyword: '',
    project_id: null,
    category: null
  };
}
