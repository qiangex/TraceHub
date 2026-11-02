"""Create the library document domain.

Revision ID: 0009
Revises: 0008
Create Date: 2026-10-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.create_table(
        "library_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("uploader_id", sa.Integer(), nullable=True),
        sa.Column("current_version_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["uploader_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_library_documents_dept_id"), "library_documents", ["dept_id"], unique=False)
    op.create_index(op.f("ix_library_documents_deleted_at"), "library_documents", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_library_documents_project_id"), "library_documents", ["project_id"], unique=False)
    op.create_index(op.f("ix_library_documents_status"), "library_documents", ["status"], unique=False)
    op.create_index(op.f("ix_library_documents_uploader_id"), "library_documents", ["uploader_id"], unique=False)

    op.create_table(
        "library_document_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("preview_key", sa.String(length=512), nullable=True),
        sa.Column("searchable_pdf_key", sa.String(length=512), nullable=True),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("extension", sa.String(length=24), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("preview_status", sa.String(length=24), nullable=False),
        sa.Column("ocr_status", sa.String(length=24), nullable=False),
        sa.Column("index_status", sa.String(length=24), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("match_reason", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version_note", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "version_no", name="uq_library_version_no"),
    )
    op.create_index(
        "ix_library_versions_doc_created",
        "library_document_versions",
        ["document_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_library_document_versions_document_id"),
        "library_document_versions",
        ["document_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_library_document_versions_sha256"),
        "library_document_versions",
        ["sha256"],
        unique=False,
    )
    op.create_index(
        op.f("ix_library_document_versions_status"),
        "library_document_versions",
        ["status"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_library_documents_current_version",
        "library_documents",
        "library_document_versions",
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
        use_alter=True,
    )

    op.create_table(
        "library_upload_drafts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("batch_id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("uploader_id", sa.Integer(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("extension", sa.String(length=24), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("version_note", sa.Text(), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("chunks", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("preview_key", sa.String(length=512), nullable=True),
        sa.Column("searchable_pdf_key", sa.String(length=512), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("candidate_document_id", sa.Integer(), nullable=True),
        sa.Column("resolved_document_id", sa.Integer(), nullable=True),
        sa.Column("resolved_version_id", sa.Integer(), nullable=True),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("match_reason", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["candidate_document_id"], ["library_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_document_id"], ["library_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_version_id"], ["library_document_versions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["uploader_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_library_upload_drafts_batch_id"), "library_upload_drafts", ["batch_id"], unique=False)
    op.create_index(op.f("ix_library_upload_drafts_dept_id"), "library_upload_drafts", ["dept_id"], unique=False)
    op.create_index(
        op.f("ix_library_upload_drafts_project_id"),
        "library_upload_drafts",
        ["project_id"],
        unique=False,
    )
    op.create_index(op.f("ix_library_upload_drafts_sha256"), "library_upload_drafts", ["sha256"], unique=False)
    op.create_index(op.f("ix_library_upload_drafts_status"), "library_upload_drafts", ["status"], unique=False)

    op.create_table(
        "library_document_chunks",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("version_id", sa.Integer(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("locator", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("sheet_name", sa.String(length=255), nullable=True),
        sa.Column("row_from", sa.Integer(), nullable=True),
        sa.Column("row_to", sa.Integer(), nullable=True),
        sa.Column("ocr_used", sa.Boolean(), nullable=False),
        sa.Column("embedding_model", sa.String(length=128), nullable=True),
        sa.Column("embedding", postgresql.ARRAY(sa.Float()), nullable=True),
        sa.ForeignKeyConstraint(["version_id"], ["library_document_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "seq", name="uq_library_chunk_seq"),
    )
    op.execute("ALTER TABLE library_document_chunks ALTER COLUMN embedding TYPE vector(512) USING NULL")
    op.create_index(
        "ix_library_chunks_version",
        "library_document_chunks",
        ["version_id"],
        unique=False,
    )
    op.create_index(op.f("ix_library_document_chunks_page"), "library_document_chunks", ["page"], unique=False)
    op.execute(
        "CREATE INDEX ix_library_chunks_embedding_hnsw "
        "ON library_document_chunks USING hnsw (embedding vector_cosine_ops)"
    )
    op.execute(
        "CREATE INDEX ix_library_chunks_content_trgm "
        "ON library_document_chunks USING gin (content gin_trgm_ops)"
    )

    op.create_table(
        "library_document_item_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("relation_type", sa.String(length=24), nullable=False),
        sa.Column("locator", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("quote", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_id"], ["library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["library_document_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "item_id", "relation_type", name="uq_library_item_link"),
    )
    op.create_index(
        op.f("ix_library_document_item_links_document_id"),
        "library_document_item_links",
        ["document_id"],
        unique=False,
    )
    op.create_index(
        "ix_library_item_links_item",
        "library_document_item_links",
        ["item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_library_document_item_links_version_id"),
        "library_document_item_links",
        ["version_id"],
        unique=False,
    )

    op.create_table(
        "library_processing_jobs",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("draft_id", sa.Integer(), nullable=True),
        sa.Column("version_id", sa.Integer(), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(), nullable=False),
        sa.Column("locked_by", sa.String(length=128), nullable=True),
        sa.Column("lease_until", sa.DateTime(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["draft_id"], ["library_upload_drafts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["library_document_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_library_jobs_lease",
        "library_processing_jobs",
        ["status", "lease_until"],
        unique=False,
    )
    op.create_index(
        "ix_library_jobs_ready",
        "library_processing_jobs",
        ["status", "available_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_library_processing_jobs_draft_id"),
        "library_processing_jobs",
        ["draft_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_library_processing_jobs_version_id"),
        "library_processing_jobs",
        ["version_id"],
        unique=False,
    )

    op.create_table(
        "library_document_events",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_id", sa.Integer(), nullable=True),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_id"], ["library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["library_document_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_library_events_document",
        "library_document_events",
        ["document_id", "created_at"],
        unique=False,
    )

    op.execute(
        """
        UPDATE sys_menu
        SET order_num = 5
        WHERE route_name = 'records_search'
        """
    )
    op.execute(
        """
        INSERT INTO sys_menu (
            parent_id, menu_name, order_num, path, route_name, component,
            query_param, is_cache, menu_type, visible, status, perms, icon,
            active_menu, remark, created_at, updated_at
        )
        SELECT
            parent.id, '资料库', 4, '/records/library', 'records_library',
            'views/records/library/index.vue', NULL, 'Y', 'C', '0', '0', NULL,
            'mdi:bookshelf', NULL, '项目资料、版本和记录依据',
            now(), now()
        FROM sys_menu parent
        WHERE parent.menu_type = 'M'
          AND parent.path = '/records'
          AND NOT EXISTS (
              SELECT 1 FROM sys_menu existing WHERE existing.route_name = 'records_library'
          )
        """
    )
    op.execute(
        """
        INSERT INTO sys_role_menu (role_id, menu_id)
        SELECT DISTINCT role_id, library_menu.id
        FROM sys_role_menu ledger_grant
        JOIN sys_menu ledger_menu ON ledger_menu.id = ledger_grant.menu_id
        JOIN sys_menu library_menu ON library_menu.route_name = 'records_library'
        WHERE ledger_menu.route_name = 'records_ledger'
          AND NOT EXISTS (
              SELECT 1
              FROM sys_role_menu existing
              WHERE existing.role_id = ledger_grant.role_id
                AND existing.menu_id = library_menu.id
          )
        """
    )


def downgrade() -> None:
    op.drop_table("library_document_events")
    op.drop_table("library_processing_jobs")
    op.drop_table("library_document_item_links")
    op.drop_index("ix_library_chunks_content_trgm", table_name="library_document_chunks")
    op.drop_index("ix_library_chunks_embedding_hnsw", table_name="library_document_chunks")
    op.drop_table("library_document_chunks")
    op.drop_table("library_upload_drafts")
    op.drop_constraint(
        "fk_library_documents_current_version",
        "library_documents",
        type_="foreignkey",
    )
    op.drop_table("library_document_versions")
    op.drop_table("library_documents")
    op.execute("DELETE FROM sys_menu WHERE route_name = 'records_library'")
    op.execute("UPDATE sys_menu SET order_num = 4 WHERE route_name = 'records_search'")
