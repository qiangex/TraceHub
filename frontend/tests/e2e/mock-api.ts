import type { Page, Route } from '@playwright/test';

const NOW = '2026-11-05T02:00:00';
const DEPT_ID = 1;

const MENU_ROUTE_KEYS = [
  'inbox',
  'ledger_projects',
  'ledger_items',
  'ledger_board',
  'library_documents',
  'library_imports',
  'ops_units',
  'search',
  'summary_reports',
  'summary_worklogs',
  'sys_ai_logs',
  'sys_ai_models',
  'sys_dept',
  'sys_menu',
  'sys_role',
  'sys_tag',
  'sys_user'
];

const OWNER: Api.User.Brief = {
  id: 2,
  username: 'zhangwei',
  display_name: '张伟',
  dept_id: DEPT_ID,
  dept_name: '平台工程部',
  is_active: true
};

const OTHER_OWNER: Api.User.Brief = {
  id: 3,
  username: 'lina',
  display_name: '李娜',
  dept_id: 2,
  dept_name: '研发中心',
  is_active: true
};

const CURRENT_USER: Api.Auth.CurrentUser = {
  id: 1,
  username: 'admin',
  display_name: '管理员',
  email: 'admin@example.com',
  dept_id: DEPT_ID,
  dept_name: '平台工程部',
  phone_number: null,
  job_title: '管理员',
  roles: [],
  avatar_url: null,
  is_active: true,
  login_date: null,
  remark: null,
  created_at: NOW,
  role_keys: ['admin'],
  permissions: ['*'],
  menu_route_keys: MENU_ROUTE_KEYS,
  menu_routes: []
};

const DEPTS: Api.Dept.Brief[] = [
  {
    id: 1,
    parent_id: null,
    dept_name: '平台工程部',
    status: '0',
    children: [
      {
        id: 2,
        parent_id: 1,
        dept_name: '研发中心',
        status: '0',
        children: []
      }
    ]
  }
];

function menuNode(
  input: Pick<Api.Menu.Node, 'id' | 'menu_name' | 'menu_type'> & Partial<Api.Menu.Node>
): Api.Menu.Node {
  return {
    parent_id: null,
    order_num: 0,
    path: null,
    route_name: null,
    component: null,
    query_param: null,
    is_cache: 'Y',
    visible: '0',
    status: '0',
    perms: null,
    icon: null,
    active_menu: null,
    remark: null,
    children: [],
    created_at: NOW,
    updated_at: NOW,
    ...input
  };
}

const ROLE_MENUS: Api.Menu.Node[] = [
  menuNode({
    id: 100,
    menu_name: '系统管理',
    menu_type: 'M',
    path: '/system',
    children: [
      menuNode({
        id: 101,
        parent_id: 100,
        menu_name: '角色管理',
        menu_type: 'C',
        path: '/system/role',
        route_name: 'sys_role',
        children: [
          menuNode({
            id: 102,
            parent_id: 101,
            menu_name: '分配权限',
            menu_type: 'F',
            perms: 'system:role:assign'
          }),
          menuNode({
            id: 103,
            parent_id: 101,
            menu_name: '角色修改',
            menu_type: 'F',
            perms: 'system:role:edit'
          })
        ]
      }),
      menuNode({
        id: 104,
        parent_id: 100,
        menu_name: '用户管理',
        menu_type: 'C',
        path: '/system/user',
        route_name: 'sys_user',
        children: [
          menuNode({
            id: 105,
            parent_id: 104,
            menu_name: '用户新增',
            menu_type: 'F',
            perms: 'system:user:add'
          })
        ]
      })
    ]
  })
];

const ROLES: Api.Role.ListItem[] = [
  {
    id: 1,
    role_name: '只读角色',
    role_key: 'readonly',
    role_sort: 1,
    data_scope: '5',
    menu_check_strictly: true,
    dept_check_strictly: true,
    status: '0',
    remark: null,
    user_count: 0,
    created_at: NOW,
    updated_at: NOW
  }
];

const USERS: Api.User.Brief[] = [OWNER, OTHER_OWNER];

const TAGS: Api.Tag.ListItem[] = [
  { id: 1, name: '验收', color: '#2563eb' },
  { id: 2, name: '数据', color: '#0891b2' }
];

