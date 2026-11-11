import type { Page, Route } from '@playwright/test';

const NOW = '2026-11-05T02:00:00';
const DEPT_ID = 1;

const MENU_ROUTE_KEYS = [
  'inbox',
  'records_projects',
  'records_ledger',
  'records_board',
  'records_library',
  'records_imports',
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

const ROLES: Api.Role.Role[] = [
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

function detailOf(item: Api.Item.ListItem, description: string | null = null): Api.Item.Detail {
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
    attachments: []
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
  permissions: string[];
  statusChanges: Array<{ id: number; to: Api.Item.Status }>;
  statusChangeError: number | null;
  projectSummaryError: number | null;
  permissionPayloads: Api.Role.PermissionUpdatePayload[];
  createdItems: Api.Item.Payload[];
  updatedItems: Array<{ id: number; payload: Partial<Api.Item.Payload> }>;
}

export async function installApiMock(page: Page): Promise<ApiMock> {
  const projects = Array.from({ length: 12 }, (_, index) => makeProject(index + 1));
  const summaries = projects.map(makeSummary);
  const items = Array.from({ length: 12 }, (_, index) => makeItem(index + 1, projects[index] ?? projects[0]));
  const descriptions = new Map<number, string>([[1, '验收发现的问题，需要确认整改范围。']]);
  const roleMenuIds = new Map<number, number[]>([[1, [100, 101]]]);
  const currentUser = { ...CURRENT_USER, permissions: [...CURRENT_USER.permissions] };
  const apiMock: ApiMock = {
    items,
    projects,
    summaries,
    permissions: currentUser.permissions,
    statusChanges: [],
    statusChangeError: null,
    projectSummaryError: null,
    permissionPayloads: [],
    createdItems: [],
    updatedItems: []
  };

  await page.route('**/proxy-default/**', async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/proxy-default/, '');
    const method = request.method();

    if (path === '/auth/login' && method === 'POST') {
      const payload = request.postDataJSON() as { username?: string; password?: string };

      if (payload.username === 'admin' && payload.password === 'admin123') {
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

    if (path === '/auth/me') {
      await respond(route, currentUser);
      return;
    }

    if (path === '/reminders') {
      await respond(route, {
        summary: { total: 0, overdue: 0, due_today: 0, due_soon: 0, stale: 0 },
        items: []
      });
      return;
    }

    if (path === '/projects/summary') {
      if (apiMock.projectSummaryError) {
        await respond(route, { detail: '项目汇总加载失败' }, apiMock.projectSummaryError);
        return;
      }

      await respond(route, summaries);
      return;
    }

    if (path === '/projects' && method === 'GET') {
      await respond(route, projects);
      return;
    }

    if (path === '/items/board' && method === 'GET') {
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

    if (path === '/items' && method === 'GET') {
      const query = url.searchParams.get('q')?.trim().toLowerCase() ?? '';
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

    if (path === '/items' && method === 'POST') {
      const payload = request.postDataJSON() as Api.Item.Payload;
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
      await respond(route, detailOf(created, payload.description ?? null), 201);
      return;
    }

    const statusMatch = path.match(/^\/items\/(\d+)\/status$/);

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
      await respond(route, detailOf(item, descriptions.get(item.id) ?? null));
      return;
    }

    const itemMatch = path.match(/^\/items\/(\d+)$/);

    if (itemMatch && method === 'GET') {
      const item = items.find(entry => entry.id === Number(itemMatch[1]));

      if (!item) {
        await respond(route, { detail: '记录不存在' }, 404);
        return;
      }

      await respond(route, detailOf(item, descriptions.get(item.id) ?? null));
      return;
    }

    if (itemMatch && method === 'PATCH') {
      const item = items.find(entry => entry.id === Number(itemMatch[1]));

      if (!item) {
        await respond(route, { detail: '记录不存在' }, 404);
        return;
      }

      const payload = request.postDataJSON() as Partial<Api.Item.Payload>;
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
      await respond(route, detailOf(item, descriptions.get(item.id) ?? null));
      return;
    }

    if (path === '/depts/business-options') {
      await respond(route, DEPTS);
      return;
    }

    if (path === '/users/options') {
      await respond(route, USERS);
      return;
    }

    if (path === '/depts/options') {
      await respond(route, DEPTS);
      return;
    }

    if (path === '/roles' && method === 'GET') {
      await respond(route, ROLES);
      return;
    }

    if (path === '/roles/menu-options') {
      await respond(route, ROLE_MENUS);
      return;
    }

    const rolePermissionMatch = path.match(/^\/roles\/(\d+)\/permissions$/);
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

    const roleDetailMatch = path.match(/^\/roles\/(\d+)$/);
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

    if (path === '/tags') {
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

    if (path === '/library/documents/1' && method === 'GET') {
      await respond(route, {
        ...SEARCH_DOCUMENTS[0].document,
        current_version: SEARCH_DOCUMENTS[0].version,
        versions: [SEARCH_DOCUMENTS[0].version],
        events: []
      });
      return;
    }

    if (path === '/library/documents/2' && method === 'GET') {
      await respond(route, {
        ...SEARCH_DOCUMENTS[1].document,
        current_version: SEARCH_DOCUMENTS[1].version,
        versions: [SEARCH_DOCUMENTS[1].version],
        events: []
      });
      return;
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

    if (method === 'GET') {
      await respond(route, []);
      return;
    }

    await respond(route, {});
  });

  return apiMock;
}
