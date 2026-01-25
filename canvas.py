from PyQt6.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsTextItem, QGraphicsItem
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QRectF
from PyQt6.QtGui import QPainter, QPixmap, QPen, QColor, QPainterPath, QFont, QBrush
from commands import AddAnnotationCommand, DeleteAnnotationCommand, MoveAnnotationCommand, ResizeAnnotationCommand
from items import EditableRectItem, EditableEllipseItem

class EditorScene(QGraphicsScene):
    itemMoved = pyqtSignal() # Signal to update UI

    def __init__(self, undo_stack=None, parent=None):
        super().__init__(parent)
        self.undo_stack = undo_stack
        self.page_item = None
        self.current_tool = "select"
        self.current_color = QColor(255, 0, 0)
        self.current_width = 2
        self.current_font = QFont("Arial", 12) 
        
        self.drawing_path = None
        self.drawing_item = None
        
        self.moving_item_start_pos = None
        
        # CRITICAL: Disable BSP Tree Index to prevent crashes with dynamic item changes
        self.setItemIndexMethod(QGraphicsScene.ItemIndexMethod.NoIndex)
        
        # Interaction state for resizing (handled by scene for now or items?)
        # With Editable Items, we can let items handle some logic, but Scene interaction is often easier for coordination.
        # But wait, we moved handle logic to items. 
        # So we should delegate press events to items if they hit a handle?
        # QGraphicsScene sends events to items automatically!
        # If EditableItem returns True for mousePress, scene doesn't get it?
        pass

    def set_tool(self, tool_name):
        self.current_tool = tool_name
        self.clearSelection()

    def set_color(self, color):
        self.current_color = color
        
    def set_font(self, family, size):
        self.current_font = QFont(family, size)

    def set_page_image(self, image):
        self.clear()
        if image:
            pixmap = QPixmap.fromImage(image)
            self.page_item = self.addPixmap(pixmap)
            self.page_item.setZValue(-100)
            self.setSceneRect(0, 0, pixmap.width(), pixmap.height())

    def mousePressEvent(self, event):
        scene_pos = event.scenePos()
        
        # If we are in Select mode, let standard event propagation work first?
        # If user clicks a Handle on an EditableItem, the Item should consume the event?
        # Yes, if we implemented mousePress in EditableItem. (We didn't yet, only paint/hover).
        # We need to implement mousePress in EditableItem to start resize.
        # OR we check here.
        
        # Re-architecture: Centralized Resize Logic is easier for Undo/Redo often.
        # But User requested "Rewrite".
        # Let's try to detect if we hit a handle here.
        
        if self.current_tool == "select":
            # Check for handles on selected items
            for item in self.selectedItems():
                if isinstance(item, (EditableRectItem, EditableEllipseItem)):
                    handle = item.get_handle_at(item.mapFromScene(scene_pos))
                    if handle:
                        self.resizing_target = (item, handle)
                        self.resize_start_rect = item.rect() # QRectF in local coords
                        self.resize_start_pos = scene_pos
                        event.accept()
                        return

            item = self.itemAt(scene_pos, QGraphicsView(self.views()[0]).transform())
            if item and item != self.page_item:
                self.moving_item_start_pos = (item, item.pos())
                super().mousePressEvent(event)
            else:
                self.moving_item_start_pos = None
                super().mousePressEvent(event)

        elif self.current_tool in ["pen", "highlight"]:
            self.drawing_path = QPainterPath(scene_pos)
            
            pen = QPen(self.current_color, self.current_width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            
            if self.current_tool == "highlight":
                pen.setWidth(20)
                color = QColor(self.current_color)
                color.setAlpha(100)
                pen.setColor(color)
            
            self.drawing_item = self.addPath(self.drawing_path, pen)
            
        elif self.current_tool in ["rect", "circle"]:
            self.start_point = scene_pos
            if self.current_tool == "rect":
                self.drawing_item = EditableRectItem(scene_pos.x(), scene_pos.y(), 0, 0)
            else:
                self.drawing_item = EditableEllipseItem(scene_pos.x(), scene_pos.y(), 0, 0)
            
            pen = QPen(self.current_color, self.current_width)
            self.drawing_item.setPen(pen)
            self.addItem(self.drawing_item)

        elif self.current_tool == "text":
            text_item = self.addText("Text")
            text_item.setPos(scene_pos)
            text_item.setDefaultTextColor(self.current_color)
            text_item.setFont(self.current_font)
            text_item.setFlag(QGraphicsPathItem.GraphicsItemFlag.ItemIsSelectable, True)
            text_item.setFlag(QGraphicsPathItem.GraphicsItemFlag.ItemIsMovable, True)
            text_item.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
            text_item.setFocus()
            
            if self.undo_stack:
                self.undo_stack.push(AddAnnotationCommand(self, text_item))
            self.set_tool("select")

    def mouseMoveEvent(self, event):
        scene_pos = event.scenePos()
        
        if self.current_tool == "select":
            if hasattr(self, 'resizing_target') and self.resizing_target:
                item, handle = self.resizing_target
                self._handle_resize(item, handle, scene_pos)
                return
            super().mouseMoveEvent(event)

        elif self.current_tool in ["pen", "highlight"] and self.drawing_path:
            self.drawing_path.lineTo(scene_pos)
            self.drawing_item.setPath(self.drawing_path)
            
        elif self.current_tool in ["rect", "circle"] and self.drawing_item:
            # Updating EditableRectItem
            current_pos = scene_pos
            x = min(self.start_point.x(), current_pos.x())
            y = min(self.start_point.y(), current_pos.y())
            w = abs(self.start_point.x() - current_pos.x())
            h = abs(self.start_point.y() - current_pos.y())
            # Editable items use local rect (0,0 based usually, but here x,y based)
            # QGraphicsRectItem constructor uses (x,y,w,h) which sets the RECT, not POS.
            # So we update the rect.
            self.drawing_item.setRect(x, y, w, h)
            
    def mouseReleaseEvent(self, event):
        if self.current_tool == "select":
            if hasattr(self, 'resizing_target') and self.resizing_target:
                item, handle = self.resizing_target
                if item.rect() != self.resize_start_rect:
                    if self.undo_stack:
                        self.undo_stack.push(ResizeAnnotationCommand(self, item, self.resize_start_rect, item.rect()))
                self.resizing_target = None
                self.itemMoved.emit()
                return
                
            super().mouseReleaseEvent(event)
            if self.moving_item_start_pos:
                item, start_pos = self.moving_item_start_pos
                if item.pos() != start_pos:
                    if self.undo_stack:
                        self.undo_stack.push(MoveAnnotationCommand(self, item, start_pos, item.pos()))
                    self.itemMoved.emit()
                self.moving_item_start_pos = None

        elif self.current_tool in ["pen", "highlight", "rect", "circle"]:
            if self.drawing_item:
                # flags already set in mixin for rect/circle
                if not isinstance(self.drawing_item, (EditableRectItem, EditableEllipseItem)):
                    self.drawing_item.setFlag(QGraphicsPathItem.GraphicsItemFlag.ItemIsSelectable, True)
                    self.drawing_item.setFlag(QGraphicsPathItem.GraphicsItemFlag.ItemIsMovable, True)
                
                if self.undo_stack:
                    self.undo_stack.push(AddAnnotationCommand(self, self.drawing_item))
                
            self.drawing_path = None
            self.drawing_item = None

    def delete_selected_items(self):
        items = self.selectedItems()
        if items:
            # Filter matches to exclude page_item just in case
            to_delete = [i for i in items if i != self.page_item]
            if to_delete:
                if self.undo_stack:
                    self.undo_stack.push(DeleteAnnotationCommand(self, to_delete))
                else:
                    for item in to_delete:
                        self.removeItem(item)
                self.clearSelection()
                self.itemMoved.emit()

    def _handle_resize(self, item, handle, scene_pos):
        # Calculate new rect based on handle
        # scene_pos is current mouse
        # Start mouse was self.resize_start_pos (Scene)
        # Start rect was self.resize_start_rect (Local)
        
        delta = scene_pos - self.resize_start_pos
        dx = delta.x()
        dy = delta.y()
        
        l = self.resize_start_rect.left()
        t = self.resize_start_rect.top()
        r = self.resize_start_rect.right()
        b = self.resize_start_rect.bottom()
        
        # This logic assumes the item is NOT Rotated/Scaled (Transform is Identity).
        # Delta Scene == Delta Local.
        
        if handle & Qt.AlignmentFlag.AlignLeft: l += dx
        if handle & Qt.AlignmentFlag.AlignRight: r += dx
        if handle & Qt.AlignmentFlag.AlignTop: t += dy
        if handle & Qt.AlignmentFlag.AlignBottom: b += dy
        
        # Normalize
        if r < l: r, l = l, r
        if b < t: b, t = t, b
        
        item.setRect(l, t, r-l, b-t)
        # item.update() is automatic

    # --- SERIALIZATION ---
    def load_annotations(self, annotations):
        # Clear existing items except page
        for item in self.items():
            if item != self.page_item:
                 self.removeItem(item)
        
        for data in annotations:
            if data["type"] == "path":
                pen = QPen(data["color"], data["width"])
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                item = self.addPath(data["path"], pen)
                if "pos" in data:
                    item.setPos(data["pos"][0], data["pos"][1])
                
            elif data["type"] == "rect":
                r = data["rect"] #(x,y,w,h)
                item = EditableRectItem(r[0], r[1], r[2], r[3])
                pen = QPen(data["color"], data["width"])
                item.setPen(pen)
                self.addItem(item)
                if "pos" in data:
                    item.setPos(data["pos"][0], data["pos"][1])
                
            elif data["type"] == "circle":
                r = data["rect"] #(x,y,w,h)
                item = EditableEllipseItem(r[0], r[1], r[2], r[3])
                pen = QPen(data["color"], data["width"])
                item.setPen(pen)
                self.addItem(item)
                if "pos" in data:
                    item.setPos(data["pos"][0], data["pos"][1])

            elif data["type"] == "text":
                item = self.addText(data["content"])
                item.setPos(data["pos"][0], data["pos"][1])
                item.setDefaultTextColor(data["color"])
                
                if "font_family" in data:
                    item.setFont(QFont(data["font_family"], data.get("font_size", 12)))
                else:
                    item.setScale(data.get("scale", 1.0))
                    
                item.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
            
            if 'item' in locals() and not isinstance(item, (EditableRectItem, EditableEllipseItem)):
                item.setFlag(QGraphicsPathItem.GraphicsItemFlag.ItemIsSelectable, True)
                item.setFlag(QGraphicsPathItem.GraphicsItemFlag.ItemIsMovable, True)

    def get_annotations(self):
        annotations = []
        for item in self.items():
            if item == self.page_item:
                continue
            
            if isinstance(item, QGraphicsPathItem):
                path = item.path()
                data = {
                    "type": "path",
                    "path": path, 
                    "pos": (item.pos().x(), item.pos().y()),
                    "color": item.pen().color(),
                    "width": item.pen().width()
                }
                annotations.append(data)
                
            elif isinstance(item, QGraphicsRectItem): # Covers EditableRectItem
                rect = item.rect()
                data = {
                    "type": "rect",
                    "rect": (rect.x(), rect.y(), rect.width(), rect.height()),
                    "pos": (item.pos().x(), item.pos().y()), 
                    "color": item.pen().color(),
                    "width": item.pen().width()
                }
                annotations.append(data)
                
            elif isinstance(item, QGraphicsEllipseItem): # Covers EditableEllipseItem
                rect = item.rect()
                data = {
                    "type": "circle",
                    "rect": (rect.x(), rect.y(), rect.width(), rect.height()),
                    "pos": (item.pos().x(), item.pos().y()), 
                    "color": item.pen().color(),
                    "width": item.pen().width()
                }
                annotations.append(data)
                
            elif isinstance(item, QGraphicsTextItem):
                data = {
                    "type": "text",
                    "content": item.toPlainText(),
                    "pos": (item.pos().x(), item.pos().y()),
                    "color": item.defaultTextColor(),
                    "scale": item.scale()
                }
                font = item.font()
                data["font_family"] = font.family()
                data["font_size"] = font.pointSize()
                annotations.append(data)
        
        return annotations[::-1]

    def get_item_properties(self, item):
        props = {}
        props["x"] = item.pos().x()
        props["y"] = item.pos().y()
        
        if isinstance(item, QGraphicsPathItem):
            props["color"] = item.pen().color()
            props["width"] = item.pen().width()
            r = item.boundingRect()
            props["x"] = item.pos().x() + r.x()
            props["y"] = item.pos().y() + r.y()
            props["w"] = r.width()
            props["h"] = r.height()
        elif isinstance(item, (QGraphicsRectItem, QGraphicsEllipseItem)):
            props["color"] = item.pen().color()
            props["width"] = item.pen().width()
            props["x"] = item.pos().x() + item.rect().x()
            props["y"] = item.pos().y() + item.rect().y()
            props["w"] = item.rect().width()
            props["h"] = item.rect().height()
            
        elif isinstance(item, QGraphicsTextItem):
            props["color"] = item.defaultTextColor()
            props["width"] = int(item.scale() * 10) 
            props["x"] = item.pos().x()
            props["y"] = item.pos().y()
            font = item.font()
            props["font_family"] = font.family()
            props["font_size"] = font.pointSize()
            
        return props

    def update_item_properties(self, item, props):
        current_x = item.pos().x()
        current_y = item.pos().y()
        
        if isinstance(item, (QGraphicsRectItem, QGraphicsEllipseItem)):
            r = item.rect()
            new_w = props.get("w", r.width())
            new_h = props.get("h", r.height())
            
            if "x" in props: item.setX(props["x"] - r.x())
            if "y" in props: item.setY(props["y"] - r.y())
            if "w" in props or "h" in props:
                item.setRect(r.x(), r.y(), new_w, new_h)
            
            if "color" in props:
                pen = item.pen()
                pen.setColor(props["color"])
                item.setPen(pen)
            if "width" in props:
                pen = item.pen()
                pen.setWidth(props["width"])
                item.setPen(pen)
                
        elif isinstance(item, QGraphicsPathItem):
            if "color" in props:
                new_color = QColor(props["color"])
                pen = item.pen()
                if pen.color().alpha() < 255:
                    new_color.setAlpha(pen.color().alpha())
                pen.setColor(new_color)
                item.setPen(pen)
                
            if "width" in props:
                pen = item.pen()
                pen.setWidth(props["width"])
                item.setPen(pen)
            if "x" in props: item.setX(props["x"])
            if "y" in props: item.setY(props["y"])

        elif isinstance(item, QGraphicsTextItem):
            if "color" in props: item.setDefaultTextColor(props["color"])
            if "width" in props: item.setScale(props["width"] / 10.0)
            if "x" in props: item.setX(props["x"])
            if "y" in props: item.setY(props["y"])
            if "font_family" in props or "font_size" in props:
                font = item.font()
                if "font_family" in props: font.setFamily(props["font_family"])
                if "font_size" in props: font.setPointSize(props["font_size"])
                item.setFont(font)
                
                # FORCE update on document to ensure visual change if text was edited
                cursor = item.textCursor()
                cursor.select(cursor.SelectionType.Document)
                fmt = cursor.charFormat()
                if "font_family" in props: fmt.setFontFamily(props["font_family"])
                if "font_size" in props: fmt.setFontPointSize(props["font_size"])
                cursor.setCharFormat(fmt)
                cursor.clearSelection()
                item.setTextCursor(cursor)

            if "color" in props:
                item.setDefaultTextColor(props["color"])
                # FORCE update color on document
                cursor = item.textCursor()
                cursor.select(cursor.SelectionType.Document)
                fmt = cursor.charFormat()
                fmt.setForeground(props["color"])
                cursor.setCharFormat(fmt)
                cursor.clearSelection()
                item.setTextCursor(cursor)

    # Update Default Logic when no item is selected
    def update_defaults(self, props):
        if "color" in props: self.current_color = props["color"]
        if "width" in props: self.current_width = props["width"]
        if "font_family" in props: 
            self.current_font.setFamily(props["font_family"])
        if "font_size" in props:
            self.current_font.setPointSize(props["font_size"])

    def get_defaults(self):
        return {
            "color": self.current_color,
            "width": self.current_width,
            "font_family": self.current_font.family(),
            "font_size": self.current_font.pointSize()
        }


class EditorView(QGraphicsView):
    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            # Zoom
            factor = 1.25 if event.angleDelta().y() > 0 else 0.8
            self.scale(factor, factor)
            event.accept()
        else:
            super().wheelEvent(event)
