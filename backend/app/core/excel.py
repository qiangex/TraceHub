"""Excel 文本单元格的安全处理。"""


def safe_excel_text(value: object) -> object:
    """阻止用户文本被 Excel 当作公式执行。"""
    if not isinstance(value, str):
        return value
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value
