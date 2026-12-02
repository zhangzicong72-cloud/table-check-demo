# tablecheck · 两份表按主键对齐比较

一个 300 行、零依赖的 Python 小库：把「报名表」和「成绩表」按主键对齐，输出**四类差异**——
左有右无、右有左无、字段不符、主键重复。适合放进代码面试：读得完，也有真实的边界要处理。

```bash
$ python -m tablecheck examples/roster.csv examples/scores.csv --key 姓名 --fields 场次,成绩
左有右无 1 · 右有左无 1 · 字段不符 2 · 主键重复 0

  左有右无  第 5 行  erin
  右有左无  frank
  字段不符  第 2 行  bob  场次：上午 → 下午
  字段不符  第 4 行  dave  成绩：65 → 90
```

## 三个真实约束

**1. 结果必须保持左表顺序**
核对完的表要交回去归档，顺序被打乱等于重排一遍。所以遍历以左表为准，右表只建索引。

**2. 主键常常不是一列**
「姓名」会重名，「手机号」可能填错。库里支持任意多列组合做主键，并单独报出**重复主键**，
而不是默默让后一条覆盖前一条。

**3. 比较前必须归一化**
`90` / `"90"` / `" 90 "` / `90.0` 是同一个人填的同一个分数。`norm()` 统一处理，
否则差异列表会被格式噪音淹没。

## 作为库使用

```python
from tablecheck import compare, format_text, to_csv_rows

result = compare(left_rows, right_rows, key=["姓名", "手机号"], fields=["成绩"])

result.clean          # True 表示完全一致
result.summary()      # '左有右无 0 · 右有左无 1 · 字段不符 2 · 主键重复 0'
result.changed[0]     # Change(index=2, key=('bob',), field='成绩', before='78', after='90')
print(format_text(result, ["姓名"]))
rows = to_csv_rows(result, ["姓名"])   # 直接写进 CSV / Excel
```

`left_rows` / `right_rows` 就是 `list[dict]`，从 CSV、Excel（`openpyxl`）、数据库读出来都行——
库本身不绑定任何数据源。

## 命令行

```bash
pip install -e .            # 或直接 python -m tablecheck
tablecheck 左表.csv 右表.csv --key 姓名 --fields 成绩,场次
tablecheck 左表.csv 右表.csv --key 姓名,手机号 --csv 差异.csv
```

- 自动识别 `UTF-8 / UTF-8-BOM / GBK`
- 有差异时退出码 `1`，完全一致时 `0`，可直接接进脚本流水线
- `--csv` 导出带 BOM 的 CSV，Excel 双击不乱码

## 测试

```bash
pytest -q      # 16 passed
```

覆盖的边界（都是真实踩过的）：

| 用例 | 说明 |
|---|---|
| 顺序保持 | 乱序输入，输出仍按左表行序 |
| 复合主键 | 同名不同手机号不被合并 |
| 重复主键 | 单列做主键时能报出「出现 N 次」，不静默覆盖 |
| 空值一致 | `""` 与 `None` 视为同一种「空」 |
| 数字与字符串 | `90` 与 `"90"` 不报差异 |
| 空表 | 左右任一为空都能给出全量差异，而不是抛异常 |
| 缺列 | 报错要能一眼看出缺哪列、实际有哪些列 |

## 目录

```
table-check-demo/
├─ tablecheck/
│  ├─ diff.py     核心算法（归一化 / 建索引 / 四类差异 / 导出）
│  ├─ cli.py      命令行：CSV 读取、编码兜底、退出码
│  └─ __init__.py 对外 API
├─ tests/test_diff.py   16 个用例
├─ examples/            roster.csv / scores.csv（含刻意的差异）
└─ pyproject.toml
```

## 为什么不用 pandas

在只做一次合并比对时，pandas 是负担：几十 MB 的依赖、隐式的类型转换（`"90"` 与 `90` 的坑）、
还要处理 `SettingWithCopyWarning`。这个场景的数据量（几千行）用 `dict` + `set` 就够，
启动时间和可读性都更好。

如果要做多表 join、透视、分组聚合，那当然该用 pandas——工具要对场景。

## License

MIT
