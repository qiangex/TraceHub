"""测试库的目标验证。"""

import pytest
from conftest import _test_database_urls

APP_URL = "postgresql+psycopg://tracehub:secret@db.example.com:5432/tracehub"


@pytest.fixture(autouse=True)
def _reset_database():
    """这些校验在建立任何数据库连接前运行。"""


@pytest.mark.parametrize(
    "test_database_url",
    [
        None,
        "",
        "invalid",
        APP_URL,
        APP_URL.replace("/tracehub", "/postgres"),
        APP_URL.replace("/tracehub", "/tracehub_test?dbname=tracehub"),
        APP_URL.replace("/tracehub", "/tracehub_test?database=tracehub"),
        APP_URL.replace("/tracehub", "/other_test%22"),
        "sqlite:///tracehub_test",
    ],
)
def test_unsafe_database_url_is_rejected(test_database_url):
    with pytest.raises(ValueError, match="TEST_DATABASE_URL"):
        _test_database_urls(APP_URL, test_database_url)


def test_application_database_cannot_be_explicit_test_prefix():
    app_url = f"{APP_URL}_test"
    with pytest.raises(ValueError, match="独立"):
        _test_database_urls(app_url, app_url)


def test_test_database_allocation_preserves_query_and_isolates_runs():
    override = f"{APP_URL}_test?sslmode=disable&application_name=tracehub_pytest"
    admin, first = _test_database_urls(APP_URL, override)
    _, second = _test_database_urls(APP_URL, override)
    assert admin.database == "postgres"
    assert first.database.startswith("tracehub_test_")
    assert first.database != second.database
    assert admin.query == first.query == second.query == {"sslmode": "disable", "application_name": "tracehub_pytest"}
