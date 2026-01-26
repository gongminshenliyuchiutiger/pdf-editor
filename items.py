from PyQt6.QtWidgets import QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsItem, QGraphicsObject, QGraphicsTextItem, QGraphicsPathItem
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPen, QColor, QBrush, QCursor

HANDLE_SIZE = 10

class ResizableMixin:
    """Mixin to handle selection handles drawing and hit testing"""
    def __init__(self):
        self.handles = {}
        self.current_handle = None
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)

    def boundingRect(self):
        """Override to include handles in update area to prevent ghosting"""
        # We need the core rect of the item
        r = self.get_local_rect()
        m = HANDLE_SIZE + 10 # Extra margin for safety and better interaction
        return r.adjusted(-m, -m, m, m)

    def get_local_rect(self):
        """Helper to get the core rectangle of the item for handles"""
        if isinstance(self, QGraphicsRectItem):
            return self.rect()
        if isinstance(self, QGraphicsEllipseItem):
            return self.rect()
        if isinstance(self, QGraphicsPathItem):
            return self.path().boundingRect()
        if isinstance(self, QGraphicsTextItem):
            # For text items, we use the base class's native bounding rect
            # We bypass the Python virtual dispatcher to avoid recursion if boundingRect is overridden
            return QGraphicsTextItem.boundingRect(self)
        return QRectF(0,0,0,0)

    # Combined flags for corners
    TopLeft = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
    TopRight = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight
    BottomLeft = Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft
    BottomRight = Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight
    Rotate = 0x100 # Custom flag for rotation

    def paint_handles(self, painter):
        if not self.isSelected():
            return

        painter.setPen(QPen(QColor("#4F46E5"), 1))
        painter.setBrush(QBrush(Qt.GlobalColor.white))
        
        rect = self.get_local_rect()
        handles = self._get_handle_rects(rect)
        for flag, h_rect in handles.items():
            if flag == self.Rotate:
                painter.setBrush(QBrush(QColor("#10B981"))) # Green for rotation
                painter.drawEllipse(h_rect)
                # Draw a line from top-middle to rotation handle
                tm = QPointF(rect.center().x(), rect.top())
                painter.drawLine(tm, h_rect.center())
                painter.setBrush(QBrush(Qt.GlobalColor.white))
            else:
                painter.drawEllipse(h_rect)
            
    def _get_handle_rects(self, r):
        hs = HANDLE_SIZE
        hw = hs / 2
        
        # Local coordinates handles (relative to item)
        tl = QRectF(r.left() - hw, r.top() - hw, hs, hs)
        tr = QRectF(r.right() - hw, r.top() - hw, hs, hs)
        bl = QRectF(r.left() - hw, r.bottom() - hw, hs, hs)
        br = QRectF(r.right() - hw, r.bottom() - hw, hs, hs)
        
        tm = QRectF(r.center().x() - hw, r.top() - hw, hs, hs)
        bm = QRectF(r.center().x() - hw, r.bottom() - hw, hs, hs)
        lm = QRectF(r.left() - hw, r.center().y() - hw, hs, hs)
        rm = QRectF(r.right() - hw, r.center().y() - hw, hs, hs)
        
        return {
            self.TopLeft: tl,
            self.TopRight: tr,
            self.BottomLeft: bl,
            self.BottomRight: br,
            Qt.AlignmentFlag.AlignTop: tm,
            Qt.AlignmentFlag.AlignBottom: bm,
            Qt.AlignmentFlag.AlignLeft: lm,
            Qt.AlignmentFlag.AlignRight: rm,
            self.Rotate: QRectF(r.center().x() - hw, r.top() - 30 - hw, hs, hs) # 30px above
        }
    
    def get_handle_at(self, pos):
        # pos is in local coordinates
        handles = self._get_handle_rects(self.get_local_rect())
        for flag, rect in handles.items():
            if rect.contains(pos):
                return flag
        return None

    def get_cursor(self, flag):
        if flag in [self.TopLeft, self.BottomRight]:
            return Qt.CursorShape.SizeFDiagCursor
        elif flag in [self.TopRight, self.BottomLeft]:
            return Qt.CursorShape.SizeBDiagCursor
        elif flag in [Qt.AlignmentFlag.AlignTop, Qt.AlignmentFlag.AlignBottom]:
            return Qt.CursorShape.SizeVerCursor
        elif flag in [Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignRight]:
            return Qt.CursorShape.SizeHorCursor
        elif flag == self.Rotate:
            return Qt.CursorShape.PointingHandCursor
        return Qt.CursorShape.ArrowCursor


