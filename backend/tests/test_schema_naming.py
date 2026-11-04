"""数据库表名规范的回归检查。"""

import app.models  # noqa: F401  让 Base.metadata 收集全部模型
from app.db.base import Base

ALLOWED_PREFIXES = ("sys_", "ledger_", "library_", "ai_")
OLD_TABLES = {
    "items",
    "projects",
    "tags",
    "attachments",
    "worklogs",
    "update_logs",
    "item_tags",
    "ai_provider",
    "ai_call_log",
    "library_document_versions",
    "library_document_chunks",
    "library_document_events",
    "library_processing_jobs",
    "library_upload_drafts",
    "library_document_item_links",
    "document_import_tasks",
    "document_import_task_items",
}
OLD_MODEL_NAMES = {
    "DocumentImportTask",
    "DocumentImportTaskItem",
    "LibraryDocumentVersion",
    "LibraryDocumentChunk",
    "LibraryDocumentEvent",
    "LibraryUploadDraft",
    "LibraryProcessingJob",
}


def test_table_names_use_domain_prefix_and_short_segments() -> None:
    """非系统表必须有域前缀，表名不超过 24 字符。"""
    table_names = set(Base.metadata.tables)

    assert not table_names & OLD_TABLES
    for table_name in table_names:
        assert table_name.startswith(ALLOWED_PREFIXES), table_name
        assert len(table_name) <= 24, table_name
        if not table_name.startswith("sys_"):
            assert len(table_name.split("_")) >= 2, table_name


def test_model_class_names_match_standardized_entities() -> None:
    """模型类名不能再回退到旧表名对应的长名称。"""
    model_names = {mapper.class_.__name__ for mapper in Base.registry.mappers}

    assert not model_names & OLD_MODEL_NAMES
