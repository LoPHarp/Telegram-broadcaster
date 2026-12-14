from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Property, Signal


class ListModel(QAbstractListModel):
    """Dict-rows model that updates rows in place (dataChanged) so QML doesn't reload the list."""
    countChanged = Signal()

    def __init__(self, roles: list[str], key: str = "id", parent=None):
        super().__init__(parent)
        self._roles = roles
        self._key = key
        self._items: list[dict] = []

    def roleNames(self):
        return {Qt.UserRole + i: r.encode() for i, r in enumerate(self._roles)}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self._items):
            return None
        i = role - Qt.UserRole
        if 0 <= i < len(self._roles):
            return self._items[index.row()].get(self._roles[i])
        return None

    @Property(int, notify=countChanged)
    def count(self):
        return len(self._items)

    def items(self):
        return self._items

    def set_items(self, new: list[dict]):
        k = self._key
        old_keys = [x.get(k) for x in self._items]
        new_keys = [x.get(k) for x in new]
        if old_keys == new_keys:
            for row, (a, b) in enumerate(zip(self._items, new)):
                if a != b:
                    self._items[row] = b
                    ix = self.index(row)
                    self.dataChanged.emit(ix, ix)
            return
        new_set = set(new_keys)
        # removals
        for row in range(len(self._items) - 1, -1, -1):
            if self._items[row].get(k) not in new_set:
                self.beginRemoveRows(QModelIndex(), row, row)
                self._items.pop(row)
                self.endRemoveRows()
        # reorder by moving rows (not a reset): the views animate the move and keep the row's focus
        present = {x.get(k) for x in self._items}
        for row, key in enumerate([x for x in new_keys if x in present]):
            if self._items[row].get(k) == key:
                continue
            src = next(j for j in range(row + 1, len(self._items)) if self._items[j].get(k) == key)
            self.beginMoveRows(QModelIndex(), src, src, QModelIndex(), row)
            self._items.insert(row, self._items.pop(src))
            self.endMoveRows()
        for row, item in enumerate(new):
            if row >= len(self._items) or self._items[row].get(k) != item.get(k):
                self.beginInsertRows(QModelIndex(), row, row)
                self._items.insert(row, item)
                self.endInsertRows()
        for row, item in enumerate(new):
            if self._items[row] != item:
                self._items[row] = item
                ix = self.index(row)
                self.dataChanged.emit(ix, ix)
        self.countChanged.emit()
