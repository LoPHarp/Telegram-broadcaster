"""Interface variants (Пульт / Планировщик / Мессенджер / Классический): the choice is saved, the default is Пульт."""
from tests.test_backend import bk, qapp  # noqa: F401  (fixtures)


def test_default_variant_is_pult(bk):  # noqa: F811
    st = bk.settings
    assert st["uiVariant"] == "pult"
    assert st["uiVariants"] == ["pult", "planner", "messenger", "classic"]


def test_variant_is_saved_and_unknown_ignored(bk):  # noqa: F811
    for v in ("planner", "messenger", "classic", "pult"):
        bk.setSetting("uiVariant", v)
        assert bk.settings["uiVariant"] == v
        assert bk.repo.get("ui_variant") == v
    bk.setSetting("uiVariant", "nonsense")
    assert bk.settings["uiVariant"] == "pult"


def test_broken_stored_value_falls_back_to_pult(bk):  # noqa: F811
    bk.repo.set("ui_variant", "zzz")
    assert bk.settings["uiVariant"] == "pult"
