"""PDF 標註畫布場景（EditorScene）與檢視元件（EditorView）。"""

import math
from PyQt6.QtCore import Qt, QPointF, QRectF, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QTransform
from PyQt6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
)

from commands import (
    AddAnnotationCommand,
    ControlPointCommand,
    DeleteAnnotationCommand,
    FlipCommand,
    MoveAnnotationCommand,
    PasteAnnotationCommand,
    ResizeAnnotationCommand,
    RotateCommand,
)
from items import (
    EditableConnectorItem,
    EditableEllipseItem,
    EditableImageItem,
    EditablePathItem,
    EditableRectItem,
    EditableTextItem,
)
from locales import STRINGS


def _snap_angle_point(start: QPointF, current: QPointF) -> QPointF:
    dx = current.x() - start.x()
    dy = current.y() - start.y()
    dist = math.hypot(dx, dy)
    if dist < 1e-3:
        return current
    angle = math.atan2(dy, dx)
    snapped = round(angle / (math.pi / 4.0)) * (math.pi / 4.0)
    return QPointF(start.x() + dist * math.cos(snapped), start.y() + dist * math.sin(snapped))


class EditorScene(QGraphicsScene):
    """管理單一 PDF 頁面的繪圖、選取、變換、剪貼簿與標註序列化。"""

    itemMoved = pyqtSignal()
    toolChanged = pyqtSignal(str)

    def __init__(self, undo_stack=None, parent=None):
        super().__init__(parent)
        self.undo_stack = undo_stack
        self.page_item = None

        self.current_tool = "select"
        self.current_color = QColor("#EF4444")
        self.current_width = 2
        self.current_opacity = 100
        self.current_font = QFont("Microsoft JhengHei", 14)

        # 文字與區塊文字預設樣式
        self.current_text_bg_enabled = False
        self.current_text_bg_color = QColor("#FEF9C3")
        self.current_text_bg_opacity = 85
        self.current_text_border_width = 0
        self.current_text_border_color = QColor("#475569")
        self.current_text_align = "left"

        # 連接線與箭頭預設樣式
        self.current_arrow_mode = "end"       # none | end | both
        self.current_arrow_style = "solid"    # solid | open | stealth | dot
        self.current_line_style = "solid"     # solid | dash | dot

        # 形狀（矩形／圓形）預設填滿樣式
        self.current_fill_enabled = False
        self.current_fill_color = QColor("#FEF9C3")
        self.current_fill_opacity = 40

        self.clipboard = []
        self.paste_offset = 20

        self.drawing_path = None
        self.drawing_item = None
        self.start_point = QPointF()
        self.mouse_press_pos = QPointF()
        self.moving_item_start_pos = None
        self.resizing_target = None
        self.rotating_target = None
        self.point_edit_target = None  # (item, handle_flag, old_state)

        self.setItemIndexMethod(QGraphicsScene.ItemIndexMethod.NoIndex)

    def has_active_text_editor(self) -> bool:
        focus_item = self.focusItem()
        return isinstance(focus_item, EditableTextItem) and focus_item.is_editing()

    def finish_text_editing(self) -> None:
        for item in self.items():
            if isinstance(item, EditableTextItem) and item.is_editing():
                cursor = item.textCursor()
                cursor.clearSelection()
                item.setTextCursor(cursor)
                item.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
                item.clearFocus()

    def set_tool(self, tool_name: str, emit_signal: bool = False) -> None:
        self.finish_text_editing()
        self.current_tool = tool_name
        self.clearSelection()
        if emit_signal:
            self.toolChanged.emit(tool_name)

    def set_page_image(self, image) -> None:
        self.finish_text_editing()
        self.clear()
        self.page_item = None
        if image:
            pixmap = QPixmap.fromImage(image)
            self.page_item = self.addPixmap(pixmap)
            self.page_item.setZValue(-100)
            self.setSceneRect(0, 0, pixmap.width(), pixmap.height())

    def _effective_color(self, is_highlight: bool = False) -> QColor:
        color = QColor(self.current_color)
        if is_highlight:
            alpha = int(min(self.current_opacity, 45) * 2.55)
        else:
            alpha = int(self.current_opacity * 2.55)
        color.setAlpha(max(25, min(255, alpha)))
        return color

    def add_image_stamp(self, png_bytes: bytes, img_w: int, img_h: int, scene_pos: QPointF | None = None):
        """於目前頁面插入圖片／印章物件，並自動調整合適初始尺寸。"""
        if not self.page_item or not png_bytes:
            return None

        # 限制初始寬高在合理範圍（最大 220px），保持原始比例
        max_dim = 220.0
        scale = min(1.0, max_dim / max(1, img_w, img_h))
        w = max(32.0, img_w * scale)
        h = max(32.0, img_h * scale)

        if scene_pos is None:
            sr = self.sceneRect()
            pos = QPointF(sr.center().x() - w / 2.0, sr.center().y() - h / 2.0)
        else:
            pos = QPointF(scene_pos.x() - w / 2.0, scene_pos.y() - h / 2.0)

        item = EditableImageItem(png_bytes, pos.x(), pos.y(), w, h)
        item.img_opacity = self.current_opacity

        if self.undo_stack:
            self.undo_stack.push(AddAnnotationCommand(self, item))
        else:
            self.addItem(item)

        self.set_tool("select", emit_signal=True)
        item.setSelected(True)
        self.itemMoved.emit()
        return item

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        scene_pos = event.scenePos()
        self.mouse_press_pos = scene_pos

        if self.current_tool == "select":
            try:
                for item in self.selectedItems():
                    if item is None or item == self.page_item:
                        continue
                    if isinstance(item, EditableTextItem) and item.is_editing():
                        continue
                    if isinstance(
                        item,
                        (
                            EditableRectItem,
                            EditableEllipseItem,
                            EditableTextItem,
                            EditablePathItem,
                            EditableConnectorItem,
                            EditableImageItem,
                        ),
                    ):
                        handle = item.get_handle_at(item.mapFromScene(scene_pos))
                        if handle:
                            if isinstance(item, EditableConnectorItem) and handle in (
                                item.StartPoint,
                                item.EndPoint,
                                item.ControlPoint,
                            ):
                                old_state = (QPointF(item.p1), QPointF(item.p2), QPointF(item.ctrl), item.curved)
                                self.point_edit_target = (item, handle, old_state)
                            elif handle == item.Rotate:
                                item.setTransformOriginPoint(item.get_local_rect().center())
                                self.rotating_target = (item, item.rotation())
                                center = item.sceneBoundingRect().center()
                                vec = scene_pos - center
                                self.rotate_start_angle = math.degrees(math.atan2(vec.y(), vec.x()))
                            else:
                                self.resizing_target = (item, handle)
                                self.resize_start_rect = (
                                    item.rect() if hasattr(item, "rect") else item.get_local_rect()
                                )
                                self.resize_start_scale = item.scale()
                                self.resize_start_transform = QTransform(item.transform())
                                self.resize_start_pos = scene_pos
                                self.resize_start_pos_item = item.pos()
                            event.accept()
                            return
            except RuntimeError:
                pass

            view = self.views()[0] if self.views() else None
            transform = view.viewportTransform() if view else QTransform()
            item = self.itemAt(scene_pos, transform)
            if item and item != self.page_item:
                self.moving_item_start_pos = (item, item.pos())
            else:
                self.moving_item_start_pos = None
                self.finish_text_editing()
            super().mousePressEvent(event)

        elif self.current_tool in ("pen", "highlight"):
            if not self.page_item:
                return
            is_high = self.current_tool == "highlight"
            self.drawing_path = QPainterPath(scene_pos)
            pen_width = max(16, self.current_width * 4) if is_high else self.current_width
            pen = QPen(self._effective_color(is_highlight=is_high), pen_width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

            self.drawing_item = EditablePathItem(self.drawing_path)
            self.drawing_item.setPen(pen)
            self.addItem(self.drawing_item)

        elif self.current_tool in ("line", "arrow", "curve"):
            if not self.page_item:
                return
            self.start_point = scene_pos
            is_curved = self.current_tool == "curve"
            if self.current_tool == "line":
                a_mode = "none"
            elif self.current_tool == "arrow":
                a_mode = self.current_arrow_mode if self.current_arrow_mode != "none" else "end"
            else:
                a_mode = "none"

            self.drawing_item = EditableConnectorItem(
                QPointF(0, 0),
                QPointF(1, 1),
                curved=is_curved,
                arrow_mode=a_mode,
                arrow_style=self.current_arrow_style,
                line_style=self.current_line_style,
            )
            self.drawing_item.setPos(scene_pos)
            pen = QPen(self._effective_color(), self.current_width)
            self.drawing_item.setPen(pen)
            self.addItem(self.drawing_item)

        elif self.current_tool in ("rect", "circle", "text_block"):
            if not self.page_item:
                return
            self.start_point = scene_pos
            if self.current_tool == "rect":
                self.drawing_item = EditableRectItem(scene_pos.x(), scene_pos.y(), 1, 1)
                self.drawing_item.line_style = self.current_line_style
                self.drawing_item.fill_enabled = self.current_fill_enabled
                self.drawing_item.fill_color = QColor(self.current_fill_color)
                self.drawing_item.fill_opacity = self.current_fill_opacity
                pen = QPen(self._effective_color(), self.current_width)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                self.drawing_item.setPen(pen)
            elif self.current_tool == "circle":
                self.drawing_item = EditableEllipseItem(scene_pos.x(), scene_pos.y(), 1, 1)
                self.drawing_item.line_style = self.current_line_style
                self.drawing_item.fill_enabled = self.current_fill_enabled
                self.drawing_item.fill_color = QColor(self.current_fill_color)
                self.drawing_item.fill_opacity = self.current_fill_opacity
                pen = QPen(self._effective_color(), self.current_width)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                self.drawing_item.setPen(pen)
            else:
                # 拖曳預覽區塊文字框架
                self.drawing_item = EditableTextItem(
                    STRINGS["default_text"],
                    is_block=True,
                    block_w=60.0,
                    block_h=40.0,
                )
                self.drawing_item.setPos(scene_pos)
                self.drawing_item.setDefaultTextColor(self._effective_color())
                self.drawing_item.setFont(self.current_font)
                self.drawing_item.bg_enabled = True
                self.drawing_item.bg_color = QColor(self.current_text_bg_color)
                self.drawing_item.bg_opacity = self.current_text_bg_opacity
                self.drawing_item.border_width = max(0, self.current_text_border_width)
                self.drawing_item.border_color = QColor(self.current_text_border_color)
                self.drawing_item.set_text_align(self.current_text_align)
            self.addItem(self.drawing_item)

        elif self.current_tool == "text":
            if not self.page_item:
                return
            text_item = EditableTextItem(STRINGS["default_text"], is_block=False)
            text_item.setPos(scene_pos)
            text_item.setDefaultTextColor(self._effective_color())
            text_item.setFont(self.current_font)
            text_item.bg_enabled = self.current_text_bg_enabled
            text_item.bg_color = QColor(self.current_text_bg_color)
            text_item.bg_opacity = self.current_text_bg_opacity
            text_item.border_width = self.current_text_border_width
            text_item.border_color = QColor(self.current_text_border_color)
            text_item.set_text_align(self.current_text_align)

            if self.undo_stack:
                self.undo_stack.push(AddAnnotationCommand(self, text_item))
            else:
                self.addItem(text_item)

            self._enter_text_edit(text_item)

    def _enter_text_edit(self, text_item: EditableTextItem) -> None:
        self.set_tool("select", emit_signal=True)
        text_item.setSelected(True)
        text_item.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
        text_item.setFocus()
        cursor = text_item.textCursor()
        cursor.select(cursor.SelectionType.Document)
        text_item.setTextCursor(cursor)

    def mouseDoubleClickEvent(self, event):
        scene_pos = event.scenePos()
        view = self.views()[0] if self.views() else None
        transform = view.viewportTransform() if view else QTransform()
        item = self.itemAt(scene_pos, transform)
        if isinstance(item, EditableTextItem):
            item.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
            item.setFocus()
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        scene_pos = event.scenePos()

        if self.current_tool == "select":
            if self.point_edit_target:
                item, handle, _old_state = self.point_edit_target
                local_pos = item.mapFromScene(scene_pos)
                p1, p2, ctrl, curved = QPointF(item.p1), QPointF(item.p2), QPointF(item.ctrl), item.curved
                if handle == item.StartPoint:
                    if not curved and (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                        local_pos = _snap_angle_point(p2, local_pos)
                    p1 = local_pos
                elif handle == item.EndPoint:
                    if not curved and (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                        local_pos = _snap_angle_point(p1, local_pos)
                    p2 = local_pos
                elif handle == item.ControlPoint:
                    # 一旦拖曳橘色控制點，自動轉為平滑彎曲（直線與箭頭皆可彎曲！）
                    ctrl = local_pos
                    curved = True
                item.set_geometry_points(p1, p2, ctrl, curved)
                return

            if self.resizing_target:
                item, handle = self.resizing_target
                self._handle_resize(item, handle, scene_pos)
                return

            if self.rotating_target:
                item, start_angle = self.rotating_target
                center = item.sceneBoundingRect().center()
                vec = scene_pos - center
                current_angle = math.degrees(math.atan2(vec.y(), vec.x()))
                diff = current_angle - self.rotate_start_angle
                new_angle = start_angle + diff
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    new_angle = round(new_angle / 15.0) * 15.0
                item.setRotation(new_angle)
                return

            if self.moving_item_start_pos:
                if (scene_pos - self.mouse_press_pos).manhattanLength() < 3:
                    return

            super().mouseMoveEvent(event)

        elif self.current_tool in ("pen", "highlight") and self.drawing_path and self.drawing_item:
            self.drawing_path.lineTo(scene_pos)
            self.drawing_item.setPath(self.drawing_path)

        elif self.current_tool in ("line", "arrow", "curve") and self.drawing_item:
            target_pos = scene_pos
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                target_pos = _snap_angle_point(self.start_point, scene_pos)
            local_end = target_pos - self.start_point
            is_curved = self.current_tool == "curve"
            ctrl = (
                EditableConnectorItem.default_curve_ctrl(QPointF(0, 0), local_end)
                if is_curved
                else EditableConnectorItem.midpoint(QPointF(0, 0), local_end)
            )
            self.drawing_item.set_geometry_points(QPointF(0, 0), local_end, ctrl, is_curved)

        elif self.current_tool in ("rect", "circle", "text_block") and self.drawing_item:
            dx = scene_pos.x() - self.start_point.x()
            dy = scene_pos.y() - self.start_point.y()
            if self.current_tool != "text_block" and (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                side = max(abs(dx), abs(dy))
                dx = math.copysign(side, dx) if dx != 0 else side
                dy = math.copysign(side, dy) if dy != 0 else side

            end_x = self.start_point.x() + dx
            end_y = self.start_point.y() + dy
            x = min(self.start_point.x(), end_x)
            y = min(self.start_point.y(), end_y)
            w = max(1.0, abs(end_x - self.start_point.x()))
            h = max(1.0, abs(end_y - self.start_point.y()))
            self.drawing_item.setPos(x, y)
            self.drawing_item.setRect(0, 0, w, h)

    def mouseReleaseEvent(self, event):
        if self.current_tool == "select":
            if self.point_edit_target:
                item, _handle, old_state = self.point_edit_target
                new_state = (QPointF(item.p1), QPointF(item.p2), QPointF(item.ctrl), item.curved)
                if new_state != old_state and self.undo_stack:
                    self.undo_stack.push(ControlPointCommand(self, item, old_state, new_state))
                self.point_edit_target = None
                self.itemMoved.emit()
                return

            if self.resizing_target:
                item, _ = self.resizing_target
                if self.undo_stack:
                    new_rect = item.rect() if hasattr(item, "rect") else item.get_local_rect()
                    self.undo_stack.push(
                        ResizeAnnotationCommand(
                            self,
                            item,
                            self.resize_start_rect,
                            new_rect,
                            self.resize_start_scale,
                            item.scale(),
                            self.resize_start_pos_item,
                            item.pos(),
                            self.resize_start_transform,
                            QTransform(item.transform()),
                        )
                    )
                self.resizing_target = None
                self.itemMoved.emit()
                return

            if self.rotating_target:
                item, start_angle = self.rotating_target
                if abs(item.rotation() - start_angle) > 0.01 and self.undo_stack:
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

        elif self.current_tool in ("pen", "highlight", "line", "arrow", "curve", "rect", "circle", "text_block"):
            if self.drawing_item:
                is_valid = True
                if isinstance(self.drawing_item, (EditableRectItem, EditableEllipseItem)):
                    r = self.drawing_item.rect()
                    is_valid = r.width() >= 3 or r.height() >= 3
                elif isinstance(self.drawing_item, EditableConnectorItem):
                    is_valid = math.hypot(
                        self.drawing_item.p2.x() - self.drawing_item.p1.x(),
                        self.drawing_item.p2.y() - self.drawing_item.p1.y(),
                    ) >= 5.0
                elif isinstance(self.drawing_item, EditablePathItem):
                    r = self.drawing_item.path().boundingRect()
                    is_valid = r.width() >= 2 or r.height() >= 2
                elif isinstance(self.drawing_item, EditableTextItem) and self.drawing_item.is_block:
                    # 若只是單點一下沒有拖曳，自動給予舒適的預設區塊大小
                    if self.drawing_item.block_width < 65 and self.drawing_item.block_height < 45:
                        self.drawing_item.setRect(0, 0, 220.0, 96.0)

                item_ref = self.drawing_item
                self.removeItem(item_ref)
                if is_valid:
                    if self.undo_stack:
                        self.undo_stack.push(AddAnnotationCommand(self, item_ref))
                    else:
                        self.addItem(item_ref)

                    if isinstance(item_ref, EditableTextItem) and item_ref.is_block:
                        self._enter_text_edit(item_ref)
                    elif isinstance(item_ref, EditableConnectorItem) and item_ref.curved:
                        self.set_tool("select", emit_signal=True)
                        item_ref.setSelected(True)

            self.drawing_path = None
            self.drawing_item = None

    def _handle_resize(self, item, handle, scene_pos: QPointF) -> None:
        start_rect = self.resize_start_rect
        start_pos_item = self.resize_start_pos_item

        dp = scene_pos - self.resize_start_pos
        angle = item.rotation()
        if abs(angle) > 0.01:
            rad = math.radians(-angle)
            cos_r, sin_r = math.cos(rad), math.sin(rad)
            dp = QPointF(dp.x() * cos_r - dp.y() * sin_r, dp.x() * sin_r + dp.y() * cos_r)

        l, t, r, b = start_rect.left(), start_rect.top(), start_rect.right(), start_rect.bottom()

        if handle & Qt.AlignmentFlag.AlignLeft:
            l += dp.x()
        if handle & Qt.AlignmentFlag.AlignRight:
            r += dp.x()
        if handle & Qt.AlignmentFlag.AlignTop:
            t += dp.y()
        if handle & Qt.AlignmentFlag.AlignBottom:
            b += dp.y()

        min_dim = 16.0 if isinstance(item, (EditableImageItem, EditableTextItem)) else 8.0
        if r - l < min_dim:
            if handle & Qt.AlignmentFlag.AlignLeft:
                l = r - min_dim
            else:
                r = l + min_dim
        if b - t < min_dim:
            if handle & Qt.AlignmentFlag.AlignTop:
                t = b - min_dim
            else:
                b = t + min_dim

        # 圖片印章拖曳四個角落時預設保持原始長寬比，避免印章變形
        if isinstance(item, EditableImageItem) and handle in (
            item.TopLeft,
            item.TopRight,
            item.BottomLeft,
            item.BottomRight,
        ):
            ratio = item.aspect_ratio()
            new_w = r - l
            new_h = max(min_dim, new_w / ratio)
            if handle & Qt.AlignmentFlag.AlignTop:
                t = b - new_h
            else:
                b = t + new_h

        dx = l - start_rect.left()
        dy = t - start_rect.top()

        if isinstance(item, EditableTextItem):
            if item.is_block:
                item.setRect(0, 0, r - l, b - t)
                item.setPos(start_pos_item + QPointF(dx, dy))
            else:
                ratio = (b - t) / start_rect.height() if start_rect.height() > 0 else 1.0
                item.setScale(max(0.2, self.resize_start_scale * ratio))
                item.setPos(start_pos_item + QPointF(dx, dy))

        elif isinstance(item, EditablePathItem):
            sx = (r - l) / start_rect.width() if start_rect.width() > 0 else 1.0
            sy = (b - t) / start_rect.height() if start_rect.height() > 0 else 1.0
            anchor = start_rect.topLeft()
            scale_m = (
                QTransform()
                .translate(anchor.x(), anchor.y())
                .scale(sx, sy)
                .translate(-anchor.x(), -anchor.y())
            )
            item.setTransform(scale_m * self.resize_start_transform)
            item.setPos(start_pos_item + QPointF(dx, dy))

        else:
            item.setRect(0, 0, r - l, b - t)
            item.setPos(start_pos_item + QPointF(dx, dy))

    def delete_selected_items(self) -> None:
        if self.has_active_text_editor():
            return
        try:
            to_delete = [i for i in self.selectedItems() if i is not None and i != self.page_item]
            if not to_delete:
                return
            if self.undo_stack:
                self.undo_stack.push(DeleteAnnotationCommand(self, to_delete))
            else:
                for item in to_delete:
                    self.removeItem(item)
            self.clearSelection()
            self.itemMoved.emit()
        except RuntimeError:
            pass

    def nudge_selected_items(self, dx: float, dy: float) -> None:
        if self.has_active_text_editor():
            return
        items = [i for i in self.selectedItems() if i is not None and i != self.page_item]
        if not items:
            return
        for item in items:
            old_pos = item.pos()
            new_pos = old_pos + QPointF(dx, dy)
            if self.undo_stack:
                self.undo_stack.push(MoveAnnotationCommand(self, item, old_pos, new_pos))
            else:
                item.setPos(new_pos)
        self.itemMoved.emit()

    def rotate_selected_items(self, angle_delta: float) -> None:
        if self.has_active_text_editor():
            return
        to_rotate = [i for i in self.selectedItems() if i is not None and i != self.page_item]
        if not to_rotate:
            return
        for item in to_rotate:
            old_angle = item.rotation()
            new_angle = (old_angle + angle_delta) % 360
            br = item.get_local_rect() if hasattr(item, "get_local_rect") else item.boundingRect()
            item.setTransformOriginPoint(br.center())
            if self.undo_stack:
                self.undo_stack.push(RotateCommand(self, item, old_angle, new_angle))
            else:
                item.setRotation(new_angle)
        self.itemMoved.emit()

    def flip_selected_items(self, axis: str) -> None:
        if self.has_active_text_editor():
            return
        to_flip = [i for i in self.selectedItems() if i is not None and i != self.page_item]
        if not to_flip:
            return
        if self.undo_stack:
            self.undo_stack.push(FlipCommand(self, to_flip, axis))
        self.itemMoved.emit()

    def straighten_selected_connectors(self) -> None:
        """將已選取的彎曲線段／彎曲箭頭一鍵拉直。"""
        items = [i for i in self.selectedItems() if isinstance(i, EditableConnectorItem)]
        for item in items:
            if item.curved:
                old_state = (QPointF(item.p1), QPointF(item.p2), QPointF(item.ctrl), item.curved)
                new_state = (QPointF(item.p1), QPointF(item.p2), item.midpoint(item.p1, item.p2), False)
                if self.undo_stack:
                    self.undo_stack.push(ControlPointCommand(self, item, old_state, new_state))
                else:
                    item.straighten()
        self.itemMoved.emit()

    # --- 剪貼簿與序列化 ---
    def _serialize_item(self, item) -> dict | None:
        data = None
        if isinstance(item, EditableConnectorItem):
            heads_raw = []
            for h in item.get_arrow_geometries():
                entry = {
                    "style": h["style"],
                    "points": [(pt.x(), pt.y()) for pt in h.get("points", [])],
                    "radius": h.get("radius", 0.0),
                    "shorten": (h["shorten"].x(), h["shorten"].y()),
                }
                if "center" in h:
                    entry["center"] = (h["center"].x(), h["center"].y())
                heads_raw.append(entry)
            data = {
                "type": "connector",
                "p1": (item.p1.x(), item.p1.y()),
                "p2": (item.p2.x(), item.p2.y()),
                "ctrl": (item.ctrl.x(), item.ctrl.y()),
                "curved": item.curved,
                "arrow_mode": item.arrow_mode,
                "arrow_style": item.arrow_style,
                "line_style": item.line_style,
                "heads": heads_raw,
            }
        elif isinstance(item, EditableImageItem):
            rect = item.rect()
            data = {
                "type": "image",
                "png_bytes": bytes(item.png_bytes),
                "rect": (rect.x(), rect.y(), rect.width(), rect.height()),
                "img_opacity": item.img_opacity,
            }
        elif isinstance(item, (EditablePathItem, QGraphicsPathItem)) and not isinstance(
            item, (EditableRectItem, EditableEllipseItem)
        ):
            data = {
                "type": "path",
                "path": QPainterPath(item.path()),
            }
        elif isinstance(item, EditableRectItem):
            rect = item.rect()
            data = {
                "type": "rect",
                "rect": (rect.x(), rect.y(), rect.width(), rect.height()),
                "line_style": item.line_style,
                "fill_enabled": item.fill_enabled,
                "fill_color": QColor(item.fill_color),
                "fill_opacity": item.fill_opacity,
            }
        elif isinstance(item, EditableEllipseItem):
            rect = item.rect()
            data = {
                "type": "circle",
                "rect": (rect.x(), rect.y(), rect.width(), rect.height()),
                "line_style": item.line_style,
                "fill_enabled": item.fill_enabled,
                "fill_color": QColor(item.fill_color),
                "fill_opacity": item.fill_opacity,
            }
        elif isinstance(item, EditableTextItem):
            font = item.font()
            br = item.box_rect()
            data = {
                "type": "text",
                "content": item.toPlainText(),
                "font_family": font.family(),
                "font_size": font.pointSize() if font.pointSize() > 0 else 14,
                "default_color": QColor(item.defaultTextColor()),
                "is_block": item.is_block,
                "block_width": item.block_width,
                "block_height": item.block_height,
                "bg_enabled": item.bg_enabled,
                "bg_color": QColor(item.bg_color),
                "bg_opacity": item.bg_opacity,
                "border_width": item.border_width,
                "border_color": QColor(item.border_color),
                "text_align": item.text_align,
                "box_rect": (br.x(), br.y(), br.width(), br.height()),
            }

        if data is None:
            return None

        data.update(
            {
                "pos": (item.pos().x(), item.pos().y()),
                "rotation": item.rotation(),
                "scale": item.scale(),
                "transform": QTransform(item.transform()),
                "scene_transform": QTransform(item.sceneTransform()),
                "z": item.zValue(),
            }
        )
        if hasattr(item, "pen") and not isinstance(item, EditableImageItem):
            data["color"] = QColor(item.pen().color())
            data["width"] = item.pen().width()
        elif hasattr(item, "defaultTextColor"):
            data["color"] = QColor(item.defaultTextColor())

        return data

    def _deserialize_item(self, data: dict):
        item = None
        item_type = data.get("type")
        if item_type == "connector":
            item = EditableConnectorItem(
                QPointF(*data["p1"]),
                QPointF(*data["p2"]),
                ctrl=QPointF(*data["ctrl"]),
                curved=bool(data.get("curved", False)),
                arrow_mode=data.get("arrow_mode", "none"),
                arrow_style=data.get("arrow_style", "solid"),
                line_style=data.get("line_style", "solid"),
            )
            item.setPen(QPen(QColor(data["color"]), data["width"]))
        elif item_type == "image":
            r = data["rect"]
            item = EditableImageItem(data["png_bytes"], r[0], r[1], r[2], r[3])
            item.img_opacity = int(data.get("img_opacity", 100))
        elif item_type == "path":
            pen = QPen(QColor(data["color"]), data["width"])
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            item = EditablePathItem(QPainterPath(data["path"]))
            item.setPen(pen)
        elif item_type == "rect":
            r = data["rect"]
            item = EditableRectItem(r[0], r[1], r[2], r[3])
            item.line_style = data.get("line_style", "solid")
            item.fill_enabled = bool(data.get("fill_enabled", False))
            item.fill_color = QColor(data.get("fill_color", "#FEF9C3"))
            item.fill_opacity = int(data.get("fill_opacity", 40))
            pen = QPen(QColor(data["color"]), data["width"])
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            item.setPen(pen)
        elif item_type == "circle":
            r = data["rect"]
            item = EditableEllipseItem(r[0], r[1], r[2], r[3])
            item.line_style = data.get("line_style", "solid")
            item.fill_enabled = bool(data.get("fill_enabled", False))
            item.fill_color = QColor(data.get("fill_color", "#FEF9C3"))
            item.fill_opacity = int(data.get("fill_opacity", 40))
            pen = QPen(QColor(data["color"]), data["width"])
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            item.setPen(pen)
        elif item_type == "text":
            is_block = bool(data.get("is_block", False))
            item = EditableTextItem(
                data["content"],
                is_block=is_block,
                block_w=float(data.get("block_width", 200.0)),
                block_h=float(data.get("block_height", 90.0)),
            )
            item.setDefaultTextColor(QColor(data.get("color", data.get("default_color", QColor(0, 0, 0)))))
            item.setFont(QFont(data.get("font_family", "Microsoft JhengHei"), data.get("font_size", 14)))
            item.bg_enabled = bool(data.get("bg_enabled", is_block))
            item.bg_color = QColor(data.get("bg_color", "#FEF9C3"))
            item.bg_opacity = int(data.get("bg_opacity", 85 if is_block else 100))
            item.border_width = int(data.get("border_width", 1 if is_block else 0))
            item.border_color = QColor(data.get("border_color", "#475569"))
            item.set_text_align(data.get("text_align", "left"))

        if item:
            item.setPos(data["pos"][0], data["pos"][1])
            item.setScale(data.get("scale", 1.0))
            item.setTransformOriginPoint(item.get_local_rect().center())
            item.setRotation(data.get("rotation", 0.0))
            if "transform" in data:
                item.setTransform(QTransform(data["transform"]))
            if "z" in data:
                item.setZValue(data["z"])
        return item

    def copy_selected_items(self) -> None:
        if self.has_active_text_editor():
            return
        self.clipboard = []
        selected = sorted(self.selectedItems(), key=lambda x: x.zValue())
        for item in selected:
            if item != self.page_item:
                data = self._serialize_item(item)
                if data:
                    self.clipboard.append(data)

    def paste_items(self) -> None:
        if self.has_active_text_editor() or not self.clipboard:
            return
        new_items = []
        for data in self.clipboard:
            data_copy = data.copy()
            data_copy["pos"] = (
                data["pos"][0] + self.paste_offset,
                data["pos"][1] + self.paste_offset,
            )
            item = self._deserialize_item(data_copy)
            if item:
                new_items.append(item)

        if new_items:
            if self.undo_stack:
                self.undo_stack.push(PasteAnnotationCommand(self, new_items))
            else:
                self.clearSelection()
                for item in new_items:
                    self.addItem(item)
                    item.setSelected(True)
            for data in self.clipboard:
                data["pos"] = (
                    data["pos"][0] + self.paste_offset,
                    data["pos"][1] + self.paste_offset,
                )
            self.itemMoved.emit()

    def load_annotations(self, annotations: list) -> None:
        for item in list(self.items()):
            if item != self.page_item:
                self.removeItem(item)
        for data in annotations:
            item = self._deserialize_item(data)
            if item:
                self.addItem(item)

    def get_annotations(self) -> list:
        annotations = []
        all_items = sorted(self.items(), key=lambda x: x.zValue())
        for item in all_items:
            if item == self.page_item:
                continue
            data = self._serialize_item(item)
            if data:
                annotations.append(data)
        return annotations

    # --- 屬性讀寫 ---
    def get_item_category(self, item) -> str:
        if isinstance(item, EditableConnectorItem):
            return "connector"
        if isinstance(item, EditableImageItem):
            return "image"
        if isinstance(item, EditableTextItem):
            return "text"
        if isinstance(item, (EditableRectItem, EditableEllipseItem)):
            return "shape"
        return "path"

    def get_item_type_name(self, item) -> str:
        if isinstance(item, EditableConnectorItem):
            if item.arrow_mode != "none":
                return STRINGS["type_arrow"]
            return STRINGS["type_curve"] if item.curved else STRINGS["type_line"]
        if isinstance(item, EditableImageItem):
            return STRINGS["type_image"]
        if isinstance(item, EditableRectItem):
            return STRINGS["type_rect"]
        if isinstance(item, EditableEllipseItem):
            return STRINGS["type_circle"]
        if isinstance(item, EditableTextItem):
            return STRINGS["type_text_block"] if item.is_block else STRINGS["type_text"]
        if isinstance(item, EditablePathItem):
            return STRINGS["type_path"]
        return ""

    def get_item_properties(self, item) -> dict:
        props = {
            "x": item.pos().x(),
            "y": item.pos().y(),
            "item_type": self.get_item_type_name(item),
            "category": self.get_item_category(item),
        }

        if isinstance(item, EditableConnectorItem):
            qc = item.pen().color()
            props["color"] = QColor(qc.red(), qc.green(), qc.blue())
            props["opacity"] = max(10, round(qc.alpha() / 2.55))
            props["width"] = max(1, item.pen().width())
            r = item.get_local_rect()
            props["x"] = item.pos().x() + r.x()
            props["y"] = item.pos().y() + r.y()
            props["arrow_mode"] = item.arrow_mode
            props["arrow_style"] = item.arrow_style
            props["line_style"] = item.line_style
            props["curved"] = item.curved
        elif isinstance(item, EditableImageItem):
            props["opacity"] = item.img_opacity
            props["x"] = item.pos().x() + item.rect().x()
            props["y"] = item.pos().y() + item.rect().y()
            props["w"] = item.rect().width()
            props["h"] = item.rect().height()
        elif isinstance(item, QGraphicsPathItem):
            qc = item.pen().color()
            props["color"] = QColor(qc.red(), qc.green(), qc.blue())
            props["opacity"] = max(10, round(qc.alpha() / 2.55))
            props["width"] = max(1, item.pen().width())
            r = item.get_local_rect()
            props["x"] = item.pos().x() + r.x()
            props["y"] = item.pos().y() + r.y()
            props["w"] = r.width()
            props["h"] = r.height()
        elif isinstance(item, (EditableRectItem, EditableEllipseItem)):
            qc = item.pen().color()
            props["color"] = QColor(qc.red(), qc.green(), qc.blue())
            props["opacity"] = max(10, round(qc.alpha() / 2.55))
            props["width"] = max(0, item.pen().width())
            props["line_style"] = item.line_style
            props["fill_enabled"] = item.fill_enabled
            props["fill_color"] = QColor(item.fill_color)
            props["fill_opacity"] = item.fill_opacity
            props["x"] = item.pos().x() + item.rect().x()
            props["y"] = item.pos().y() + item.rect().y()
            props["w"] = item.rect().width()
            props["h"] = item.rect().height()
        elif isinstance(item, EditableTextItem):
            qc = item.defaultTextColor()
            props["color"] = QColor(qc.red(), qc.green(), qc.blue())
            props["opacity"] = max(10, round(qc.alpha() / 2.55))
            props["x"] = item.pos().x()
            props["y"] = item.pos().y()
            if item.is_block:
                props["w"] = item.block_width
                props["h"] = item.block_height
            font = item.font()
            props["font_family"] = font.family()
            props["font_size"] = font.pointSize() if font.pointSize() > 0 else 14
            props["text_bg_enabled"] = item.bg_enabled
            props["text_bg_color"] = QColor(item.bg_color)
            props["text_bg_opacity"] = item.bg_opacity
            props["text_border_width"] = item.border_width
            props["text_border_color"] = QColor(item.border_color)
            props["text_align"] = item.text_align

        return props

    def update_item_properties(self, item, props: dict) -> None:
        if isinstance(item, EditableImageItem):
            r = item.rect()
            if "x" in props:
                item.setX(props["x"] - r.x())
            if "y" in props:
                item.setY(props["y"] - r.y())
            if "w" in props or "h" in props:
                item.setRect(r.x(), r.y(), max(16, props.get("w", r.width())), max(16, props.get("h", r.height())))
            if "opacity" in props:
                item.img_opacity = int(props["opacity"])
                item.update()
            return

        if isinstance(item, EditableConnectorItem):
            r = item.get_local_rect()
            if "x" in props:
                item.setX(props["x"] - r.x())
            if "y" in props:
                item.setY(props["y"] - r.y())
            if "color" in props or "opacity" in props or "width" in props:
                pen = item.pen()
                qc = QColor(props["color"]) if "color" in props else QColor(pen.color())
                alpha = int(props["opacity"] * 2.55) if "opacity" in props else pen.color().alpha()
                qc.setAlpha(max(25, min(255, alpha)))
                pen.setColor(qc)
                if "width" in props:
                    pen.setWidth(props["width"])
                item.setPen(pen)
            if "arrow_mode" in props:
                item.arrow_mode = props["arrow_mode"]
            if "arrow_style" in props:
                item.arrow_style = props["arrow_style"]
            if "line_style" in props:
                item.line_style = props["line_style"]
            item.prepareGeometryChange()
            item.update()
            return

        if isinstance(item, (EditableRectItem, EditableEllipseItem)):
            r = item.rect()
            new_w = max(1, props.get("w", r.width()))
            new_h = max(1, props.get("h", r.height()))
            if "x" in props:
                item.setX(props["x"] - r.x())
            if "y" in props:
                item.setY(props["y"] - r.y())
            if "w" in props or "h" in props:
                item.setRect(r.x(), r.y(), new_w, new_h)

            if "color" in props or "opacity" in props or "width" in props:
                pen = item.pen()
                qc = QColor(props["color"]) if "color" in props else QColor(pen.color())
                alpha = int(props["opacity"] * 2.55) if "opacity" in props else pen.color().alpha()
                qc.setAlpha(max(25, min(255, alpha)))
                pen.setColor(qc)
                if "width" in props:
                    pen.setWidth(max(0, int(props["width"])))
                item.setPen(pen)

            if "line_style" in props:
                item.line_style = props["line_style"]
            if "fill_enabled" in props:
                item.fill_enabled = bool(props["fill_enabled"])
            if "fill_color" in props:
                item.fill_color = QColor(props["fill_color"])
            if "fill_opacity" in props:
                item.fill_opacity = int(props["fill_opacity"])
            item.update()

        elif isinstance(item, QGraphicsPathItem):
            r = item.get_local_rect()
            if "x" in props:
                item.setX(props["x"] - r.x())
            if "y" in props:
                item.setY(props["y"] - r.y())
            if "color" in props or "opacity" in props or "width" in props:
                pen = item.pen()
                qc = QColor(props["color"]) if "color" in props else QColor(pen.color())
                alpha = int(props["opacity"] * 2.55) if "opacity" in props else pen.color().alpha()
                qc.setAlpha(max(25, min(255, alpha)))
                pen.setColor(qc)
                if "width" in props:
                    pen.setWidth(props["width"])
                item.setPen(pen)
                item.update()

        elif isinstance(item, EditableTextItem):
            if "x" in props:
                item.setX(props["x"])
            if "y" in props:
                item.setY(props["y"])
            if item.is_block and ("w" in props or "h" in props):
                item.setRect(0, 0, props.get("w", item.block_width), props.get("h", item.block_height))

            if "font_family" in props or "font_size" in props:
                font = item.font()
                if "font_family" in props:
                    font.setFamily(props["font_family"])
                if "font_size" in props:
                    font.setPointSize(props["font_size"])
                item.setFont(font)

            if "color" in props or "opacity" in props:
                old_c = item.defaultTextColor()
                qc = QColor(props["color"]) if "color" in props else QColor(old_c)
                alpha = int(props["opacity"] * 2.55) if "opacity" in props else old_c.alpha()
                qc.setAlpha(max(25, min(255, alpha)))
                item.setDefaultTextColor(qc)

            box_changed = False
            if "text_bg_enabled" in props:
                item.bg_enabled = bool(props["text_bg_enabled"])
                box_changed = True
            if "text_bg_color" in props:
                item.bg_color = QColor(props["text_bg_color"])
                box_changed = True
            if "text_bg_opacity" in props:
                item.bg_opacity = int(props["text_bg_opacity"])
                box_changed = True
            if "text_border_width" in props:
                item.border_width = int(props["text_border_width"])
                box_changed = True
            if "text_border_color" in props:
                item.border_color = QColor(props["text_border_color"])
                box_changed = True
            if "text_align" in props:
                item.set_text_align(props["text_align"])
                box_changed = True

            if box_changed:
                item.prepareGeometryChange()
                item.update()

    def update_defaults(self, props: dict) -> None:
        if "color" in props:
            self.current_color = QColor(props["color"])
        if "opacity" in props:
            self.current_opacity = int(props["opacity"])
        if "width" in props:
            self.current_width = int(props["width"])
        if "font_family" in props:
            self.current_font.setFamily(props["font_family"])
        if "font_size" in props:
            self.current_font.setPointSize(int(props["font_size"]))
        if "text_bg_enabled" in props:
            self.current_text_bg_enabled = bool(props["text_bg_enabled"])
        if "text_bg_color" in props:
            self.current_text_bg_color = QColor(props["text_bg_color"])
        if "text_bg_opacity" in props:
            self.current_text_bg_opacity = int(props["text_bg_opacity"])
        if "text_border_width" in props:
            self.current_text_border_width = int(props["text_border_width"])
        if "text_border_color" in props:
            self.current_text_border_color = QColor(props["text_border_color"])
        if "text_align" in props:
            self.current_text_align = props["text_align"]
        if "arrow_mode" in props:
            self.current_arrow_mode = props["arrow_mode"]
        if "arrow_style" in props:
            self.current_arrow_style = props["arrow_style"]
        if "line_style" in props:
            self.current_line_style = props["line_style"]
        if "fill_enabled" in props:
            self.current_fill_enabled = bool(props["fill_enabled"])
        if "fill_color" in props:
            self.current_fill_color = QColor(props["fill_color"])
        if "fill_opacity" in props:
            self.current_fill_opacity = int(props["fill_opacity"])

    def get_defaults(self) -> dict:
        return {
            "color": QColor(self.current_color),
            "opacity": self.current_opacity,
            "width": self.current_width,
            "font_family": self.current_font.family(),
            "font_size": self.current_font.pointSize(),
            "text_bg_enabled": self.current_text_bg_enabled,
            "text_bg_color": QColor(self.current_text_bg_color),
            "text_bg_opacity": self.current_text_bg_opacity,
            "text_border_width": self.current_text_border_width,
            "text_border_color": QColor(self.current_text_border_color),
            "text_align": self.current_text_align,
            "arrow_mode": self.current_arrow_mode,
            "arrow_style": self.current_arrow_style,
            "line_style": self.current_line_style,
            "fill_enabled": self.current_fill_enabled,
            "fill_color": QColor(self.current_fill_color),
            "fill_opacity": self.current_fill_opacity,
            "category": "default",
        }


class EditorView(QGraphicsView):
    """支援平滑縮放、中鍵拖曳平移與符合視窗的檢視器。"""

    zoomChanged = pyqtSignal(float)
    MIN_ZOOM = 0.2
    MAX_ZOOM = 5.0

    def __init__(self, scene: EditorScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)

        self._zoom = 1.0
        self._middle_panning = False
        self._pan_start = QPointF()

    def current_zoom(self) -> float:
        return self._zoom

    def set_zoom(self, target_zoom: float) -> None:
        clamped = max(self.MIN_ZOOM, min(self.MAX_ZOOM, target_zoom))
        if abs(clamped - self._zoom) < 1e-4:
            return
        factor = clamped / self._zoom
        self._zoom = clamped
        self.scale(factor, factor)
        self.zoomChanged.emit(self._zoom)

    def zoom_in(self) -> None:
        self.set_zoom(self._zoom * 1.2)

    def zoom_out(self) -> None:
        self.set_zoom(self._zoom / 1.2)

    def fit_page(self) -> None:
        scene = self.scene()
        if not scene or scene.sceneRect().isEmpty():
            return
        self.resetTransform()
        self.fitInView(scene.sceneRect().adjusted(-24, -24, 24, 24), Qt.AspectRatioMode.KeepAspectRatio)
        self._zoom = max(self.MIN_ZOOM, min(self.MAX_ZOOM, self.transform().m11()))
        self.zoomChanged.emit(self._zoom)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            factor = 1.15 if event.angleDelta().y() > 0 else (1.0 / 1.15)
            self.set_zoom(self._zoom * factor)
            event.accept()
        else:
            super().wheelEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._middle_panning = True
            self._pan_start = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._middle_panning:
            delta = event.position() - self._pan_start
            self._pan_start = event.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - delta.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - delta.y()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton and self._middle_panning:
            self._middle_panning = False
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)
