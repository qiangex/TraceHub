"""对象键约定和本地存储后端。"""

from pathlib import Path

import pytest

from app.core.storage import (
    LocalStorage,
    attachment_key,
    derived_key,
    document_derived_key,
    document_original_key,
    staging_original_key,
)


def test_object_keys_stay_short_and_separate_derived_files() -> None:
    """验证对象键按业务域直接归属，并分离派生文件。"""
    assert attachment_key(42, ".PNG").startswith("ledger/42/")
    assert document_original_key(7, 2, ".docx") == "docs/7/v2/original.docx"
    assert document_derived_key(7, 2, "preview.pdf") == "docs/7/v2/derived/preview.pdf"
    assert derived_key("stage/batch/upload/original.md", "preview.pdf") == (
        "stage/batch/upload/derived/preview.pdf"
    )


def test_staging_path_never_contains_user_supplied_name() -> None:
    """验证暂存路径不会包含用户提供的文件名。"""
    key = staging_original_key("../../采购方案", ".pdf", upload_token="fixed")

    assert key == "stage/aaec816395e93b5f6f81/fixed/original.pdf"
    assert "采购方案" not in key


def test_local_storage_guards_path_and_prefix(tmp_path: Path) -> None:
    """验证本地存储拒绝路径穿越并支持前缀生命周期操作。"""
    storage = LocalStorage(tmp_path)
    storage.write_bytes("ledger/1/a.txt", b"alpha")
    storage.copy("ledger/1/a.txt", "ledger/1/b.txt")

    assert {item.key for item in storage.iter_objects("ledger/1")} == {
        "ledger/1/a.txt",
        "ledger/1/b.txt",
    }
    storage.delete_prefix("ledger/1")
    assert list(storage.iter_objects("ledger/1")) == []

    with pytest.raises(ValueError):
        storage.write_bytes("../outside.txt", b"nope")


def test_purge_expired_only_removes_valid_import_batches(tmp_path: Path, monkeypatch) -> None:
    """验证过期清理只删除合法导入批次，不误删同目录下的其他文件。"""
    import os
    import time

    from app.core import storage as storage_module
    from app.services.library.parsing import assets

    monkeypatch.setattr(storage_module.settings, "storage_dir", tmp_path / "uploads")
    storage = storage_module.get_storage()
    stale = time.time() - assets.IMPORT_RETENTION_SECONDS - 60
    batch_id = "20261119041921e69e850d76f24fdab157f91a7e2c55b2"
    keys = [
        f"imports/{batch_id}/a.png",
        "imports/README.md",
        "imports/not-a-batch/a.png",
    ]
    for key in keys:
        storage.write_bytes(key, b"x")
        os.utime(storage._path(key), (stale, stale))

    assets.purge_expired()

    remaining = {item.key for item in storage.iter_objects("imports")}
    assert f"imports/{batch_id}/a.png" not in remaining
    assert remaining == {"imports/README.md", "imports/not-a-batch/a.png"}
