from PyQt6.QtGui import QUndoCommand

class AddAnnotationCommand(QUndoCommand):
    def __init__(self, scene, item):
        from locales import STRINGS
        super().__init__(STRINGS["undo_add"])
        self.scene = scene
        self.item = item

    def undo(self):
        self.scene.removeItem(self.item)

    def redo(self):
        self.scene.addItem(self.item)

class DeleteAnnotationCommand(QUndoCommand):
    def __init__(self, scene, items):
        from locales import STRINGS
        super().__init__(STRINGS["undo_delete"])
        self.scene = scene
        self.items = items # List of items

    def undo(self):
        for item in self.items:
            self.scene.addItem(item)

    def redo(self):
        for item in self.items:
            self.scene.removeItem(item)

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
        self.item.setPos(self.old_pos)

    def redo(self):
        self.item.setPos(self.new_pos)

class PropertyChangeCommand(QUndoCommand):
    def __init__(self, scene, item, old_props, new_props):
        from locales import STRINGS
        super().__init__(STRINGS["undo_prop"])
        self.scene = scene
        self.item = item
        self.old_props = old_props
        self.new_props = new_props

    def undo(self):
        self.scene.update_item_properties(self.item, self.old_props)

    def redo(self):
        self.scene.update_item_properties(self.item, self.new_props)

class MoveAnnotationCommand(QUndoCommand):
    def __init__(self, scene, item, old_pos, new_pos):
        from locales import STRINGS
        super().__init__(STRINGS["undo_move"])
        self.scene = scene
        self.item = item
        self.old_pos = old_pos
        self.new_pos = new_pos

    def undo(self):
        self.item.setPos(self.old_pos)

    def redo(self):
        self.item.setPos(self.new_pos)

class ResizeAnnotationCommand(QUndoCommand):
    def __init__(self, scene, item, old_rect, new_rect):
        from locales import STRINGS
        super().__init__(STRINGS["undo_prop"]) # Or a new string if we had one
        self.scene = scene
        self.item = item
        self.old_rect = old_rect
        self.new_rect = new_rect

    def undo(self):
        self.item.setRect(self.old_rect)

    def redo(self):
        self.item.setRect(self.new_rect)