const SEARCH_DOCUMENTS: Api.Library.DocumentHit[] = [
  {
    document: {
      id: 1,
      title: '接口规范',
      project_id: 1,
      project: null,
      dept_id: DEPT_ID,
      category: 'requirement',
      description: '接口权限校验说明。',
      uploader: OWNER,
      status: 'active',
      current_version_id: 1,
      current_version: null,
      version_count: 1,
      link_count: 0,
      import_status: 'ready',
      deleted_at: null,
      created_at: NOW,
      updated_at: NOW
    },
    version: {
      id: 1,
      document_id: 1,
      version_no: 1,
      original_filename: '接口规范.md',
      content_type: 'text/markdown',
      extension: '.md',
      size: 1024,
      sha256: 'a'.repeat(64),
      status: 'ready',
      preview_status: 'ready',
      ocr_status: 'not_needed',
      index_status: 'lexical',
      match_score: null,
      match_reason: null,
      version_note: null,
      uploader: OWNER,
      created_at: NOW,
      updated_at: NOW,
      link_count: 0
    },
    snippet: '## 权限校验\n\n接口调用失败时保留原始错误码。',
    locator: { section: '权限校验' },
    match_type: 'keyword',
    score: 0.9,
    ocr_used: false,
    duplicate_count: 1
  },
  {
    document: {
      id: 2,
      title: '借阅需求',
      project_id: 1,
      project: null,
      dept_id: DEPT_ID,
      category: 'requirement',
      description: null,
      uploader: OWNER,
      status: 'active',
      current_version_id: 2,
      current_version: null,
      version_count: 1,
      link_count: 0,
      import_status: 'ready',
      deleted_at: null,
      created_at: NOW,
      updated_at: NOW
    },
    version: {
      id: 2,
      document_id: 2,
      version_no: 1,
      original_filename: '借阅需求.md',
      content_type: 'text/markdown',
      extension: '.md',
      size: 2048,
      sha256: 'b'.repeat(64),
      status: 'ready',
      preview_status: 'ready',
      ocr_status: 'not_needed',
      index_status: 'semantic',
      match_score: null,
      match_reason: null,
      version_note: null,
      uploader: OWNER,
      created_at: NOW,
      updated_at: NOW,
      link_count: 0
    },
    snippet: '借阅单增加密级校验，并在失败时保留原文。',
    locator: null,
    match_type: 'semantic',
    score: 0.7,
    ocr_used: false,
    duplicate_count: 0
  }
];

function makeProject(index: number): Api.Project.ListItem {
  const names = [
    '客户 A 交付',
    '数据中台二期',
    '响应式体验升级',
    '内部工具治理',
    '2025 合规专项',
    '新业务预研',
    '示例项目 7',
    '示例项目 8',
    '示例项目 9',
    '示例项目 10',
    '示例项目 11',
    '示例项目 12'
  ];
  const archived = index === 5;

  return {
    id: index,
    name: names[index - 1],
    description: index <= 6 ? `${names[index - 1]}的项目说明。` : '用于验证分页与复选选择的示例项目。',
    dept_id: index % 2 ? DEPT_ID : 2,
    dept_name: index % 2 ? '平台工程部' : '研发中心',
    status: archived ? 'archived' : 'active',
    sort_order: index,
    owner: index % 3 === 0 ? null : index % 2 ? OWNER : OTHER_OWNER,
    created_at: NOW,
    updated_at: NOW
  };
}

function makeSummary(project: Api.Project.ListItem, index: number): Api.Project.Summary {
  const total = index <= 4 ? 20 + index * 4 : 0;
  const done = index === 5 ? total : Math.floor(total * 0.6);

  return {
    project_id: project.id,
    name: project.name,
    dept_id: project.dept_id,
    dept_name: project.dept_name,
    total,
    pending: index === 1 ? 4 : 0,
    in_progress: index === 1 ? 8 : 0,
    done,
    on_hold: index === 2 ? 2 : 0,
    wont_do: 0,
    overdue: index === 1 ? 3 : 0,
    stale: index === 2 ? 2 : 0
  };
}

function makeItem(index: number, project: Api.Project.ListItem): Api.Item.ListItem {
  const titles = [
    '客户验收问题',
    '数据口径确认',
    '响应式登录异常',
    '权限模型梳理',
    '导入任务重试',
    '周报统计口径',
    '搜索命中排序',
    '资料版本归档',
    '工时填报校验',
    '提醒规则调整',
    '看板拖拽体验',
    '回收站恢复'
  ];
  const types: Api.Item.Type[] = ['issue', 'requirement', 'issue', 'followup'];
  const statuses: Api.Item.Status[] = ['pending', 'in_progress', 'done', 'on_hold'];
  const priorities: Api.Item.Priority[] = ['high', 'medium', 'low'];

  return {
    id: index,
    code: `TH-${index}`,
    type: types[(index - 1) % types.length],
    title: titles[index - 1],
    status: statuses[(index - 1) % statuses.length],
    priority: priorities[(index - 1) % priorities.length],
    project_id: project.id,
    project,
    dept_id: project.dept_id,
    dept_name: project.dept_name,
    assignee: index % 3 === 0 ? null : index % 2 ? OWNER : OTHER_OWNER,
    due_date: index % 4 === 0 ? null : '2026-11-20',
    estimated_days: index % 2 ? 1 : 2.5,
    tags: index === 1 ? [TAGS[0]] : index === 2 ? [TAGS[1]] : [],
    last_activity_at: NOW,
    created_at: NOW,
    updated_at: NOW
  };
}

function detailOf(
  item: Api.Item.ListItem,
  description: string | null = null,
  attachments: Api.Attachment.ListItem[] = []
): Api.Item.Detail {
  return {
    ...item,
    description,
    source: null,
    raw_text: null,
    reporter: null,
    completed_at: null,
    ai_meta: null,
    actual_days: 0,
    worklog_count: 0,
    logs: [],
    attachments
  };
}

