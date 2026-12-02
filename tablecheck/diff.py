"""两份表按主键对齐比较，输出四类差异。

设计原则：
1. 纯函数，不碰文件、不碰网络、不依赖 pandas —— 13 KB 的代码能一眼读完；
2. 结果**保持左表原始顺序** —— 核对完还要按原顺序交回去，这是真实需求；
3. 比较前做一次归一化（去空格、数字统一），否则 "90" 与 "90 " 会被当成差异。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence


class TableError(ValueError):
    """表格本身有问题（缺列、空表、主键重复且未声明）。"""


def norm(value) -> str:
    """归一化：None → 空串；数字去掉多余小数；字符串去首尾空格。"""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def norm_key(parts: Sequence) -> tuple:
    return tuple(norm(p) for p in parts)


@dataclass
class Row:
    index: int                 # 在左表中的位置（从 1 开始，给用户看行号）
    key: tuple
    data: dict


@dataclass
class Change:
    index: int
    key: tuple
    field: str
    before: str
    after: str


@dataclass
class Result:
    missing: list = field(default_factory=list)     # 左有右无
    extra: list = field(default_factory=list)       # 右有左无
    changed: list = field(default_factory=list)     # 都有但字段不同
    duplicated: dict = field(default_factory=dict)  # 键 → 出现次数

    @property
    def total_issues(self) -> int:
        return len(self.missing) + len(self.extra) + len(self.changed) + len(self.duplicated)

    @property
    def clean(self) -> bool:
        return self.total_issues == 0

    def summary(self) -> str:
        return (
            f"左有右无 {len(self.missing)} · 右有左无 {len(self.extra)} · "
            f"字段不符 {len(self.changed)} · 主键重复 {len(self.duplicated)}"
        )


def _require(rows: list, columns: Sequence[str], side: str):
    if not rows:
        return
    head = set(rows[0].keys())
    lack = [c for c in columns if c not in head]
    if lack:
        raise TableError(f"{side}缺少列：{'、'.join(lack)}（实际列：{'、'.join(sorted(head))}）")


def compare(
    left: list[dict],
    right: list[dict],
    key: Sequence[str],
    fields: Sequence[str] | None = None,
) -> Result:
    """比较两张表。

    key    主键列（可多列组合，如 ["姓名", "手机号"]）
    fields 需要比对的字段；None 表示除主键外全部字段
    """
    key = list(key)
    if not key:
        raise TableError("至少要指定一个主键列")

    _require(left, key, "左表")
    _require(right, key, "右表")

    if fields is None:
        fields = [c for c in left[0].keys() if c not in key] if left else []
    fields = list(fields)

    left_map, right_map = {}, {}
    result = Result()

    # 建索引时同时统计重复主键
    for i, row in enumerate(left, start=1):
        k = norm_key([row.get(c) for c in key])
        if k in left_map:
            result.duplicated[k] = result.duplicated.get(k, 1) + 1
        else:
            left_map[k] = Row(index=i, key=k, data=row)

    for row in right:
        k = norm_key([row.get(c) for c in key])
        if k in right_map:
            result.duplicated[k] = result.duplicated.get(k, 1) + 1
        else:
            right_map[k] = Row(index=0, key=k, data=row)

    # 左有右无：按左表顺序输出，方便按原表核对
    for k, lrow in left_map.items():
        if k not in right_map:
            result.missing.append(lrow)

    # 右有左无
    for k, rrow in right_map.items():
        if k not in left_map:
            result.extra.append(rrow)

    # 字段级对比：同样按左表顺序
    for k, lrow in left_map.items():
        rrow = right_map.get(k)
        if not rrow:
            continue
        for f in fields:
            before, after = norm(lrow.data.get(f)), norm(rrow.data.get(f))
            if before != after:
                result.changed.append(Change(lrow.index, k, f, before, after))

    return result


def to_csv_rows(result: Result, key_names: Sequence[str]) -> list[list[str]]:
    """导出为可直接粘进 Excel 的行；不依赖 csv 模块，便于调用方自己写文件。"""
    head = ["类型", "行号", *key_names, "字段", "左表值", "右表值"]
    rows = [head]
    for r in result.missing:
        rows.append(["左有右无", str(r.index), *map(norm, r.key), "", "", ""])
    for r in result.extra:
        rows.append(["右有左无", "", *map(norm, r.key), "", "", ""])
    for c in result.changed:
        rows.append(["字段不符", str(c.index), *map(norm, c.key), c.field, c.before, c.after])
    for k, n in result.duplicated.items():
        rows.append(["主键重复", "", *map(norm, k), f"出现 {n} 次", "", ""])
    return rows


def format_text(result: Result, key_names: Sequence[str], limit: int = 8) -> str:
    """终端里直接看的结果摘要。"""
    if result.clean:
        return "✓ 两份表完全一致（按主键与字段逐项比对）"

    lines = [result.summary(), ""]
    shown = 0
    for r in result.missing[:limit]:
        lines.append(f"  左有右无  第 {r.index} 行  {' / '.join(map(norm, r.key))}")
        shown += 1
    for r in result.extra[:limit]:
        lines.append(f"  右有左无  {' / '.join(map(norm, r.key))}")
        shown += 1
    for c in result.changed[:limit]:
        lines.append(
            f"  字段不符  第 {c.index} 行  {' / '.join(map(norm, c.key))}  "
            f"{c.field}：{c.before or '（空）'} → {c.after or '（空）'}"
        )
        shown += 1
    for k, n in list(result.duplicated.items())[:limit]:
        lines.append(f"  主键重复  {' / '.join(map(norm, k))}  出现 {n} 次")
        shown += 1
    if result.total_issues > shown:
        lines.append(f"  … 还有 {result.total_issues - shown} 条，用 --csv 导出查看")
    return "\n".join(lines)
