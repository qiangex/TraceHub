"""提交说明里的 TH-123 引用解析。"""

from app.services.item_refs import collect_referenced_items, referenced_item_ids


def test_reference_adjacent_to_chinese_matches():
    # 用 \b 的旧正则把汉字当单词字符，"修复导出问题TH-128" 匹配不到，这里盯住这个回归。
    assert referenced_item_ids("修复导出问题TH-128") == [128]


def test_multiple_references_keep_order_and_dedupe():
    assert referenced_item_ids("TH-5、TH-12、TH-5") == [5, 12]


def test_reference_is_case_insensitive():
    assert referenced_item_ids("th-009 done") == [9]


def test_reference_keeps_the_full_digit_run():
    # 不能把 TH-1280 截成 128；也不该把别的单词尾巴当成引用
    assert referenced_item_ids("TH-1280") == [1280]
    assert referenced_item_ids("abcTH-1") == []
    assert referenced_item_ids("TH-") == []


def test_reference_at_string_boundaries_matches():
    assert referenced_item_ids("TH-1") == [1]
    assert referenced_item_ids("done TH-1.") == [1]


def test_collect_referenced_items_skips_missing_and_deleted(client, auth_headers, db_session):
    kept = client.post("/api/v1/items", json={"title": "保留"}, headers=auth_headers).json()
    removed = client.post("/api/v1/items", json={"title": "已删除"}, headers=auth_headers).json()
    assert client.delete(f"/api/v1/items/{removed['id']}", headers=auth_headers).status_code == 204

    db_session.expire_all()
    text = f"TH-{kept['id']} TH-{removed['id']} TH-999999"
    items = collect_referenced_items(db_session, text)
    assert [item.id for item in items] == [kept["id"]]