function pageResult<T>(items: T[], total: number, page: number, pageSize: number) {
  return {
    items,
    total,
    page,
    pageSize
  };
}

async function respond(route: Route, data: unknown, status = 200) {
  await route.fulfill({
    status,
    contentType: 'application/json',
    body: JSON.stringify(data)
  });
}

export interface ApiMock {
  items: Api.Item.ListItem[];
  projects: Api.Project.ListItem[];
  summaries: Api.Project.Summary[];
  libraryActions: string[];
  libraryUpdates: Array<{ id: number; payload: Api.Library.UpdatePayload }>;
  libraryImportTasks: Map<number, Api.LibraryImportTask.Detail>;
  libraryImportRetries: number[];
  libraryImportPayloads: Api.LibraryImportTask.CreatePayload[];
  libraryImportCommits: Array<{ id: number; payload: Api.LibraryImportTask.CommitPayload }>;
  permissions: string[];
  statusChanges: Array<{ id: number; to: Api.Item.Status }>;
  statusChangeError: number | null;
  projectSummaryError: number | null;
  permissionPayloads: Api.Role.PermissionUpdatePayload[];
  createdItems: Api.Item.CreatePayload[];
  updatedItems: Array<{ id: number; payload: Api.Item.UpdatePayload }>;
}

