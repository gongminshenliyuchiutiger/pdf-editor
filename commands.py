"""復原與重做（Undo / Redo）指令集。"""

from PyQt6.QtGui import QTransform, QUndoCommand
from locales import STRINGS


class AddAnnotationCommand(QUndoCommand):
    def __init__(self, scene, item):
        super().__init__(STRINGS["undo_add"])
        self.scene = scene
        self.item = item

    def undo(self):
        try:
            if self.item.scene() is self.scene:
                self.scene.removeItem(self.item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            if self.item.scene() is None:
                self.scene.addItem(self.item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass


class DeleteAnnotationCommand(QUndoCommand):
    def __init__(self, scene, items):
        super().__init__(STRINGS["undo_delete"])
        self.scene = scene
        self.items = list(items)

    def undo(self):
        try:
            for item in self.items:
                if item is not None and item.scene() is None:
                    self.scene.addItem(item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            for item in self.items:
                if item is not None and item.scene() is self.scene:
                    self.scene.removeItem(item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass


class PropertyChangeCommand(QUndoCommand):
    def __init__(self, scene, item, old_props, new_props):
        super().__init__(STRINGS["undo_prop"])
        self.scene = scene
        self.item = item
        self.old_props = old_props.copy()
        self.new_props = new_props.copy()

    def id(self):
        return 0x1002

    def mergeWith(self, other):
        if other.id() != self.id() or other.item != self.item:
            return False
        if len(self.new_props) != 1 or len(other.new_props) != 1:
            return False
        key = next(iter(self.new_props.keys()))
        if key not in other.new_props:
            return False
        self.new_props[key] = other.new_props[key]
        return True

    def undo(self):
        try:
            self.scene.update_item_properties(self.item, self.old_props)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            self.scene.update_item_properties(self.item, self.new_props)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass


class MoveAnnotationCommand(QUndoCommand):
    def __init__(self, scene, item, old_pos, new_pos):
        super().__init__(STRINGS["undo_move"])
        self.scene = scene
        self.item = item
        self.old_pos = old_pos
        self.new_pos = new_pos

    def undo(self):
        try:
            self.item.setPos(self.old_pos)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            self.item.setPos(self.new_pos)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass


class ResizeAnnotationCommand(QUndoCommand):
    def __init__(
        self,
        scene,
        item,
        old_rect,
        new_rect,
        old_scale,
        new_scale,
        old_pos,
        new_pos,
        old_transform,
        new_transform,
    ):
        super().__init__(STRINGS["undo_resize"])
        self.scene = scene
        self.item = item
        self.old_rect = old_rect
        self.new_rect = new_rect
        self.old_scale = old_scale
        self.new_scale = new_scale
        self.old_pos = old_pos
        self.new_pos = new_pos
        self.old_transform = old_transform
        self.new_transform = new_transform

    def undo(self):
        try:
            if hasattr(self.item, "setRect"):
                self.item.setRect(self.old_rect)
            self.item.setScale(self.old_scale)
            self.item.setPos(self.old_pos)
            self.item.setTransform(self.old_transform)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            if hasattr(self.item, "setRect"):
                self.item.setRect(self.new_rect)
            self.item.setScale(self.new_scale)
            self.item.setPos(self.new_pos)
            self.item.setTransform(self.new_transform)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass


class PasteAnnotationCommand(QUndoCommand):
    def __init__(self, scene, items):
        super().__init__(STRINGS["undo_add"])
        self.scene = scene
        self.items = list(items)

    def undo(self):
        try:
            for item in self.items:
                if item.scene() is self.scene:
                    self.scene.removeItem(item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            self.scene.clearSelection()
            for item in self.items:
                if item.scene() is None:
                    self.scene.addItem(item)
                item.setSelected(True)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass


class RotateCommand(QUndoCommand):
    def __init__(self, scene, item, old_angle, new_angle):
        super().__init__(STRINGS["undo_rotate"])
        self.scene = scene
        self.item = item
        self.old_angle = old_angle
        self.new_angle = new_angle

    def _apply(self, angle):
        if hasattr(self.item, "get_local_rect"):
            br = self.item.get_local_rect()
        else:
            br = self.item.boundingRect()
        self.item.setTransformOriginPoint(br.center())
        self.item.setRotation(angle)
        self.scene.itemMoved.emit()

    def undo(self):
        try:
            self._apply(self.old_angle)
        except RuntimeError:
            pass

    def redo(self):
        try:
            self._apply(self.new_angle)
        except RuntimeError:
            pass


class FlipCommand(QUndoCommand):
    def __init__(self, scene, items, axis):
        super().__init__(STRINGS["undo_flip"])
        self.scene = scene
        self.transforms = []

        for item in items:
            br = item.get_local_rect() if hasattr(item, "get_local_rect") else item.boundingRect()
            center = br.center()
            old_t = item.transform()

            flip_m = QTransform().translate(center.x(), center.y())
            if axis == "H":
                flip_m = flip_m.scale(-1, 1)
            else:
                flip_m = flip_m.scale(1, -1)
            flip_m = flip_m.translate(-center.x(), -center.y())

            self.transforms.append(
                {
                    "item": item,
                    "old_t": old_t,
                    "new_t": old_t * flip_m,
                }
            )

    def undo(self):
        try:
            for data in self.transforms:
                data["item"].setTransform(data["old_t"])
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            for data in self.transforms:
                data["item"].setTransform(data["new_t"])
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass


class ControlPointCommand(QUndoCommand):
    """復原／重做連接線與箭頭之端點、彎曲控制點與彎曲狀態調整。"""

    def __init__(self, scene, item, old_state: tuple, new_state: tuple):
        super().__init__(STRINGS["undo_resize"])
        self.scene = scene
        self.item = item
        self.old_state = old_state  # (p1, p2, ctrl, curved)
        self.new_state = new_state

    def _apply(self, state: tuple) -> None:
        if hasattr(self.item, "set_geometry_points"):
            self.item.set_geometry_points(*state)
        self.scene.itemMoved.emit()

    def undo(self):
        try:
            self._apply(self.old_state)
        except RuntimeError:
            pass

    def redo(self):
        try:
            self._apply(self.new_state)
        except RuntimeError:
            pass

