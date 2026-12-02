"""核心比较的边界用例。这些就是真实核对里最容易出错的地方。"""
import pytest

from tablecheck import TableError, compare, format_text, norm, to_csv_rows


def rows(*items, cols=("姓名", "场次", "成绩")):
    return [dict(zip(cols, it)) for it in items]


def test_identical_tables_are_clean():
    a = rows(("alice", "上午", "92"), ("bob", "上午", "78"))
    r = compare(a, a, key=["姓名"], fields=["场次", "成绩"])
    assert r.clean
    assert "完全一致" in format_text(r, ["姓名"])


def test_missing_and_extra():
    left = rows(("alice", "上午", "92"), ("bob", "上午", "78"))
    right = rows(("alice", "上午", "92"), ("carol", "下午", "88"))
    r = compare(left, right, key=["姓名"])
    assert [x.key[0] for x in r.missing] == ["bob"]
    assert [x.key[0] for x in r.extra] == ["carol"]


def test_preserves_left_order():
    """结果必须按左表顺序——核对完要按原顺序交回去。"""
    left = rows(("c", "上午", "1"), ("a", "上午", "2"), ("b", "上午", "3"))
    right = rows(("a", "上午", "2"))
    r = compare(left, right, key=["姓名"])
    assert [x.key[0] for x in r.missing] == ["c", "b"]


def test_changed_field():
    left = rows(("alice", "上午", "92"))
    right = rows(("alice", "下午", "92"))
    r = compare(left, right, key=["姓名"], fields=["场次", "成绩"])
    assert len(r.changed) == 1
    c = r.changed[0]
    assert (c.field, c.before, c.after) == ("场次", "上午", "下午")


def test_multiple_fields_changed():
    left = rows(("alice", "上午", "92"))
    right = rows(("alice", "下午", "60"))
    r = compare(left, right, key=["姓名"])
    assert len(r.changed) == 2


def test_composite_key_matches_correctly():
    """同名不同手机号，必须靠复合主键区分。"""
    def mk(name, phone, score):
        return {"姓名": name, "手机号": phone, "成绩": score}

    left = [mk("张伟", "13800000001", "90"), mk("张伟", "13800000002", "70")]
    right = [mk("张伟", "13800000002", "70"), mk("张伟", "13800000001", "90")]
    r = compare(left, right, key=["姓名", "手机号"])
    assert r.clean, r.summary()


def test_single_key_would_collide():
    """只用姓名做主键时，同名的两行会被记为重复主键（这是真实场景的坑）。"""
    def mk(phone, score):
        return {"姓名": "张伟", "手机号": phone, "成绩": score}

    left = [mk("13800000001", "90"), mk("13800000002", "70")]
    r = compare(left, left, key=["姓名"])
    assert r.duplicated, "应检出重复主键"


def test_normalizes_spaces_and_numbers():
    left = [{"姓名": " alice ", "成绩": 90}]
    right = [{"姓名": "alice", "成绩": "90"}]
    r = compare(left, right, key=["姓名"], fields=["成绩"])
    assert r.clean, r.summary()


def test_empty_string_vs_missing_value():
    left = [{"姓名": "erin", "成绩": ""}]
    right = [{"姓名": "erin", "成绩": None}]
    r = compare(left, right, key=["姓名"], fields=["成绩"])
    assert r.clean


def test_empty_right_table():
    left = rows(("a", "上午", "1"), ("b", "上午", "2"))
    r = compare(left, [], key=["姓名"])
    assert len(r.missing) == 2 and not r.extra


def test_empty_left_table():
    right = rows(("a", "上午", "1"))
    r = compare([], right, key=["姓名"])
    assert len(r.extra) == 1


def test_missing_column_raises_readable_error():
    with pytest.raises(TableError) as e:
        compare([{"姓名": "a"}], [{"名字": "a"}], key=["姓名"])
    msg = str(e.value)
    assert "缺少列" in msg and "实际列" in msg


def test_empty_key_raises():
    with pytest.raises(TableError):
        compare([{"a": 1}], [{"a": 1}], key=[])


def test_norm_rules():
    assert norm(None) == ""
    assert norm(90.0) == "90"
    assert norm("  x ") == "x"
    assert norm(3.5) == "3.5"


def test_csv_export_shape():
    left = rows(("alice", "上午", "92"))
    right = rows(("alice", "下午", "92"))
    r = compare(left, right, key=["姓名"], fields=["场次"])
    data = to_csv_rows(r, ["姓名"])
    assert data[0][0] == "类型"
    assert data[1][0] == "字段不符" and data[1][-2:] == ["上午", "下午"]


def test_summary_counts():
    left = rows(("a", "上午", "1"), ("b", "上午", "2"))
    right = rows(("b", "下午", "2"), ("c", "上午", "3"))
    r = compare(left, right, key=["姓名"])
    assert r.total_issues == 3
    assert "左有右无 1" in r.summary()