export async function installApiMock(page: Page): Promise<ApiMock> {
  const projects = Array.from({ length: 12 }, (_, index) => makeProject(index + 1));
  const summaries = projects.map(makeSummary);
  const items = Array.from({ length: 12 }, (_, index) => makeItem(index + 1, projects[index] ?? projects[0]));
  const descriptions = new Map<number, string>([[1, '验收发现的问题，需要确认整改范围。']]);
  const itemAttachments = new Map<number, Api.Attachment.ListItem[]>([
    [
      1,
      [
        {
          id: 1,
          filename: '排查记录.md',
          content_type: 'text/markdown',
          size: 18,
          uploader: OWNER,
          created_at: NOW
        }
      ]
    ]
  ]);
  const itemAttachmentContent = new Map<number, string>([[1, '# 排查记录\n\n接口返回 500。']]);
  const roleMenuIds = new Map<number, number[]>([[1, [100, 101]]]);
  const currentUser = { ...CURRENT_USER, permissions: [...CURRENT_USER.permissions] };
  const firstLibraryVersion = SEARCH_DOCUMENTS[0].version;
  const secondLibraryVersion = SEARCH_DOCUMENTS[1].version;

  if (!firstLibraryVersion || !secondLibraryVersion) {
    throw new Error('E2E mock 缺少资料版本数据');
  }

  const newerLibraryVersion: Api.Library.Version = {
    ...firstLibraryVersion,
    id: 11,
    version_no: 2,
    original_filename: '接口规范-v2.md',
    size: 2048,
    sha256: 'c'.repeat(64),
    version_note: '补充错误码与权限边界',
    link_count: 0
  };
  const libraryDocuments = new Map<number, Api.Library.Detail>([
    [
      1,
      {
        ...SEARCH_DOCUMENTS[0].document,
        status: 'active',
        current_version_id: firstLibraryVersion.id,
        current_version: firstLibraryVersion,
        version_count: 2,
        link_count: 1,
        versions: [firstLibraryVersion, newerLibraryVersion],
        events: [
          {
            id: 1,
            kind: 'version',
            message: '新增版本 V1',
            actor: OWNER,
            version: firstLibraryVersion,
            created_at: NOW
          },
          {
            id: 2,
            kind: 'version',
            message: '新增版本 V2',
            actor: OWNER,
            version: newerLibraryVersion,
            created_at: NOW
          }
        ]
      }
    ],
    [
      2,
      {
        ...SEARCH_DOCUMENTS[1].document,
        status: 'active',
        current_version_id: secondLibraryVersion.id,
        current_version: secondLibraryVersion,
        versions: [secondLibraryVersion],
        events: []
      }
    ]
  ]);
  const libraryLinks = new Map<number, Api.Library.Link[]>([
    [
      1,
      [
        {
          id: 1,
          document_id: 1,
          version_id: firstLibraryVersion.id,
          item_id: items[0].id,
          relation_type: 'evidence',
          locator: { section: '权限校验' },
          quote: '接口调用失败时保留原始错误码。',
          note: '验收依据',
          version: firstLibraryVersion,
          item: {
            id: items[0].id,
            code: items[0].code,
            title: items[0].title,
            type: items[0].type,
            status: items[0].status,
            project_id: items[0].project_id
          },
          creator: OWNER,
          created_at: NOW
        }
      ]
    ],
    [2, []]
  ]);
  const importTasks = new Map<number, Api.LibraryImportTask.Detail>();
  let importTaskSequence = 0;

  function importDraft(filename: string): Api.LibraryImport.ParseResult {
    return {
      filename,
      file_type: 'markdown',
      char_count: 184,
      entry_count: 2,
      source: 'rule',
      llm_available: true,
      import_id: null,
      entries: [
        {
          title: '权限校验补充',
          type: 'requirement',
          description: '补充接口权限校验范围。',
          source: '接口规范.md · 权限校验',
          raw_text: '接口调用失败时保留原始错误码。',
          status: 'pending',
          priority: 'high',
          due_date: null,
          estimated_days: 1,
          occurred_on: '2026-11-01',
          completed_on: null,
          days: 1,
          group: null,
          group_days: null,
          matched: ['权限校验'],
          confidence: 0.92,
          warning: null,
          selected: true,
          images: []
        },
        {
          title: '错误码保留',
          type: 'issue',
          description: '确认失败场景下的错误码处理范围。',
          source: '接口规范.md · 错误处理',
          raw_text: '错误码需要透传到调用方。',
          status: 'pending',
          priority: 'medium',
          due_date: null,
          estimated_days: null,
          occurred_on: null,
          completed_on: null,
          days: null,
          group: null,
          group_days: null,
          matched: ['错误码'],
          confidence: 0.76,
          warning: '确认错误码处理范围',
          selected: true,
          images: []
        }
      ],
      warnings: ['第 2 条存在解析提示，请核对后再生成。']
    };
  }

  function importTaskRow(task: Api.LibraryImportTask.Detail): Api.LibraryImportTask.Task {
    const { draft: _draft, items: _items, ...row } = task;

    return row;
  }

  function importStats(): Api.LibraryImportTask.Stats {
    const tasks = Array.from(importTasks.values());

    return {
      total: tasks.length,
      running: tasks.filter(task => ['queued', 'parsing', 'committing'].includes(task.status)).length,
      awaiting: tasks.filter(task => task.status === 'awaiting_confirmation').length,
      completed: tasks.filter(task => task.status === 'completed').length,
      failed: tasks.filter(task => task.status === 'failed').length
    };
  }

  const apiMock: ApiMock = {
    items,
    projects,
    summaries,
    libraryActions: [],
    libraryUpdates: [],
    libraryImportTasks: importTasks,
    libraryImportRetries: [],
    libraryImportPayloads: [],
    libraryImportCommits: [],
    permissions: currentUser.permissions,
    statusChanges: [],
    statusChangeError: null,
    projectSummaryError: null,
    permissionPayloads: [],
    createdItems: [],
    updatedItems: []
  };

  function libraryDetailView(detail: Api.Library.Detail): Api.Library.Detail {
    const currentVersion =
      detail.versions.find(version => version.id === detail.current_version_id) ??
      detail.current_version ??
      null;

    return {
      ...detail,
      current_version: currentVersion,
      version_count: detail.versions.length,
      link_count: libraryLinks.get(detail.id)?.length ?? detail.link_count
    };
  }

  await page.route('**/proxy-default/**', async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/proxy-default/, '');
    const method = request.method();

    if (path === '/system/auth/login' && method === 'POST') {
      const payload = request.postDataJSON() as { username?: string; password?: string };

      if (payload.username === 'admin' && payload.password === 'tracehub!123') {
        await respond(route, {
          access_token: 'e2e-token',
          token_type: 'bearer',
          user: currentUser
        });
      } else {
        await respond(route, { detail: '账号或密码错误' }, 401);
      }
      return;
    }

    if (path === '/system/auth/me') {
      await respond(route, currentUser);
      return;
    }

    if (path === '/ledger/reminders') {
      await respond(route, {
        summary: { total: 0, overdue: 0, due_today: 0, due_soon: 0, stale: 0 },
        items: []
      });
      return;
    }

    if (path === '/ledger/projects/summary') {
      if (apiMock.projectSummaryError) {
        await respond(route, { detail: '项目汇总加载失败' }, apiMock.projectSummaryError);
        return;
      }

      await respond(route, summaries);
      return;
    }

    if (path === '/ledger/projects' && method === 'GET') {
      await respond(route, projects);
      return;
    }

    if (path === '/ledger/items/board' && method === 'GET') {
      const projectId = url.searchParams.get('project_id');
      const pageNumber = Number(url.searchParams.get('page') ?? 1);
      const pageSize = Number(url.searchParams.get('pageSize') ?? 50);
      const statuses = url.searchParams.getAll('status') as Api.Item.Status[];
      const statusKeys: Api.Item.Status[] = statuses.length
        ? statuses
        : ['pending', 'in_progress', 'done', 'on_hold', 'wont_do'];
      const labels: Record<Api.Item.Status, string> = {
        pending: '待处理',
        in_progress: '处理中',
        done: '已完成',
        on_hold: '挂起',
        wont_do: '不做'
      };
      const filtered = items.filter(item => !projectId || item.project_id === Number(projectId));

      await respond(
        route,
        statusKeys.map(status => {
          const columnItems = filtered.filter(item => item.status === status);
          const start = (pageNumber - 1) * pageSize;

          return {
            key: status,
            label: labels[status],
            total: columnItems.length,
            items: columnItems.slice(start, start + pageSize)
          };
        })
      );
      return;
    }

    if (path === '/ledger/items' && method === 'GET') {
      const query = url.searchParams.get('keyword')?.trim().toLowerCase() ?? '';
      const projectId = url.searchParams.get('project_id');
      const pageNumber = Number(url.searchParams.get('page') ?? 1);
      const pageSize = Number(url.searchParams.get('pageSize') ?? 10);
      const filtered = items.filter(item => {
        const matchesKeyword =
          !query ||
          item.title.toLowerCase().includes(query) ||
          (descriptions.get(item.id) ?? '').toLowerCase().includes(query);
        const projectNumber = projectId === null ? null : Number(projectId);
        const matchesProject =
          projectNumber === null ||
          (projectNumber === 0 ? item.project_id == null : item.project_id === projectNumber);

        return matchesKeyword && matchesProject;
      });
      const start = (pageNumber - 1) * pageSize;

      await respond(
        route,
        pageResult(filtered.slice(start, start + pageSize), filtered.length, pageNumber, pageSize)
      );
      return;
    }

    if (path === '/ledger/items' && method === 'POST') {
      const payload = request.postDataJSON() as Api.Item.CreatePayload;
      const id = Math.max(0, ...items.map(item => item.id)) + 1;
      const project = projects.find(entry => entry.id === payload.project_id) ?? null;
      const assignee = USERS.find(entry => entry.id === payload.assignee_id) ?? null;
      const created = makeItem(1, project ?? projects[0]);

      Object.assign(created, {
        id,
        code: `TH-${id}`,
        title: payload.title,
        type: payload.type,
        status: payload.status ?? 'pending',
        priority: payload.priority ?? 'medium',
        project_id: project?.id ?? null,
        project,
        dept_id: payload.dept_id ?? DEPT_ID,
        dept_name: DEPTS[0].dept_name,
        assignee,
        due_date: payload.due_date ?? null,
        estimated_days: payload.estimated_days ?? null,
        tags: TAGS.filter(tag => payload.tag_ids?.includes(tag.id))
      });

      items.unshift(created);
      descriptions.set(id, payload.description ?? '');
      apiMock.createdItems.push(payload);
      await respond(route, detailOf(created, payload.description ?? null, itemAttachments.get(created.id) ?? []), 201);
      return;
    }

    const attachmentPreviewMatch = path.match(/^\/ledger\/attachments\/(\d+)\/preview$/);

    if (attachmentPreviewMatch && method === 'GET') {
      const attachmentId = Number(attachmentPreviewMatch[1]);
      const content = itemAttachmentContent.get(attachmentId);

      if (content === undefined) {
        await respond(route, { detail: '附件不存在' }, 404);
        return;
      }

      await route.fulfill({
        status: 200,
        contentType: 'text/markdown; charset=utf-8',
        headers: {
          'Content-Disposition': 'inline; filename="preview.md"',
          'Cache-Control': 'no-store'
        },
        body: content
      });
      return;
    }

    const statusMatch = path.match(/^\/ledger\/items\/(\d+)\/status$/);

    if (statusMatch && method === 'POST') {
      if (apiMock.statusChangeError) {
        await respond(route, { detail: '没有访问该功能的权限' }, apiMock.statusChangeError);
        return;
      }

      const item = items.find(entry => entry.id === Number(statusMatch[1]));

      if (!item) {
        await respond(route, { detail: '记录不存在' }, 404);
        return;
      }

      const payload = request.postDataJSON() as { to: Api.Item.Status };
      apiMock.statusChanges.push({ id: item.id, to: payload.to });
      item.status = payload.to;
      await respond(route, detailOf(item, descriptions.get(item.id) ?? null, itemAttachments.get(item.id) ?? []));
      return;
    }

    const itemMatch = path.match(/^\/ledger\/items\/(\d+)$/);

    if (itemMatch && method === 'GET') {
      const item = items.find(entry => entry.id === Number(itemMatch[1]));

      if (!item) {
        await respond(route, { detail: '记录不存在' }, 404);
        return;
      }

      await respond(route, detailOf(item, descriptions.get(item.id) ?? null, itemAttachments.get(item.id) ?? []));
      return;
    }

    if (itemMatch && method === 'PATCH') {
      const item = items.find(entry => entry.id === Number(itemMatch[1]));

      if (!item) {
        await respond(route, { detail: '记录不存在' }, 404);
        return;
      }

      const payload = request.postDataJSON() as Api.Item.UpdatePayload;
      const project = projects.find(entry => entry.id === payload.project_id) ?? item.project;
      const assignee = USERS.find(entry => entry.id === payload.assignee_id) ?? item.assignee;

      Object.assign(item, {
        title: payload.title ?? item.title,
        type: payload.type ?? item.type,
        status: payload.status ?? item.status,
        priority: payload.priority ?? item.priority,
        project_id: payload.project_id ?? item.project_id,
        project,
        dept_id: payload.dept_id ?? item.dept_id,
        assignee,
        due_date: payload.due_date ?? item.due_date,
        estimated_days: payload.estimated_days ?? item.estimated_days,
        tags: payload.tag_ids ? TAGS.filter(tag => payload.tag_ids?.includes(tag.id)) : item.tags,
        updated_at: NOW
      });
      if (payload.description !== undefined) descriptions.set(item.id, payload.description ?? '');
      apiMock.updatedItems.push({ id: item.id, payload });
      await respond(route, detailOf(item, descriptions.get(item.id) ?? null, itemAttachments.get(item.id) ?? []));
      return;
    }

    if (path === '/system/depts/business-options') {
      await respond(route, DEPTS);
      return;
    }

    if (path === '/system/users/options') {
      await respond(route, USERS);
      return;
    }

    if (path === '/system/depts/options') {
      await respond(route, DEPTS);
      return;
    }

    if (path === '/system/roles' && method === 'GET') {
      await respond(route, ROLES);
      return;
    }

    if (path === '/system/roles/menu-options') {
      await respond(route, ROLE_MENUS);
      return;
    }

    const rolePermissionMatch = path.match(/^\/system\/roles\/(\d+)\/permissions$/);
    if (rolePermissionMatch && method === 'PUT') {
      const roleId = Number(rolePermissionMatch[1]);
      const payload = request.postDataJSON() as Api.Role.PermissionUpdatePayload;
      const role = ROLES.find(entry => entry.id === roleId);
      if (!role) {
        await respond(route, { detail: '角色不存在' }, 404);
        return;
      }
      apiMock.permissionPayloads.push(payload);
      roleMenuIds.set(roleId, payload.menu_ids);
      await respond(route, {
        ...role,
        ...payload,
        menu_ids: payload.menu_ids,
        dept_ids: payload.dept_ids
      });
      return;
    }

    const roleDetailMatch = path.match(/^\/system\/roles\/(\d+)$/);
    if (roleDetailMatch && method === 'GET') {
      const roleId = Number(roleDetailMatch[1]);
      const role = ROLES.find(entry => entry.id === roleId);
      if (!role) {
        await respond(route, { detail: '角色不存在' }, 404);
        return;
      }
      await respond(route, {
        ...role,
        menu_ids: roleMenuIds.get(roleId) ?? [],
        dept_ids: []
      });
      return;
    }

    if (path === '/ledger/tags') {
      await respond(route, TAGS);
      return;
    }

    if (path === '/ai/ask' && method === 'POST') {
      const payload = request.postDataJSON() as { question?: string };
      const question = payload.question ?? '';

      if (question === '今天到期的记录') {
        await respond(route, {
          question,
          answer: '查到 1 条记录，其中 待处理 1 条。',
          source: 'rule',
          conditions: ['到期时间：今天'],
          total: 1,
          items: items.slice(0, 1),
          documents: [],
          document_total: 0,
          query: { due_after: NOW.slice(0, 10), due_before: NOW.slice(0, 10) }
        });
        return;
      }

      if (question === '今天到期的超期问题') {
        await respond(route, {
          question,
          answer: '按「到期时间：今天、只看已超期」没有查到匹配的记录或资料。',
          source: 'rule',
          conditions: ['到期时间：今天', '只看已超期'],
          total: 0,
          items: [],
          documents: [],
          document_total: 0,
          query: { due_after: NOW.slice(0, 10), due_before: NOW.slice(0, 10), overdue_only: 1 }
        });
        return;
      }

      await respond(route, {
        question: '找接口规范里的权限校验要求',
        answer: '资料库命中 2 份资料，具体片段见下方原文线索。',
        source: 'rule',
        conditions: ['关键词：权限校验'],
        total: 0,
        items: [],
        documents: SEARCH_DOCUMENTS,
        document_total: SEARCH_DOCUMENTS.length,
        query: {}
      });
      return;
    }

    if (path === '/library/documents' && method === 'GET') {
      const documents = Array.from(libraryDocuments.values()).map(({ versions: _versions, events: _events, ...row }) =>
        libraryDetailView({ ...row, versions: [], events: [] })
      );
      await respond(route, pageResult(documents, documents.length, 1, 20));
      return;
    }

    if (path === '/library/import-tasks/options') {
      await respond(route, {
        llm_available: true,
        max_upload_mb: 50,
        supported_extensions: ['.md', '.docx'],
        legacy_extensions: {}
      });
      return;
    }

    if (path === '/library/import-tasks/stats') {
      await respond(route, importStats());
      return;
    }

    if (path === '/library/import-tasks' && method === 'GET') {
      const view = url.searchParams.get('view') ?? 'all';
      const keyword = url.searchParams.get('keyword')?.trim().toLowerCase() ?? '';
      const projectId = url.searchParams.get('project_id');
      const batchId = url.searchParams.get('batch_id');
      const pageNumber = Number(url.searchParams.get('page') ?? 1);
      const pageSize = Number(url.searchParams.get('pageSize') ?? 20);
      const tasks = Array.from(importTasks.values())
        .map(importTaskRow)
        .filter(task => {
          const matchesView =
            view === 'all' ||
            (view === 'active' && ['queued', 'parsing', 'committing'].includes(task.status)) ||
            (view === 'awaiting' && task.status === 'awaiting_confirmation') ||
            (view === 'completed' && task.status === 'completed') ||
            (view === 'failed' && task.status === 'failed');
          const matchesKeyword =
            !keyword ||
            [task.document_title, task.filename, task.batch_id].some(value =>
              value.toLowerCase().includes(keyword)
            );
          const matchesProject = !projectId || task.project_id === Number(projectId);
          const matchesBatch = !batchId || task.batch_id === batchId;

          return matchesView && matchesKeyword && matchesProject && matchesBatch;
        });
      const start = (pageNumber - 1) * pageSize;

      await respond(
        route,
        pageResult(tasks.slice(start, start + pageSize), tasks.length, pageNumber, pageSize)
      );
      return;
    }

    if (path === '/library/import-tasks' && method === 'POST') {
      const payload = request.postDataJSON() as Api.LibraryImportTask.CreatePayload;
      apiMock.libraryImportPayloads.push(payload);
      const tasks = (payload.version_ids.length ? payload.version_ids : [1]).map(versionId => {
        const document = Array.from(libraryDocuments.values()).find(entry =>
          entry.versions.some(version => version.id === versionId)
        );
        const version = document?.versions.find(entry => entry.id === versionId);
        const id = 31 + importTaskSequence++;
        const task: Api.LibraryImportTask.Detail = {
          id,
          batch_id: 'batch-e2e',
          status: 'awaiting_confirmation',
          display_status: '待核对',
          document_id: document?.id ?? null,
          version_id: versionId,
          document_title: document?.title ?? '接口规范',
          version_no: version?.version_no ?? 1,
          filename: version?.original_filename ?? '接口规范.md',
          file_type: 'markdown',
          dept_id: DEPT_ID,
          mode: payload.mode ?? 'auto',
          parse_source: 'rule',
          create_worklogs: payload.create_worklogs ?? true,
          project_id: payload.project_id ?? null,
          assignee_id: payload.assignee_id ?? null,
          requested_by: CURRENT_USER.id,
          entry_count: 2,
          warning_count: 1,
          created_count: 0,
          worklog_count: 0,
          attachment_count: 0,
          warnings: ['第 2 条存在解析提示，请核对后再生成。'],
          error: null,
          started_at: NOW,
          finished_at: null,
          created_at: NOW,
          updated_at: NOW,
          draft: importDraft(version?.original_filename ?? '接口规范.md'),
          items: []
        };

        importTasks.set(id, task);
        return importTaskRow(task);
      });

      await respond(route, { batch_id: 'batch-e2e', tasks, errors: [] });
      return;
    }

    const libraryImportTaskMatch = path.match(/^\/library\/import-tasks\/(\d+)$/);
    if (libraryImportTaskMatch && method === 'GET') {
      const task = importTasks.get(Number(libraryImportTaskMatch[1]));

      if (!task) {
        await respond(route, { detail: '导入任务不存在' }, 404);
        return;
      }

      await respond(route, task);
      return;
    }

    const libraryImportRetryMatch = path.match(/^\/library\/import-tasks\/(\d+)\/retry$/);
    if (libraryImportRetryMatch && method === 'POST') {
      const task = importTasks.get(Number(libraryImportRetryMatch[1]));
      if (task?.status !== 'failed') {
        await respond(route, { detail: '当前任务不能重试' }, 409);
        return;
      }
      apiMock.libraryImportRetries.push(task.id);
      task.status = 'queued';
      task.display_status = '待解析';
      task.error = null;
      await respond(route, importTaskRow(task), 202);
      return;
    }

    const libraryImportCommitMatch = path.match(/^\/library\/import-tasks\/(\d+)\/commit$/);
    if (libraryImportCommitMatch && method === 'POST') {
      const task = importTasks.get(Number(libraryImportCommitMatch[1]));

      if (!task) {
        await respond(route, { detail: '导入任务不存在' }, 404);
        return;
      }

      const payload = request.postDataJSON() as Api.LibraryImportTask.CommitPayload;
      apiMock.libraryImportCommits.push({ id: task.id, payload });
      const worklogs = payload.create_worklogs
        ? payload.entries.filter(entry => Boolean(entry.work_days && entry.work_days > 0)).length
        : 0;
      const attachments = payload.entries.reduce(
        (total, entry) => total + (entry.image_keys?.length ?? 0),
        0
      );

      task.status = 'completed';
      task.display_status = '已完成';
      task.created_count = payload.entries.length;
      task.worklog_count = worklogs;
      task.attachment_count = attachments;
      task.finished_at = NOW;
      task.updated_at = NOW;
      task.draft = null;
      task.items = payload.entries.map((entry, index) => ({
        id: index + 1,
        item_id: index + 1,
        item_code: `TH-${index + 1}`,
        item_title: entry.title,
        created_at: NOW
      }));

      await respond(route, {
        created: payload.entries.length,
        worklogs,
        attachments,
        items: []
      });
      return;
    }

    const libraryCandidatesMatch = path.match(/^\/library\/documents\/(\d+)\/version-candidates$/);
    if (libraryCandidatesMatch && method === 'GET') {
      const sourceId = Number(libraryCandidatesMatch[1]);
      const target = libraryDocuments.get(sourceId === 1 ? 2 : 1);

      await respond(
        route,
        target
          ? [
              {
                document: target,
                score: 0.92,
                content_score: 0.88,
                name_score: 0.96,
                structure_score: 0.91,
                reason: { detected: true }
              }
            ]
          : []
      );
      return;
    }

    const libraryMergeMatch = path.match(/^\/library\/documents\/(\d+)\/merge-into\/(\d+)$/);
    if (libraryMergeMatch && method === 'POST') {
      const sourceId = Number(libraryMergeMatch[1]);
      const targetId = Number(libraryMergeMatch[2]);
      apiMock.libraryActions.push(`merge:${sourceId}->${targetId}`);
      const target = libraryDocuments.get(targetId);
      await respond(route, target ? libraryDetailView(target) : null);
      return;
    }

    const libraryVersionActionMatch = path.match(
      /^\/library\/documents\/(\d+)\/versions\/(\d+)\/(set-current|reprocess|split)$/
    );
    if (libraryVersionActionMatch && method === 'POST') {
      const documentId = Number(libraryVersionActionMatch[1]);
      const versionId = Number(libraryVersionActionMatch[2]);
      const action = libraryVersionActionMatch[3];
      const detail = libraryDocuments.get(documentId);
      const version = detail?.versions.find(entry => entry.id === versionId);

      if (!detail || !version) {
        await respond(route, { detail: '资料版本不存在' }, 404);
        return;
      }

      apiMock.libraryActions.push(`${action}:${documentId}:${versionId}`);

      if (action === 'set-current') {
        detail.current_version_id = version.id;
        detail.current_version = version;
        await respond(route, libraryDetailView(detail));
        return;
      }

      if (action === 'split') {
        const splitDetail: Api.Library.Detail = {
          ...detail,
          id: 99,
          title: `${detail.title}（拆分）`,
          current_version_id: version.id,
          current_version: version,
          versions: [version],
          events: [],
          version_count: 1,
          link_count: 0
        };
        libraryDocuments.set(splitDetail.id, splitDetail);
        libraryLinks.set(splitDetail.id, []);
        await respond(route, libraryDetailView(splitDetail));
        return;
      }

      await respond(route, { detail: '已加入后台处理队列' });
      return;
    }

    const libraryLinksMatch = path.match(/^\/library\/documents\/(\d+)\/links$/);
    if (libraryLinksMatch && method === 'GET') {
      await respond(route, libraryLinks.get(Number(libraryLinksMatch[1])) ?? []);
      return;
    }

    const libraryRestoreMatch = path.match(/^\/library\/documents\/(\d+)\/restore$/);
    if (libraryRestoreMatch && method === 'POST') {
      const documentId = Number(libraryRestoreMatch[1]);
      const detail = libraryDocuments.get(documentId);
      if (!detail) {
        await respond(route, { detail: '资料不存在' }, 404);
        return;
      }

      detail.status = 'active';
      detail.deleted_at = null;
      apiMock.libraryActions.push(`restore:${documentId}`);
      await respond(route, libraryDetailView(detail));
      return;
    }

    const libraryDocumentMatch = path.match(/^\/library\/documents\/(\d+)$/);
    if (libraryDocumentMatch) {
      const documentId = Number(libraryDocumentMatch[1]);
      const detail = libraryDocuments.get(documentId);

      if (!detail) {
        await respond(route, { detail: '资料不存在' }, 404);
        return;
      }

      if (method === 'GET') {
        await respond(route, libraryDetailView(detail));
        return;
      }

      if (method === 'PATCH') {
        const payload = request.postDataJSON() as Api.Library.UpdatePayload;
        Object.assign(detail, payload, { updated_at: NOW });
        apiMock.libraryUpdates.push({ id: documentId, payload });
        await respond(route, libraryDetailView(detail));
        return;
      }

      if (method === 'DELETE') {
        detail.status = 'recycling';
        detail.deleted_at = NOW;
        apiMock.libraryActions.push(`recycle:${documentId}`);
        await respond(route, { detail: '已移入回收站' });
        return;
      }
    }

    if (path === '/library/documents/1/preview' && method === 'GET') {
      await respond(route, {
        kind: 'markdown',
        filename: '接口规范.md',
        content_type: 'text/markdown',
        text: '# 接口规范\n\n## 权限校验\n\n接口调用失败时保留原始错误码。',
        sheets: [],
        file_url: null,
        download_url: null,
        locator_support: ['line', 'section'],
        ocr_used: false,
        warning: null
      });
      return;
    }

    const itemLinksMatch = path.match(/^\/library\/items\/(\d+)\/links$/);

    if (itemLinksMatch && method === 'GET') {
      const itemId = Number(itemLinksMatch[1]);
      const links = Array.from(libraryLinks.values())
        .flat()
        .filter(link => link.item_id === itemId);
      await respond(route, links);
      return;
    }

    if (method === 'GET') {
      await respond(route, []);
      return;
    }

    await respond(route, {});
  });

  return apiMock;
}
