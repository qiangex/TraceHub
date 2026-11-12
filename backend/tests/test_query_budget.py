"""主要列表服务的 SQL 查询预算，防止关系加载退化成 N+1。"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import event

from app.core.data_scope import resolve_data_scope
from app.models import Item, LibraryDocument, Worklog
from app.schemas.ledger.item import ItemBrief
from app.schemas.ledger.worklog import WorklogOut
from app.schemas.library.document import LibraryDocumentBrief
from app.services.ledger import item as item_service
from app.services.ledger import project as project_service
from app.services.ledger import worklog as worklog_service
from app.services.library import document as document_service
from app.services.system import user as user_service


@pytest.fixture
def query_counter(engine):
    """统计测试中执行的 SQL 语句。"""
    statements: list[str] = []

    def count_statement(*args, **kwargs) -> None:
        """记录 SQLAlchemy 执行语句数量。"""
        statements.append(args[2])

    event.listen(engine, "before_cursor_execute", count_statement)
    yield statements
    event.remove(engine, "before_cursor_execute", count_statement)


def _seed_rows(db_session, admin_user, project) -> None:
    """写入查询预算测试所需的数据。"""
    today = date.today()
    from app.db.base import utcnow

    for index in range(1, 13):
        item = Item(
            title=f"查询预算记录 {index}",
            dept_id=admin_user.dept_id,
            project_id=project.id,
            reporter_id=admin_user.id,
            assignee_id=admin_user.id,
            status="pending",
            priority="medium",
            last_activity_at=utcnow() - timedelta(days=index),
        )
        db_session.add(item)
    for index in range(1, 13):
        db_session.add(
            Worklog(
                item_id=index,
                project_id=project.id,
                dept_id=admin_user.dept_id,
                user_id=admin_user.id,
                work_date=today - timedelta(days=index),
                days=Decimal("1.0"),
                title=f"查询预算工时 {index}",
                content="查询预算",
            )
        )
    for index in range(1, 7):
        db_session.add(
            LibraryDocument(
                title=f"查询预算资料 {index}",
                category="other",
                dept_id=admin_user.dept_id,
                uploader_id=admin_user.id,
                project_id=project.id,
                status="active",
            )
        )
    db_session.commit()


def _count_queries(statements: list[str], db_session, action) -> int:
    """执行操作并返回产生的查询数量。"""
    db_session.expire_all()
    statements.clear()
    action()
    return len(statements)


def test_main_list_endpoints_stay_within_query_budget(
    db_session,
    admin_user,
    project,
    query_counter,
) -> None:
    """列表大小从 1 涨到 12 时，查询次数不能跟着涨。"""
    _seed_rows(db_session, admin_user, project)
    data_scope = resolve_data_scope(db_session, admin_user)

    def list_items() -> None:
        """执行记录列表查询。"""
        rows, _ = item_service.list_items(db_session, item_service.ItemFilters(), data_scope=data_scope)
        [ItemBrief.model_validate(row) for row in rows]

    def list_projects() -> None:
        """执行项目列表查询。"""
        project_service.list_project_summaries(db_session, data_scope=data_scope)

    def list_worklogs() -> None:
        """执行报工列表查询。"""
        rows, _ = worklog_service.list_worklogs(
            db_session,
            worklog_service.WorklogFilters(),
            data_scope=data_scope,
        )
        [WorklogOut.model_validate(row) for row in rows]

    def list_documents() -> None:
        """执行资料列表查询。"""
        rows, _ = document_service.list_documents(db_session, data_scope=data_scope)
        [LibraryDocumentBrief.model_validate(row) for row in rows]

    def list_users() -> None:
        """执行用户列表查询。"""
        user_service.list_users(db_session, data_scope=data_scope)

    budgets = {
        "记录列表": (list_items, 3),
        "项目汇总": (list_projects, 4),
        "工时列表": (list_worklogs, 3),
        "资料列表": (list_documents, 6),
        "用户列表": (list_users, 2),
    }

    for label, (action, budget) in budgets.items():
        actual = _count_queries(query_counter, db_session, action)
        assert actual <= budget, f"{label} 执行了 {actual} 条 SQL，超过预算 {budget}"
