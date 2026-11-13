"""跨路由复用的业务菜单集合。"""

ITEM_READ_MENUS = ("inbox", "ledger_items", "ledger_board", "search", "summary_worklogs")
ITEM_DETAIL_MENUS = (*ITEM_READ_MENUS, "library_documents")
ITEM_WRITE_MENUS = ("inbox", "ledger_items", "ledger_board")

OPS_READ_MENUS = ("ops_units",)
OPS_WRITE_MENUS = ("ops_units",)
