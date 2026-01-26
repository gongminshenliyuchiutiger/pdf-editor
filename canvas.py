from PyQt6.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsTextItem, QGraphicsItem
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QRectF
from PyQt6.QtGui import QPainter, QPixmap, QPen, QColor, QPainterPath, QFont, QBrush, QTransform
import math
from commands import AddAnnotationCommand, DeleteAnnotationCommand, MoveAnnotationCommand, ResizeAnnotationCommand, RotateCommand, FlipCommand
from items import EditableRectItem, EditableEllipseItem, EditableTextItem, EditablePathItem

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
        
        self.clipboard = []
        self.paste_offset = 20
        
        self.drawing_path = None
        self.drawing_item = None
        self.moving_item_start_pos = None
        
        # CRITICAL: Disable BSP Tree Index to prevent crashes with dynamic item changes
        self.setItemIndexMethod(QGraphicsScene.ItemIndexMethod.NoIndex)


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
        self.mouse_press_pos = scene_pos # Save for move threshold
        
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
            try:
                for item in self.selectedItems():
                    if item is None: continue
                    if isinstance(item, (EditableRectItem, EditableEllipseItem, EditableTextItem, EditablePathItem)):
                        try:
                            handle = item.get_handle_at(item.mapFromScene(scene_pos))
                        except RuntimeError:
                             continue
                             
                        if handle:
                            if handle == item.Rotate:
                                self.rotating_target = (item, item.rotation())
                                self.rotate_start_pos = scene_pos
                                # Calculate initial angle from center to mouse
                                try:
                                    center = item.sceneBoundingRect().center()
                                except RuntimeError:
                                    continue
                                vec = scene_pos - center
                                import math
                                self.rotate_start_angle = math.degrees(math.atan2(vec.y(), vec.x()))
                            else:
                                self.resizing_target = (item, handle)
                                try:
                                    self.resize_start_rect = item.rect() if hasattr(item, 'rect') else item.get_local_rect()
                                    self.resize_start_scale = item.scale()
                                    self.resize_start_transform = item.transform()
                                except (AttributeError, RuntimeError):
                                    continue
                                self.resize_start_pos = scene_pos
                                self.resize_start_pos_item = item.pos() # Parent position
                                
                            event.accept()
                            return
            except RuntimeError:
                pass

            # Get item under mouse, using transform to account for zoom
            view = self.views()[0] if self.views() else None
            transform = view.viewportTransform() if view else QTransform()
            item = self.itemAt(scene_pos, transform)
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
            
            self.drawing_item = EditablePathItem(self.drawing_path)
            self.drawing_item.setPen(pen)
            self.addItem(self.drawing_item)
            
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
            text_item = EditableTextItem("Text")
            self.addItem(text_item)
            text_item.setPos(scene_pos)
            text_item.setDefaultTextColor(self.current_color)
            text_item.setFont(self.current_font)
            
            if self.undo_stack:
                self.undo_stack.push(AddAnnotationCommand(self, text_item))
            self.set_tool("select")
            text_item.setSelected(True)

    def mouseDoubleClickEvent(self, event):
        scene_pos = event.scenePos()
        # Find item under mouse correctly
        item = self.itemAt(scene_pos, self.views()[0].viewportTransform()) if self.views() else None
        
        # Check if we clicked the text item or its child
        if isinstance(item, EditableTextItem):
            item.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
            item.setFocus()
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        scene_pos = event.scenePos()
        
        if self.current_tool == "select":
            if hasattr(self, 'resizing_target') and self.resizing_target:
                item, handle = self.resizing_target
                self._handle_resize(item, handle, scene_pos)
                return
            if hasattr(self, 'rotating_target') and self.rotating_target:
                item, start_angle = self.rotating_target
                center = item.sceneBoundingRect().center()
                vec = scene_pos - center
                current_angle = math.degrees(math.atan2(vec.y(), vec.x()))
                diff = current_angle - self.rotate_start_angle
                item.setRotation(start_angle + diff)
                return
                
            # Movement Dead-zone: only move if mouse moved more than 3 pixels
            if self.moving_item_start_pos:
                item, start_pos = self.moving_item_start_pos
                if (scene_pos - self.mouse_press_pos).manhattanLength() < 3:
                     return

            super().mouseMoveEvent(event)

        elif self.current_tool in ["pen", "highlight"] and self.drawing_path:
            self.drawing_path.lineTo(scene_pos)
            self.drawing_item.setPath(self.drawing_path)
            
        elif self.current_tool in ["rect", "circle"] and self.drawing_item:
            # Updating EditableRectItem / EditableEllipseItem
            current_pos = scene_pos
            x = min(self.start_point.x(), current_pos.x())
            y = min(self.start_point.y(), current_pos.y())
            w = max(1, abs(self.start_point.x() - current_pos.x()))
            h = max(1, abs(self.start_point.y() - current_pos.y()))
            
            # Use the new standardized coordinate system:
            # Position at (x,y), rect at (0,0,w,h)
            self.drawing_item.setPos(x, y)
            self.drawing_item.setRect(0, 0, w, h)
            
    def mouseReleaseEvent(self, event):
        if self.current_tool == "select":
            if hasattr(self, 'resizing_target') and self.resizing_target:
                item, handle = self.resizing_target
                if self.undo_stack:
                    new_rect = item.rect() if hasattr(item, 'rect') else item.get_local_rect()
                    from commands import ResizeAnnotationCommand
                    self.undo_stack.push(ResizeAnnotationCommand(
                        self, item, 
                        self.resize_start_rect, new_rect,
                        self.resize_start_scale, item.scale(),
                        self.resize_start_pos_item, item.pos(),
                        self.resize_start_transform, item.transform()
                    ))
                self.resizing_target = None
                self.itemMoved.emit()
                return

            if hasattr(self, 'rotating_target') and self.rotating_target:
                item, start_angle = self.rotating_target
                if item.rotation() != start_angle:
                    if self.undo_stack:
                        self.undo_stack.push(RotateCommand(self, item, start_angle, item.rotation()))
                self.rotating_target = None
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

        if self.current_tool in ["pen", "highlight", "rect", "circle"]:
            if self.drawing_item:
                if self.undo_stack:
                    # Remove from scene before pushing to avoid double-add crash in redo()
                    self.removeItem(self.drawing_item)
                    self.undo_stack.push(AddAnnotationCommand(self, self.drawing_item))
                
            self.drawing_path = None
            self.drawing_item = None

    def delete_selected_items(self):
        try:
            items = self.selectedItems()
            if items:
                # Filter matches to exclude page_item just in case
                to_delete = [i for i in items if i is not None and i != self.page_item]
                if to_delete:
                    if self.undo_stack:
                        self.undo_stack.push(DeleteAnnotationCommand(self, to_delete))
                    else:
                        for item in to_delete:
                            try:
                                self.removeItem(item)
                            except RuntimeError:
                                continue
                    self.clearSelection()
                    self.itemMoved.emit()
        except RuntimeError:
            pass

    def _handle_resize(self, item, handle, scene_pos):
        # We use the start state captured in mousePressEvent to avoid feedback loops
        start_rect = self.resize_start_rect
        start_pos_item = self.resize_start_pos_item
        
        # Calculate delta from the movement start point in a STABLE coordinate system.
        # We use the parent item's space (or scene if no parent), which does not 
        # change its scale/position as we resize the item itself.
        parent = item.parentItem()
        if parent:
            p_current = parent.mapFromScene(scene_pos)
            p_start = parent.mapFromScene(self.resize_start_pos)
        else:
            p_current = scene_pos
            p_start = self.resize_start_pos
        
        dp = p_current - p_start
        
        # Local rect adjustment based on start_rect
        l, t, r, b = start_rect.left(), start_rect.top(), start_rect.right(), start_rect.bottom()
        
        if handle & Qt.AlignmentFlag.AlignLeft: l += dp.x()
        if handle & Qt.AlignmentFlag.AlignRight: r += dp.x()
        if handle & Qt.AlignmentFlag.AlignTop: t += dp.y()
        if handle & Qt.AlignmentFlag.AlignBottom: b += dp.y()

        # Enforce minimum size
        min_dim = 5
        if r - l < min_dim:
            if handle & Qt.AlignmentFlag.AlignLeft: l = r - min_dim
            else: r = l + min_dim
        if b - t < min_dim:
            if handle & Qt.AlignmentFlag.AlignTop: t = b - min_dim
            else: b = t + min_dim

        if isinstance(item, EditableTextItem):
            # Proportional scale based on height
            ratio = (b - t) / start_rect.height() if start_rect.height() > 0 else 1.0
            item.setScale(self.resize_start_scale * ratio)
            
            # For text items, position is the insertion point
            dx = l - start_rect.left()
            dy = t - start_rect.top()
            item.setPos(start_pos_item + QPointF(dx, dy))
            
        elif isinstance(item, EditablePathItem):
            # Scale transform relative to start rect
            sx = (r - l) / start_rect.width() if start_rect.width() > 0 else 1.0
            sy = (b - t) / start_rect.height() if start_rect.height() > 0 else 1.0
            item.setTransform(QTransform().scale(sx, sy))
            
            dx = l - start_rect.left()
            dy = t - start_rect.top()
            item.setPos(start_pos_item + QPointF(dx, dy))
            
        else:
            # Rect/Ellipse shapes: update rect size and adjust position for top/left handles
            new_w = r - l
            new_h = b - t
            item.setRect(0, 0, new_w, new_h)
            
            # Position offset depends on which edges moved
            dx = l - start_rect.left()
            dy = t - start_rect.top()
            item.setPos(start_pos_item + QPointF(dx, dy))

    def rotate_selected_items(self, angle_delta):
        items = self.selectedItems()
        to_rotate = [i for i in items if i != self.page_item]
        if not to_rotate:
            return
            
        for item in to_rotate:
            old_angle = item.rotation()
            new_angle = (old_angle + angle_delta) % 360
            
            # Ensure origin is center
            if hasattr(item, 'get_local_rect'):
                br = item.get_local_rect()
            else:
                br = item.boundingRect()
            item.setTransformOriginPoint(br.center())
            
            if self.undo_stack:
                self.undo_stack.push(RotateCommand(self, item, old_angle, new_angle))
            else:
                item.setRotation(new_angle)
        self.itemMoved.emit()

    def flip_selected_items(self, axis):
        items = self.selectedItems()
        to_flip = [i for i in items if i != self.page_item]
        if not to_flip:
            return
            
        if self.undo_stack:
            self.undo_stack.push(FlipCommand(self, to_flip, axis))
        else:
            for item in to_flip:
                if hasattr(item, 'get_local_rect'):
                    br = item.get_local_rect()
                else:
                    br = item.boundingRect()
                
                center = br.center()
                t = item.transform()
                
                flip_m = QTransform().translate(center.x(), center.y())
                if axis == 'H':
                    flip_m = flip_m.scale(-1, 1)
                else:
                    flip_m = flip_m.scale(1, -1)
                flip_m = flip_m.translate(-center.x(), -center.y())
                
                item.setTransform(t * flip_m)
        self.itemMoved.emit()

    # --- COPY/PASTE & SERIALIZATION ---
    def _serialize_item(self, item):
        data = {}
        if isinstance(item, EditablePathItem):
            data = {
                "type": "path",
                "path": item.path(),
            }
        elif isinstance(item, QGraphicsPathItem) and not isinstance(item, (EditableRectItem, EditableEllipseItem)):
            data = {
                "type": "path",
                "path": item.path(),
            }
        elif isinstance(item, EditableRectItem):
            rect = item.rect()
            data = {
                "type": "rect",
                "rect": (rect.x(), rect.y(), rect.width(), rect.height()),
            }
        elif isinstance(item, EditableEllipseItem):
            rect = item.rect()
            data = {
                "type": "circle",
                "rect": (rect.x(), rect.y(), rect.width(), rect.height()),
            }
        elif isinstance(item, EditableTextItem):
            font = item.font()
            data = {
                "type": "text",
                "content": item.toPlainText(),
                "font_family": font.family(),
                "font_size": font.pointSize(),
                "default_color": item.defaultTextColor()
            }
        elif isinstance(item, QGraphicsTextItem): # Legacy support
            font = item.font()
            data = {
                "type": "text",
                "content": item.toPlainText(),
                "font_family": font.family(),
                "font_size": font.pointSize(),
                "default_color": item.defaultTextColor()
            }
        
        if data:
            data.update({
                "pos": (item.pos().x(), item.pos().y()),
                "rotation": item.rotation(),
                "transform": item.transform(),
                "z": item.zValue()
            })
            if hasattr(item, 'pen'):
                data["color"] = item.pen().color()
                data["width"] = item.pen().width()
            elif hasattr(item, 'defaultTextColor'):
                data["color"] = item.defaultTextColor()

        return data if data else None

    def _deserialize_item(self, data):
        item = None
        if data["type"] == "path":
            pen = QPen(data["color"], data["width"])
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            item = EditablePathItem(data["path"])
            item.setPen(pen)
        elif data["type"] == "rect":
            r = data["rect"]
            item = EditableRectItem(r[0], r[1], r[2], r[3])
            item.setPen(QPen(data["color"], data["width"]))
        elif data["type"] == "circle":
            r = data["rect"]
            item = EditableEllipseItem(r[0], r[1], r[2], r[3])
            item.setPen(QPen(data["color"], data["width"]))
        elif data["type"] == "text":
            item = EditableTextItem(data["content"])
            item.setDefaultTextColor(data.get("color", data.get("default_color", QColor(0,0,0))))
            item.setFont(QFont(data["font_family"], data["font_size"]))
        
        if item:
            item.setPos(data["pos"][0], data["pos"][1])
            item.setRotation(data.get("rotation", 0))
            if "transform" in data:
                item.setTransform(data["transform"])
            if "z" in data:
                item.setZValue(data["z"])
            
            if not isinstance(item, (EditableRectItem, EditableEllipseItem, EditableTextItem, EditablePathItem)):
                item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
                item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        return item

    def copy_selected_items(self):
        self.clipboard = []
        selected = sorted(self.selectedItems(), key=lambda x: x.zValue())
        for item in selected:
            if item != self.page_item:
                data = self._serialize_item(item)
                if data:
                    self.clipboard.append(data)

    def paste_items(self):
        if not self.clipboard:
            return

        from commands import PasteAnnotationCommand
        new_items = []
        self.clearSelection()
        
        for data in self.clipboard:
            data_copy = data.copy()
            data_copy["pos"] = (data["pos"][0] + self.paste_offset, data["pos"][1] + self.paste_offset)
            
            item = self._deserialize_item(data_copy)
            if item:
                new_items.append(item)
        
        if new_items:
            if self.undo_stack:
                self.undo_stack.push(PasteAnnotationCommand(self, new_items))
            else:
                for item in new_items:
                    self.addItem(item)
                    item.setSelected(True)
            
            for data in self.clipboard:
                data["pos"] = (data["pos"][0] + self.paste_offset, data["pos"][1] + self.paste_offset)
            
            self.itemMoved.emit()

    def load_annotations(self, annotations):
        for item in self.items():
            if item != self.page_item:
                 self.removeItem(item)
        
        for data in annotations:
            item = self._deserialize_item(data)
            if item:
                self.addItem(item)

    def get_annotations(self):
        annotations = []
        all_items = sorted(self.items(), key=lambda x: x.zValue())
        for item in all_items:
            if item == self.page_item:
                continue
            data = self._serialize_item(item)
            if data:
                annotations.append(data)
        return annotations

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
            if "x" in props: item.setX(props["x"])
            if "y" in props: item.setY(props["y"])
            
            if "width" in props: 
                item.setScale(props["width"] / 10.0)
            
            # Update Font and Color - only if they actually changed to avoid extra overhead
            font_changed = "font_family" in props or "font_size" in props
            color_changed = "color" in props
            
            if font_changed or color_changed:
                font = item.font()
                if "font_family" in props: font.setFamily(props["font_family"])
                if "font_size" in props: font.setPointSize(props["font_size"])
                if font_changed:
                    item.setFont(font)
                
                if color_changed:
                    item.setDefaultTextColor(props["color"])
                
                # Update the document-wide format if needed (e.g. if text was manually edited)
                cursor = item.textCursor()
                if not cursor.isNull():
                    cursor.select(cursor.SelectionType.Document)
                    fmt = cursor.charFormat()
                    modified = False
                    if font_changed:
                        if "font_family" in props: fmt.setFontFamily(props["font_family"])
                        if "font_size" in props: fmt.setFontPointSize(props["font_size"])
                        modified = True
                    if color_changed:
                        fmt.setForeground(props["color"])
                        modified = True
                    
                    if modified:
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
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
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
