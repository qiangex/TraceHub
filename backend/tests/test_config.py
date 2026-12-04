"""配置解析与生产环境安全校验。"""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy.engine import Engine, make_url

from alembic import command
from app.core.config import Settings, build_database_url, settings


def test_default_storage_dir_lives_in_repository_data_directory() -> None:
    """验证默认存储目录位于仓库 data 目录。"""
    project_root = Path(__file__).resolve().parents[2]

    assert Settings.model_config["env_file"] == project_root / ".env"
    assert Settings.model_fields["storage_dir"].default == project_root / "data" / "uploads"
    assert Settings.model_fields["storage_backend"].default == "local"


def test_relative_storage_paths_use_repo_root() -> None:
    """验证相对存储路径以仓库根目录为基准解析。"""
    project_root = Path(__file__).resolve().parents[2]
    settings = Settings(storage_dir="data/uploads", library_embedding_cache_dir=".cache/fastembed")

    assert settings.storage_dir == project_root / "data" / "uploads"
    assert settings.library_embedding_cache_dir == project_root / ".cache" / "fastembed"


def test_comma_separated_cors_origins_are_supported() -> None:
    """验证逗号分隔的 CORS 来源配置可以正常解析。"""
    settings = Settings(cors_origins="http://localhost:9527, http://127.0.0.1:9527")

    assert settings.cors_origins == ["http://localhost:9527", "http://127.0.0.1:9527"]


def test_database_url_encodes_credentials() -> None:
    """验证数据库 URL 构造会编码凭据并可回读。"""
    password = "p@ss:/?#[] word"
    url = build_database_url("trace user", password, "db.example.com", 5432, "tracehub")

    parsed = make_url(url)
    assert parsed.username == "trace user"
    assert parsed.password == password
    assert parsed.host == "db.example.com"
    assert parsed.database == "tracehub"


def test_postgres_url_keeps_password() -> None:
    """验证分项数据库配置会生成未脱敏的连接串。"""
    settings = Settings(
        _env_file=None,
        postgres_user="tracehub",
        postgres_password="p@ss:/word",
        postgres_host="127.0.0.1",
        postgres_port=55432,
        postgres_db="tracehub",
    )

    parsed = make_url(settings.database_url)
    assert parsed.password == "p@ss:/word"
    assert "***" not in settings.database_url


def test_production_rejects_weak_secret_key() -> None:
    """验证生产环境会拒绝弱密钥。"""
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            environment="production",
            secret_key="short-secret",
            database_url=build_database_url(
                "tracehub", "Strong-Db-Pass-2026!", "127.0.0.1", 5432, "tracehub"
            ),
        )


def test_production_rejects_weak_or_short_database_password() -> None:
    """验证生产环境会拒绝弱密码或过短密码。"""
    for password in ("tracehub", "short-pass"):
        with pytest.raises(ValueError, match="数据库密码"):
            Settings(
                environment="production",
                secret_key="A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6",
                database_url=build_database_url(
                    "tracehub", password, "127.0.0.1", 5432, "tracehub"
                ),
            )


def test_production_rejects_unencoded_at_sign_in_database_url() -> None:
    """验证生产环境会拒绝未编码 @ 的数据库连接串。"""
    with pytest.raises(ValueError, match="未编码的 @"):
        Settings(
            environment="production",
            secret_key="A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6",
            database_url="postgresql+psycopg://tracehub:p@ss@127.0.0.1:5432/tracehub",
        )


def test_alembic_accepts_percent_encoded_database_url(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    """Alembic 应保留数据库 URL 中已经编码的字符。"""
    url = engine.url.update_query_dict({"application_name": "tracehub @% migration"})
    monkeypatch.setattr(settings, "database_url", url.render_as_string(hide_password=False))
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")

    command.current(config)
