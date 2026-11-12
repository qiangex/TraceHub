"""对象键约定、本地存储后端和旧文件迁移。"""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.core.storage import (
    LocalStorage,
    attachment_key,
    derived_key,
    document_derived_key,
    document_original_key,
    shard_for,
    staging_original_key,
)


def test_object_keys_use_domain_shards_and_separate_derived_files() -> None:
    """验证对象键按业务域分片并分离派生文件。"""
    assert shard_for(1) == "01"
    assert shard_for(257) == "01"
    assert attachment_key(42, ".PNG").startswith("ledger/attachments/2a/42/")
    assert document_original_key(7, 2, ".docx") == "library/documents/07/7/v2/original.docx"
    assert (
        document_derived_key(7, 2, "preview.pdf")
        == "library/documents/07/7/v2/derived/preview.pdf"
    )
    assert derived_key("library/staging/2026/11/batch/upload/original.md", "preview.pdf") == (
        "library/staging/2026/11/batch/upload/derived/preview.pdf"
    )


def test_staging_path_never_contains_user_supplied_name() -> None:
    """验证暂存路径不会包含用户提供的文件名。"""
    key = staging_original_key(
        "../../采购方案",
        ".pdf",
        upload_token="fixed",
        created_at=datetime(2026, 11, 4, tzinfo=UTC),
    )

    assert key == "library/staging/2026/11/aaec816395e93b5f6f81/fixed/original.pdf"
    assert "采购方案" not in key


def test_local_storage_rejects_traversal_and_supports_prefix_lifecycle(tmp_path: Path) -> None:
    """验证本地存储拒绝路径穿越并支持前缀生命周期操作。"""
    storage = LocalStorage(tmp_path)
    storage.write_bytes("ledger/attachments/01/1/a.txt", b"alpha")
    storage.copy("ledger/attachments/01/1/a.txt", "ledger/attachments/01/1/b.txt")

    assert {item.key for item in storage.iter_objects("ledger/attachments/01/1")} == {
        "ledger/attachments/01/1/a.txt",
        "ledger/attachments/01/1/b.txt",
    }
    storage.delete_prefix("ledger/attachments/01/1")
    assert list(storage.iter_objects("ledger/attachments/01/1")) == []

    with pytest.raises(ValueError):
        storage.write_bytes("../outside.txt", b"nope")


