from PyQt6.QtWidgets import QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsItem, QGraphicsObject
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
        # Original rect often comes from QGraphicsRectItem/EllipseItem
        # valid for both since they have rect() method
        r = self.rect() # rect() returns the shape's rect
        # Handles extend by HANDLE_SIZE/2 outwards
        m = HANDLE_SIZE / 2 + 1 # +1 for pen width safety
        return r.adjusted(-m, -m, m, m)

    # Combined flags for corners
    TopLeft = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
    TopRight = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight
    BottomLeft = Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft
    BottomRight = Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight

    def paint_handles(self, painter):
        if not self.isSelected():
            return

        painter.setPen(QPen(QColor("#4F46E5"), 1))
        painter.setBrush(QBrush(Qt.GlobalColor.white))
        
        rect = self.rect()
        handles = self._get_handle_rects(rect)
        for h_rect in handles.values():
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
            Qt.AlignmentFlag.AlignRight: rm
        }
    
    def get_handle_at(self, pos):
        # pos is in local coordinates
        handles = self._get_handle_rects(self.rect())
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
        return Qt.CursorShape.ArrowCursor


class EditableRectItem(QGraphicsRectItem, ResizableMixin):
    def __init__(self, x, y, w, h):
        super().__init__(x, y, w, h)
        ResizableMixin.__init__(self) # Initialize mixin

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
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            # Force update to show/hide handles
            self.update()
        return super().itemChange(change, value)


class EditableEllipseItem(QGraphicsEllipseItem, ResizableMixin):
    def __init__(self, x, y, w, h):
        super().__init__(x, y, w, h)
        ResizableMixin.__init__(self)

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
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.update()
        return super().itemChange(change, value)
