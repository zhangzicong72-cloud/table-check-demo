"""命令行入口：

    python -m tablecheck 左表.csv 右表.csv --key 姓名 --fields 成绩,场次
"""
import argparse
import csv
import sys
from pathlib import Path

from .diff import TableError, compare, format_text, to_csv_rows


def read_csv(path):
    """读 CSV，兼容 UTF-8 BOM 与 GBK。"""
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"文件不存在：{path}")
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with p.open("r", encoding=enc, newline="") as fh:
                return list(csv.DictReader(fh))
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"无法识别编码：{path}（请转成 UTF-8）")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tablecheck", description="两份表按主键对齐比较")
    ap.add_argument("left", help="左表（基准表，结果按它的顺序输出）")
    ap.add_argument("right", help="右表（被核对表）")
    ap.add_argument("--key", required=True, help="主键列，多列用逗号分隔，如 姓名,手机号")
    ap.add_argument("--fields", default=None, help="要比对的字段，逗号分隔；默认全部非主键列")
    ap.add_argument("--csv", dest="csv_out", default=None, help="把差异导出到 CSV")
    args = ap.parse_args(argv)

    keys = [k.strip() for k in args.key.split(",") if k.strip()]
    fields = [f.strip() for f in args.fields.split(",")] if args.fields else None

    left, right = read_csv(args.left), read_csv(args.right)
    try:
        result = compare(left, right, key=keys, fields=fields)
    except TableError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2

    print(format_text(result, keys))

    if args.csv_out:
        with open(args.csv_out, "w", encoding="utf-8-sig", newline="") as fh:
            csv.writer(fh).writerows(to_csv_rows(result, keys))
        print(f"\n已导出：{args.csv_out}")

    return 0 if result.clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
