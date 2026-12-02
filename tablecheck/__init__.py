"""tablecheck —— 两份表按主键对齐比较。

>>> from tablecheck import compare
>>> r = compare(a, b, key=["姓名"], fields=["成绩"])
>>> r.summary()
'左有右无 1 · 右有左无 0 · 字段不符 2 · 主键重复 0'
"""
from .diff import Change, Result, Row, TableError, compare, format_text, norm, to_csv_rows

__all__ = ["compare", "Result", "Row", "Change", "TableError", "norm", "format_text", "to_csv_rows"]
__version__ = "0.1.0"
