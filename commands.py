from PyQt6.QtGui import QUndoCommand, QTransform
from PyQt6.QtCore import QPointF, QRectF

class AddAnnotationCommand(QUndoCommand):
    def __init__(self, scene, item):
        from locales import STRINGS
        super().__init__(STRINGS["undo_add"])
        self.scene = scene
        self.item = item

    def undo(self):
        try:
            self.scene.removeItem(self.item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            self.scene.addItem(self.item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

class DeleteAnnotationCommand(QUndoCommand):
    def __init__(self, scene, items):
        from locales import STRINGS
        super().__init__(STRINGS["undo_delete"])
        self.scene = scene
        self.items = items # List of items

    def undo(self):
        try:
            for item in self.items:
                if item is not None:
                    self.scene.addItem(item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            for item in self.items:
                if item is not None:
                    self.scene.removeItem(item)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

# Move command requires capturing start and end positions. 
# This needs integration into mouse events.
class MoveCommand(QUndoCommand):
    def __init__(self, scene, item, old_pos, new_pos):
        from locales import STRINGS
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

class PropertyChangeCommand(QUndoCommand):
    def __init__(self, scene, item, old_props, new_props):
        from locales import STRINGS
        super().__init__(STRINGS["undo_prop"])
        self.scene = scene
        self.item = item
        self.old_props = old_props.copy()
        self.new_props = new_props.copy()

    def id(self):
        # Unique ID for PropertyChangeCommand to allow merging
        return 0x1002 

    def mergeWith(self, other):
        # Merge if it's the same item and same property keys
        if other.id() != self.id() or other.item != self.item:
            return False
        
        # Check if we are changing the same single property
        if len(self.new_props) != 1 or len(other.new_props) != 1:
            return False
            
        key = list(self.new_props.keys())[0]
        if key not in other.new_props:
            return False
            
        # Merge by updating the 'after' state (new_props)
        self.new_props[key] = other.new_props[key]
        return True

    def undo(self):
        try:
            self.scene.update_item_properties(self.item, self.old_props)
        except RuntimeError:
            pass

    def redo(self):
        try:
            self.scene.update_item_properties(self.item, self.new_props)
        except RuntimeError:
            pass

class MoveAnnotationCommand(QUndoCommand):
    def __init__(self, scene, item, old_pos, new_pos):
        from locales import STRINGS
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
    def __init__(self, scene, item, old_rect, new_rect, old_scale, new_scale, old_pos, new_pos, old_transform, new_transform):
        from locales import STRINGS
        super().__init__(STRINGS.get("undo_prop", "Resize Annotation"))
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
            if hasattr(self.item, 'setRect'):
                self.item.setRect(self.old_rect)
            self.item.setScale(self.old_scale)
            self.item.setPos(self.old_pos)
            self.item.setTransform(self.old_transform)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            if hasattr(self.item, 'setRect'):
                self.item.setRect(self.new_rect)
            self.item.setScale(self.new_scale)
            self.item.setPos(self.new_pos)
            self.item.setTransform(self.new_transform)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass
class PasteAnnotationCommand(QUndoCommand):
    def __init__(self, scene, items):
        from locales import STRINGS
        super().__init__(STRINGS.get("undo_add", "Add Annotation"))
        self.scene = scene
        self.items = items

    def undo(self):
        try:
            for item in self.items:
                self.scene.removeItem(item)
        except RuntimeError:
            pass

    def redo(self):
        try:
            for item in self.items:
                self.scene.addItem(item)
                item.setSelected(True)
        except RuntimeError:
            pass

class RotateCommand(QUndoCommand):
    def __init__(self, scene, item, old_angle, new_angle):
        from locales import STRINGS
        super().__init__(STRINGS.get("undo_rotate", "Rotate Annotation"))
        self.scene = scene
        self.item = item
        self.old_angle = old_angle
        self.new_angle = new_angle

    def undo(self):
        try:
            # We must set correct origin before rotating back
            if hasattr(self.item, 'get_local_rect'):
                br = self.item.get_local_rect()
            else:
                br = self.item.boundingRect()
            self.item.setTransformOriginPoint(br.center())
            self.item.setRotation(self.old_angle)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            # Same for redo
            if hasattr(self.item, 'get_local_rect'):
                br = self.item.get_local_rect()
            else:
                br = self.item.boundingRect()
            self.item.setTransformOriginPoint(br.center())
            self.item.setRotation(self.new_angle)
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

class FlipCommand(QUndoCommand):
    def __init__(self, scene, items, axis):
        from locales import STRINGS
        super().__init__(STRINGS.get("undo_flip", "Flip Annotation"))
        self.scene = scene
        self.items = items
        self.axis = axis # 'H' or 'V'
        
        # Store old and new transforms for each item
        self.transforms = []
        for item in items:
            old_transform = item.transform()
            old_origin = item.transformOriginPoint()
            
            # Calculate new flip transform relative to local center
            if hasattr(item, 'get_local_rect'):
                br = item.get_local_rect()
            else:
                br = item.boundingRect()
            
            center = br.center()
            t = item.transform()
            
            # Flip relative to local center: Translate to origin -> Flip -> Translate back
            flip_m = QTransform().translate(center.x(), center.y())
            if axis == 'H':
                flip_m = flip_m.scale(-1, 1)
            else:
                flip_m = flip_m.scale(1, -1)
            flip_m = flip_m.translate(-center.x(), -center.y())
            
            # Combine with existing transform (post-multiply to flip in local space)
            new_transform = t * flip_m
            
            self.transforms.append({
                'item': item,
                'old_t': t,
                'new_t': new_transform
            })

    def undo(self):
        try:
            for data in self.transforms:
                data['item'].setTransform(data['old_t'])
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass

    def redo(self):
        try:
            for data in self.transforms:
                data['item'].setTransform(data['new_t'])
            self.scene.itemMoved.emit()
        except RuntimeError:
            pass
