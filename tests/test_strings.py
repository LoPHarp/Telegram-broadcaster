import re
from pathlib import Path

from rassylka import errors
from rassylka.strings import EN, RU, tr

ROOT = Path(__file__).resolve().parents[1] / "rassylka"


def test_same_keys_in_both_languages():
    assert set(RU) == set(EN)


def test_placeholders_match():
    for k in RU:
        assert set(re.findall(r"\{\d\}", RU[k])) == set(re.findall(r"\{\d\}", EN[k])), k


def test_list_strings_have_same_length():
    for k in ("wd_short", "wd_abbr", "wd_full", "months", "months_gen"):
        if k in RU:
            assert len(RU[k].split(",")) == len(EN[k].split(",")), k


def _used_keys():
    keys = set()
    for f in (ROOT / "ui" / "qml").glob("*.qml"):
        s = f.read_text(encoding="utf-8")
        keys |= set(re.findall(r"backend\.s\.([A-Za-z_0-9]+)", s))
        keys |= set(re.findall(r"Theme\.tr\(\"([a-z_0-9]+)\"", s))
    for f in list(ROOT.glob("*.py")) + list((ROOT / "ui").glob("*.py")):
        s = f.read_text(encoding="utf-8")
        keys |= set(re.findall(r"self\.t\(\"([a-z_0-9]+)\"", s))
        keys |= set(re.findall(r"\btr\([A-Za-z_.]+, \"([a-z_0-9]+)\"", s))
    return keys


def test_every_used_key_exists():
    missing = sorted(k for k in _used_keys() if k not in RU)
    assert not missing


def test_error_and_status_keys_exist():
    codes = {c.code for c in vars(errors).values() if isinstance(c, type) and hasattr(c, "code")}
    for code in codes:
        assert f"err_{code}" in RU, code
    for st in ("planned", "rescheduled", "sent", "sent_late", "error", "skipped"):
        assert f"st_{st}" in RU, st


def test_tr_formats_and_falls_back():
    assert tr("en", "app_name") == EN["app_name"]
    assert tr("xx", "app_name") == RU["app_name"]
    assert tr("ru", "no_such_key") == "no_such_key"


def test_no_key_is_written_twice():
    """A repeated key silently replaces the first text (this showed «Пустой вариант» instead of «Ничего не найдено»)."""
    import ast
    import pathlib
    src = pathlib.Path(__file__).parent.parent / "rassylka" / "strings.py"
    for node in ast.walk(ast.parse(src.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Dict):
            keys = [k.value for k in node.keys if isinstance(k, ast.Constant)]
            dups = {k for k in keys if keys.count(k) > 1}
            assert not dups, dups
