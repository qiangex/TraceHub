from pathlib import Path

from app.core.config import Settings


def test_default_storage_dir_lives_in_repository_data_directory() -> None:
    project_root = Path(__file__).resolve().parents[2]

    assert Settings.model_fields["storage_dir"].default == project_root / "data" / "uploads"
