"""配置解析与生产环境安全校验。"""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy.engine import Engine, make_url

from alembic import command
from app.core.config import Settings, settings

DATABASE_URL = "postgresql+psycopg://tracehub:Strong-Db-Pass-2026%21@db.example.com:5432/tracehub"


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


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    """开发环境缺少连接串时也应立即报错。"""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="database_url"):
        Settings(_env_file=None, environment="development")


@pytest.mark.parametrize(
    "database_url",
    [
        "",
        "sqlite:///tracehub",
        "postgresql://tracehub@db.example.com/tracehub",
        "postgresql+psycopg://tracehub@db.example.com:bad/tracehub",
        "postgresql+psycopg://tracehub@db.example.com",
        f"{DATABASE_URL}?dbname=other_database",
    ],
)
def test_invalid_external_database_url_is_rejected(database_url: str) -> None:
    """应用要求显式配置可解析的 PostgreSQL 目标。"""
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(database_url=database_url)


def test_database_urls_can_be_read_from_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """开发与测试连接串均可由同一 .env 显式指定。"""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    database_url = "postgresql+psycopg://tracehub:p%40ss%3A%2Fword@db.example.com/tracehub?sslmode=require"
    test_database_url = DATABASE_URL.replace("/tracehub", "/tracehub_test")
    env_file = tmp_path / ".env"
    env_file.write_text(f"DATABASE_URL={database_url}\nTEST_DATABASE_URL={test_database_url}\n")

    config = Settings(_env_file=env_file, environment="development")

    assert config.database_url == database_url
    assert make_url(config.database_url).password == "p@ss:/word"
    assert config.test_database_url == test_database_url


def test_production_rejects_weak_secret_key() -> None:
    """验证生产环境会拒绝弱密钥。"""
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            environment="production",
            secret_key="short-secret",
            database_url=DATABASE_URL,
        )


def test_production_accepts_database_password_without_strength_check() -> None:
    """验证生产环境不在配置加载阶段校验数据库口令强度。"""
    for password in ("tracehub", "short-pass"):
        config = Settings(
            environment="production",
            secret_key="A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6",
            database_url=DATABASE_URL.replace("Strong-Db-Pass-2026%21", password),
        )
        assert make_url(config.database_url).password == password


def test_production_rejects_invalid_initial_admin_password() -> None:
    """生产初始管理员密码限定长度并禁止首尾空白。"""
    for password in ("short", " leading-and-trailing ", "x" * 73):
        with pytest.raises(ValueError, match="TRACEHUB_INITIAL_ADMIN_PASSWORD"):
            Settings(
                environment="production",
                secret_key="A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6",
                database_url=DATABASE_URL,
                initial_admin_password=password,
            )


def test_empty_initial_admin_password_is_treated_as_unset() -> None:
    """验证 Compose 的空默认值会被视作未配置。"""
    config = Settings(
        environment="production",
        secret_key="A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6",
        database_url=DATABASE_URL,
        initial_admin_password="",
    )

    assert config.initial_admin_password is None


def test_initial_admin_password_can_be_read_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证部署环境变量会映射到初始管理员密码配置。"""
    monkeypatch.setenv("TRACEHUB_INITIAL_ADMIN_PASSWORD", "x" * 16)

    config = Settings(
        _env_file=None,
        environment="development",
        database_url=DATABASE_URL,
    )

    assert config.initial_admin_password == "x" * 16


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