class EditableRectItem(QGraphicsRectItem, ResizableMixin):
    def __init__(self, x, y, w, h):
        super().__init__(0, 0, w, h)
        self.setPos(x, y)
        ResizableMixin.__init__(self)

    def boundingRect(self):
        return ResizableMixin.boundingRect(self)

    def paint(self, painter, option, widget=None):
        # Draw the rect (using default implementation manually or super usually)
        # But QGraphicsRectItem.paint draws the rect.
        # We need to draw HANDLES on top.
        
        # Standard draw
        super().paint(painter, option, widget)
        
        # Draw handles
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        if self.isSelected():
            handle = self.get_handle_at(event.pos())
            if handle:
                self.setCursor(self.get_cursor(handle))
            else:
                self.setCursor(Qt.CursorShape.SizeAllCursor if self.isSelected() else Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)
        
    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange or change == QGraphicsItem.GraphicsItemChange.ItemRotationChange:
            self.setTransformOriginPoint(self.rect().center())
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            # Force update to show/hide handles
            self.update()
        return super().itemChange(change, value)


class EditableEllipseItem(QGraphicsEllipseItem, ResizableMixin):
    def __init__(self, x, y, w, h):
        super().__init__(0, 0, w, h)
        self.setPos(x, y)
        ResizableMixin.__init__(self)

    def boundingRect(self):
        return ResizableMixin.boundingRect(self)

    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        if self.isSelected():
            handle = self.get_handle_at(event.pos())
            if handle:
                self.setCursor(self.get_cursor(handle))
            else:
                self.setCursor(Qt.CursorShape.SizeAllCursor if self.isSelected() else Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange or change == QGraphicsItem.GraphicsItemChange.ItemRotationChange:
            self.setTransformOriginPoint(self.rect().center())
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.update()
        return super().itemChange(change, value)


class EditableTextItem(QGraphicsTextItem, ResizableMixin):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        ResizableMixin.__init__(self)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)

    def boundingRect(self):
        return ResizableMixin.boundingRect(self)

    def rect(self):
        # Text items use boundingRect as their core rect
        return QGraphicsTextItem.boundingRect(self)

    def get_local_rect(self):
        return self.rect()

    def setRect(self, rect_or_x, y=None, w=None, h=None):
        # Handle both (QRectF) and (x, y, w, h) signatures for compatibility
        pass

    def paint(self, painter, option, widget=None):
        # We need to draw a dashed border when selected to show the bounding box
        if self.isSelected():
            painter.setPen(QPen(QColor("#4F46E5"), 1, Qt.PenStyle.DashLine))
            painter.drawRect(self.rect())
        
        super().paint(painter, option, widget)
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        if self.isSelected():
            handle = self.get_handle_at(event.pos())
            if handle:
                self.setCursor(self.get_cursor(handle))
            else:
                self.setCursor(Qt.CursorShape.SizeAllCursor if self.isSelected() else Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange or change == QGraphicsItem.GraphicsItemChange.ItemRotationChange:
            self.setTransformOriginPoint(self.rect().center())
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.update()
        return super().itemChange(change, value)


class EditablePathItem(QGraphicsPathItem, ResizableMixin):
    def __init__(self, path, parent=None):
        super().__init__(path, parent)
        ResizableMixin.__init__(self)

    def boundingRect(self):
        return ResizableMixin.boundingRect(self)

    def get_local_rect(self):
        return self.path().boundingRect()

    def setRect(self, rect_or_x, y=None, w=None, h=None):
        pass

    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        if self.isSelected():
            handle = self.get_handle_at(event.pos())
            if handle:
                self.setCursor(self.get_cursor(handle))
            else:
                self.setCursor(Qt.CursorShape.SizeAllCursor if self.isSelected() else Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange or change == QGraphicsItem.GraphicsItemChange.ItemRotationChange:
            self.setTransformOriginPoint(self.get_local_rect().center())
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.update()
        return super().itemChange(change, value)
