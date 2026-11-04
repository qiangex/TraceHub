from pathlib import Path

from app.core.config import Settings


def test_default_storage_dir_lives_in_repository_data_directory() -> None:
    project_root = Path(__file__).resolve().parents[2]

    assert Settings.model_config["env_file"] == project_root / ".env"
    assert Settings.model_fields["storage_dir"].default == project_root / "data" / "uploads"
    assert Settings.model_fields["storage_backend"].default == "local"


def test_relative_storage_paths_are_resolved_from_repository_root() -> None:
    project_root = Path(__file__).resolve().parents[2]
    settings = Settings(storage_dir="data/uploads", library_embedding_cache_dir=".cache/fastembed")

    assert settings.storage_dir == project_root / "data" / "uploads"
    assert settings.library_embedding_cache_dir == project_root / ".cache" / "fastembed"


def test_comma_separated_cors_origins_are_supported() -> None:
    settings = Settings(cors_origins="http://localhost:9527, http://127.0.0.1:9527")

    assert settings.cors_origins == ["http://localhost:9527", "http://127.0.0.1:9527"]
