from PyQt6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt, pyqtProperty, pyqtSignal, pyqtSlot


class Zeilen(QAbstractListModel):
    """Liste von Zeilen für QML. Übernimmt neue Stände Zeile für Zeile, damit in der Oberfläche nichts flackert."""
    anzahlGeaendert = pyqtSignal()

    def __init__(self, rollen, eltern=None):
        super().__init__(eltern)
        self.rollen = list(rollen)
        self.zeilen = []

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(r.encode()) for i, r in enumerate(self.rollen)}

    def rowCount(self, _eltern=QModelIndex()):
        return len(self.zeilen)

    def data(self, wo, rolle=0):
        i = rolle - Qt.ItemDataRole.UserRole
        if wo.isValid() and 0 <= i < len(self.rollen):
            return self.zeilen[wo.row()].get(self.rollen[i])
        return None

    @pyqtProperty(int, notify=anzahlGeaendert)
    def count(self):
        return len(self.zeilen)

    @pyqtSlot(int, result="QVariant")
    def get(self, i):
        return self.zeilen[i] if 0 <= i < len(self.zeilen) else None

    def setze(self, neu, schluessel="id"):
        vorher = len(self.zeilen)
        wunsch = [z[schluessel] for z in neu]
        for i in range(len(self.zeilen) - 1, -1, -1):
            if self.zeilen[i][schluessel] not in wunsch:
                self.beginRemoveRows(QModelIndex(), i, i)
                del self.zeilen[i]
                self.endRemoveRows()
        for i, z in enumerate(neu):
            j = next((k for k in range(i, len(self.zeilen)) if self.zeilen[k][schluessel] == z[schluessel]), -1)
            if j < 0:
                self.beginInsertRows(QModelIndex(), i, i)
                self.zeilen.insert(i, z)
                self.endInsertRows()
                continue
            if j != i:
                self.beginMoveRows(QModelIndex(), j, j, QModelIndex(), i)
                self.zeilen.insert(i, self.zeilen.pop(j))
                self.endMoveRows()
            if self.zeilen[i] != z:
                anders = [Qt.ItemDataRole.UserRole + k for k, r in enumerate(self.rollen) if self.zeilen[i].get(r) != z.get(r)]
                self.zeilen[i] = z
                if anders:
                    self.dataChanged.emit(self.index(i), self.index(i), anders)
        if len(self.zeilen) != vorher:
            self.anzahlGeaendert.emit()
