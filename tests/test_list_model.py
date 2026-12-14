from rassylka.ui.models import ListModel


def _record(m):
    ev = []
    m.dataChanged.connect(lambda a, b, *r: ev.append(("changed", a.row())))
    m.rowsInserted.connect(lambda p, a, b: ev.append(("insert", a)))
    m.rowsRemoved.connect(lambda p, a, b: ev.append(("remove", a)))
    m.modelReset.connect(lambda: ev.append(("reset",)))
    return ev


def test_updates_in_place_without_reset():
    m = ListModel(["id", "v"])
    m.set_items([{"id": 1, "v": "a"}, {"id": 2, "v": "b"}, {"id": 3, "v": "c"}])
    ev = _record(m)
    m.set_items([{"id": 1, "v": "a"}, {"id": 2, "v": "B"}, {"id": 3, "v": "c"}])
    assert ev == [("changed", 1)]
    ev.clear()
    m.set_items([{"id": 1, "v": "a"}, {"id": 3, "v": "c"}, {"id": 4, "v": "d"}])
    assert ("remove", 1) in ev and ("insert", 2) in ev and ("reset",) not in ev
    assert [x["id"] for x in m.items()] == [1, 3, 4]


def test_reorder_moves_rows():
    m = ListModel(["id"])
    m.set_items([{"id": 1}, {"id": 2}, {"id": 3}])
    moved, resets = [], []
    m.rowsMoved.connect(lambda *a: moved.append(a[1]))
    m.modelReset.connect(lambda: resets.append(1))
    m.set_items([{"id": 3}, {"id": 1}, {"id": 4}])
    assert [x["id"] for x in m.items()] == [3, 1, 4]
    assert moved == [1] and not resets  # row 3 (second after the removal) went to the top
