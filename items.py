"""畫布可編輯標註物件：統一可彎曲連接線／箭頭、文字與區塊文字、圖片印章、形狀與手繪路徑。"""

import math
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPixmap,
    QPolygonF,
    QTextOption,
)
from PyQt6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsTextItem,
    QStyle,
    QStyleOptionGraphicsItem,
)

HANDLE_SIZE = 9
ROTATE_HANDLE_OFFSET = 26


def compute_arrow_head(
    tip: QPointF,
    from_pt: QPointF,
    stroke_w: float,
    style: str = "solid",
) -> dict:
    """
    依端點方向與線寬計算箭頭幾何（供畫布繪製與 PDF 匯出共用）。
    回傳 dict: {"style": ..., "points": [QPointF...], "radius": float, "shorten": QPointF}
    """
    dx = tip.x() - from_pt.x()
    dy = tip.y() - from_pt.y()
    length = math.hypot(dx, dy)
    if length < 1.0:
        return {"style": style, "points": [], "radius": 0.0, "shorten": tip}

    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    w = max(1.5, stroke_w)
    head_len = min(length * 0.45, max(12.0, w * 4.2))
    half_w = head_len * 0.44

    if style == "dot":
        radius = max(3.5, w * 1.6)
        return {
            "style": "dot",
            "center": tip,
            "radius": radius,
            "points": [],
            "shorten": tip,
        }

    base_x = tip.x() - ux * head_len
    base_y = tip.y() - uy * head_len
    left = QPointF(base_x + px * half_w, base_y + py * half_w)
    right = QPointF(base_x - px * half_w, base_y - py * half_w)

    if style == "stealth":
        notch = QPointF(tip.x() - ux * (head_len * 0.68), tip.y() - uy * (head_len * 0.68))
        return {
            "style": "stealth",
            "points": [tip, left, notch, right],
            "radius": 0.0,
            "shorten": notch,
        }
    if style == "open":
        return {
            "style": "open",
            "points": [left, tip, right],
            "radius": 0.0,
            "shorten": tip,
        }
    # solid 實心三角
    mid_base = QPointF((left.x() + right.x()) * 0.5, (left.y() + right.y()) * 0.5)
    return {
        "style": "solid",
        "points": [tip, left, right],
        "radius": 0.0,
        "shorten": mid_base,
    }


def apply_line_style(pen: QPen, line_style: str) -> QPen:
    """套用實線／虛線／點線樣式至 QPen。"""
    if line_style == "dash":
        pen.setStyle(Qt.PenStyle.DashLine)
    elif line_style == "dot":
        pen.setStyle(Qt.PenStyle.DotLine)
    else:
        pen.setStyle(Qt.PenStyle.SolidLine)
    return pen


class ResizableMixin:
    """提供選取外框、8 向縮放控制點與頂部旋轉控制點的共用混入類別。"""

    TopLeft = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
    TopRight = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight
    BottomLeft = Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft
    BottomRight = Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight
    Rotate = 0x100
    StartPoint = 0x201
    EndPoint = 0x202
    ControlPoint = 0x203

    def __init__(self):
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)

    def boundingRect(self) -> QRectF:
        r = self.get_local_rect()
        m = HANDLE_SIZE + 14
        top_m = ROTATE_HANDLE_OFFSET + HANDLE_SIZE + 12
        return r.adjusted(-m, -top_m, m, m)

    def get_local_rect(self) -> QRectF:
        if isinstance(self, (QGraphicsRectItem, QGraphicsEllipseItem)):
            return self.rect()
        if isinstance(self, QGraphicsPathItem):
            return self.path().boundingRect()
        if isinstance(self, QGraphicsTextItem):
            return QGraphicsTextItem.boundingRect(self)
        return QRectF(0, 0, 0, 0)

    def _get_handle_rects(self, r: QRectF) -> dict:
        hs = HANDLE_SIZE
        hw = hs / 2.0
        return {
            self.TopLeft: QRectF(r.left() - hw, r.top() - hw, hs, hs),
            self.TopRight: QRectF(r.right() - hw, r.top() - hw, hs, hs),
            self.BottomLeft: QRectF(r.left() - hw, r.bottom() - hw, hs, hs),
            self.BottomRight: QRectF(r.right() - hw, r.bottom() - hw, hs, hs),
            Qt.AlignmentFlag.AlignTop: QRectF(r.center().x() - hw, r.top() - hw, hs, hs),
            Qt.AlignmentFlag.AlignBottom: QRectF(r.center().x() - hw, r.bottom() - hw, hs, hs),
            Qt.AlignmentFlag.AlignLeft: QRectF(r.left() - hw, r.center().y() - hw, hs, hs),
            Qt.AlignmentFlag.AlignRight: QRectF(r.right() - hw, r.center().y() - hw, hs, hs),
            self.Rotate: QRectF(
                r.center().x() - hw,
                r.top() - ROTATE_HANDLE_OFFSET - hw,
                hs,
                hs,
            ),
        }

    def paint_handles(self, painter) -> None:
        if not self.isSelected():
            return

        painter.save()
        rect = self.get_local_rect()

        border_pen = QPen(QColor("#4F46E5"), 1.0, Qt.PenStyle.DashLine)
        border_pen.setCosmetic(True)
        painter.setPen(border_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)

        handles = self._get_handle_rects(rect)
        handle_pen = QPen(QColor("#4F46E5"), 1.3)
        handle_pen.setCosmetic(True)

        rot_rect = handles[self.Rotate]
        painter.setPen(handle_pen)
        painter.drawLine(QPointF(rect.center().x(), rect.top()), rot_rect.center())

        for flag, h_rect in handles.items():
            if flag == self.Rotate:
                rot_pen = QPen(QColor("#059669"), 1.3)
                rot_pen.setCosmetic(True)
                painter.setPen(rot_pen)
                painter.setBrush(QBrush(QColor("#10B981")))
            else:
                painter.setPen(handle_pen)
                painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(h_rect)

        painter.restore()

    def get_handle_at(self, pos: QPointF):
        handles = self._get_handle_rects(self.get_local_rect())
        for flag, rect in handles.items():
            if rect.adjusted(-4, -4, 4, 4).contains(pos):
                return flag
        return None

    def get_cursor(self, flag):
        if flag in (self.TopLeft, self.BottomRight):
            return Qt.CursorShape.SizeFDiagCursor
        if flag in (self.TopRight, self.BottomLeft):
            return Qt.CursorShape.SizeBDiagCursor
        if flag in (Qt.AlignmentFlag.AlignTop, Qt.AlignmentFlag.AlignBottom):
            return Qt.CursorShape.SizeVerCursor
        if flag in (Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignRight):
            return Qt.CursorShape.SizeHorCursor
        if flag in (self.Rotate, self.StartPoint, self.EndPoint, self.ControlPoint):
            return Qt.CursorShape.PointingHandCursor
        return Qt.CursorShape.ArrowCursor

    def _update_hover_cursor(self, pos: QPointF) -> None:
        if self.isSelected():
            handle = self.get_handle_at(pos)
            if handle:
                self.setCursor(self.get_cursor(handle))
            else:
                self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.unsetCursor()


def _strip_selected_state(option: QStyleOptionGraphicsItem) -> QStyleOptionGraphicsItem:
    clean_opt = QStyleOptionGraphicsItem(option)
    clean_opt.state &= ~QStyle.StateFlag.State_Selected
    return clean_opt


class EditableRectItem(QGraphicsRectItem, ResizableMixin):
    """支援線條樣式（實／虛／點線）與獨立填滿色／填滿透明度的矩形標註。"""

    def __init__(self, x: float, y: float, w: float, h: float):
        super().__init__(0, 0, w, h)
        self.setPos(x, y)
        self.line_style: str = "solid"
        self.fill_enabled: bool = False
        self.fill_color: QColor = QColor("#FEF9C3")
        self.fill_opacity: int = 40
        ResizableMixin.__init__(self)

    def boundingRect(self) -> QRectF:
        return ResizableMixin.boundingRect(self)

    def paint(self, painter, option, widget=None):
        painter.save()
        if self.fill_enabled:
            fc = QColor(self.fill_color)
            fc.setAlpha(max(0, min(255, int(self.fill_opacity * 2.55))))
            painter.setBrush(QBrush(fc))
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)

        pen = self.pen()
        if pen.width() > 0:
            styled = apply_line_style(QPen(pen), self.line_style)
            styled.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(styled)
        else:
            painter.setPen(Qt.PenStyle.NoPen)

        painter.drawRect(self.rect())
        painter.restore()
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        self._update_hover_cursor(event.pos())
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change in (
            QGraphicsItem.GraphicsItemChange.ItemPositionChange,
            QGraphicsItem.GraphicsItemChange.ItemRotationChange,
        ):
            self.setTransformOriginPoint(self.rect().center())
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.prepareGeometryChange()
            self.update()
        return super().itemChange(change, value)


class EditableEllipseItem(QGraphicsEllipseItem, ResizableMixin):
    """支援線條樣式（實／虛／點線）與獨立填滿色／填滿透明度的圓形標註。"""

    def __init__(self, x: float, y: float, w: float, h: float):
        super().__init__(0, 0, w, h)
        self.setPos(x, y)
        self.line_style: str = "solid"
        self.fill_enabled: bool = False
        self.fill_color: QColor = QColor("#FEF9C3")
        self.fill_opacity: int = 40
        ResizableMixin.__init__(self)

    def boundingRect(self) -> QRectF:
        return ResizableMixin.boundingRect(self)

    def paint(self, painter, option, widget=None):
        painter.save()
        if self.fill_enabled:
            fc = QColor(self.fill_color)
            fc.setAlpha(max(0, min(255, int(self.fill_opacity * 2.55))))
            painter.setBrush(QBrush(fc))
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)

        pen = self.pen()
        if pen.width() > 0:
            styled = apply_line_style(QPen(pen), self.line_style)
            painter.setPen(styled)
        else:
            painter.setPen(Qt.PenStyle.NoPen)

        painter.drawEllipse(self.rect())
        painter.restore()
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        self._update_hover_cursor(event.pos())
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change in (
            QGraphicsItem.GraphicsItemChange.ItemPositionChange,
            QGraphicsItem.GraphicsItemChange.ItemRotationChange,
        ):
            self.setTransformOriginPoint(self.rect().center())
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.prepareGeometryChange()
            self.update()
        return super().itemChange(change, value)


class EditableTextItem(QGraphicsTextItem, ResizableMixin):
    """支援自訂背景底色、獨立底色透明度、外框與文字對齊的文字方塊。"""

    BOX_PAD_X = 6.0
    BOX_PAD_Y = 4.0

    def __init__(self, text: str, parent=None, is_block: bool = False, block_w: float = 200.0, block_h: float = 90.0):
        super().__init__(text, parent)
        ResizableMixin.__init__(self)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.is_block: bool = is_block
        self.block_width: float = max(40.0, block_w)
        self.block_height: float = max(30.0, block_h)

        self.bg_enabled: bool = is_block
        self.bg_color: QColor = QColor("#FEF9C3")
        self.bg_opacity: int = 85 if is_block else 100  # 0 ~ 100 獨立底色透明度
        self.border_width: int = 1 if is_block else 0
        self.border_color: QColor = QColor("#CBD5E1") if is_block else QColor("#475569")
        self.text_align: str = "left"

        if self.is_block:
            self._sync_block_text_width()

    def _sync_block_text_width(self) -> None:
        if self.is_block:
            self.setTextWidth(max(24.0, self.block_width - self.BOX_PAD_X * 2))

    def set_text_align(self, align: str) -> None:
        self.text_align = align
        opt = self.document().defaultTextOption()
        if align == "center":
            opt.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        elif align == "right":
            opt.setAlignment(Qt.AlignmentFlag.AlignRight)
        else:
            opt.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.document().setDefaultTextOption(opt)
        self.update()

    def is_editing(self) -> bool:
        return bool(self.textInteractionFlags() & Qt.TextInteractionFlag.TextEditable)

    def box_rect(self) -> QRectF:
        if self.is_block:
            doc_h = QGraphicsTextItem.boundingRect(self).height() + self.BOX_PAD_Y * 2
            h = max(self.block_height, doc_h)
            return QRectF(-self.BOX_PAD_X, -self.BOX_PAD_Y, self.block_width, h)
        base = QGraphicsTextItem.boundingRect(self)
        return base.adjusted(-self.BOX_PAD_X, -self.BOX_PAD_Y, self.BOX_PAD_X, self.BOX_PAD_Y)

    def boundingRect(self) -> QRectF:
        r = self.box_rect()
        extra = max(HANDLE_SIZE + 10, self.border_width + 6)
        top_m = ROTATE_HANDLE_OFFSET + HANDLE_SIZE + 10
        return r.adjusted(-extra, -top_m, extra, extra)

    def rect(self) -> QRectF:
        return self.box_rect()

    def get_local_rect(self) -> QRectF:
        return self.box_rect()

    def setRect(self, rect_or_x, y=None, w=None, h=None):
        """區塊文字支援透過拖曳控制點改變區塊寬高並自動重新換行。"""
        if not self.is_block:
            return
        if isinstance(rect_or_x, QRectF):
            new_w, new_h = rect_or_x.width(), rect_or_x.height()
        else:
            new_w, new_h = float(w), float(h)
        self.prepareGeometryChange()
        self.block_width = max(48.0, new_w)
        self.block_height = max(32.0, new_h)
        self._sync_block_text_width()
        self.update()

    def paint(self, painter, option, widget=None):
        if self.bg_enabled or self.border_width > 0:
            painter.save()
            if self.bg_enabled:
                bg = QColor(self.bg_color)
                bg.setAlpha(max(0, min(255, int(self.bg_opacity * 2.55))))
                painter.setBrush(QBrush(bg))
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)

            if self.border_width > 0:
                bc = QColor(self.border_color)
                bc.setAlpha(self.defaultTextColor().alpha())
                bpen = QPen(bc, self.border_width)
                bpen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(bpen)
            else:
                painter.setPen(Qt.PenStyle.NoPen)

            painter.drawRoundedRect(self.box_rect(), 5.0, 5.0)
            painter.restore()

        super().paint(painter, _strip_selected_state(option), widget)
        if not self.is_editing():
            self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        if self.is_editing():
            self.setCursor(Qt.CursorShape.IBeamCursor)
        else:
            self._update_hover_cursor(event.pos())
        super().hoverMoveEvent(event)

    def focusOutEvent(self, event):
        if self.is_editing():
            cursor = self.textCursor()
            cursor.clearSelection()
            self.setTextCursor(cursor)
            self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            self.update()
        super().focusOutEvent(event)

    def itemChange(self, change, value):
        if change in (
            QGraphicsItem.GraphicsItemChange.ItemPositionChange,
            QGraphicsItem.GraphicsItemChange.ItemRotationChange,
        ):
            self.setTransformOriginPoint(self.box_rect().center())
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.prepareGeometryChange()
            self.update()
        return super().itemChange(change, value)


class EditablePathItem(QGraphicsPathItem, ResizableMixin):
    def __init__(self, path, parent=None):
        super().__init__(path, parent)
        ResizableMixin.__init__(self)

    def boundingRect(self) -> QRectF:
        return ResizableMixin.boundingRect(self)

    def get_local_rect(self) -> QRectF:
        return self.path().boundingRect()

    def setRect(self, *args, **kwargs):
        pass

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(max(12.0, self.pen().widthF() + 6.0))
        return stroker.createStroke(self.path())

    def paint(self, painter, option, widget=None):
        super().paint(painter, _strip_selected_state(option), widget)
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        self._update_hover_cursor(event.pos())
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change in (
            QGraphicsItem.GraphicsItemChange.ItemPositionChange,
            QGraphicsItem.GraphicsItemChange.ItemRotationChange,
        ):
            self.setTransformOriginPoint(self.get_local_rect().center())
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.prepareGeometryChange()
            self.update()
        return super().itemChange(change, value)


class EditableConnectorItem(QGraphicsPathItem, ResizableMixin):
    """
    統一的可彎曲線段／箭頭標註物件：
    - 隨時切換：無箭頭（線）↔ 單箭頭 ↔ 雙箭頭
    - 隨時切換箭頭樣式：實心三角 / 開放線條 / 燕尾銳利 / 圓點端點
    - 隨時切換線型：實線 / 虛線 / 點線
    - 選取後拖曳中間橘點即可自由彎曲，箭頭會自動對齊曲線端點切線方向
    """

    def __init__(
        self,
        p1: QPointF,
        p2: QPointF,
        ctrl: QPointF | None = None,
        curved: bool = False,
        arrow_mode: str = "none",
        arrow_style: str = "solid",
        line_style: str = "solid",
        parent=None,
    ):
        super().__init__(parent)
        self.p1 = QPointF(p1)
        self.p2 = QPointF(p2)
        self.curved = curved
        self.arrow_mode = arrow_mode      # "none" | "end" | "both"
        self.arrow_style = arrow_style    # "solid" | "open" | "stealth" | "dot"
        self.line_style = line_style      # "solid" | "dash" | "dot"
        if ctrl is not None:
            self.ctrl = QPointF(ctrl)
        elif curved:
            self.ctrl = self.default_curve_ctrl(p1, p2)
        else:
            self.ctrl = self.midpoint(p1, p2)

        ResizableMixin.__init__(self)
        self.rebuild_path()

    @staticmethod
    def midpoint(p1: QPointF, p2: QPointF) -> QPointF:
        return QPointF((p1.x() + p2.x()) * 0.5, (p1.y() + p2.y()) * 0.5)

    @staticmethod
    def default_curve_ctrl(p1: QPointF, p2: QPointF) -> QPointF:
        mid = EditableConnectorItem.midpoint(p1, p2)
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        return QPointF(mid.x() - dy * 0.22, mid.y() + dx * 0.22)

    def set_geometry_points(self, p1: QPointF, p2: QPointF, ctrl: QPointF, curved: bool) -> None:
        self.prepareGeometryChange()
        self.p1 = QPointF(p1)
        self.p2 = QPointF(p2)
        self.curved = curved
        self.ctrl = QPointF(ctrl) if curved else self.midpoint(p1, p2)
        self.rebuild_path()
        self.update()

    def straighten(self) -> None:
        self.set_geometry_points(self.p1, self.p2, self.midpoint(self.p1, self.p2), False)

    def rebuild_path(self) -> None:
        path = QPainterPath(self.p1)
        if self.curved:
            path.quadTo(self.ctrl, self.p2)
        else:
            path.lineTo(self.p2)
        self.setPath(path)

    def _end_tangent_origin(self) -> QPointF:
        if self.curved and math.hypot(self.p2.x() - self.ctrl.x(), self.p2.y() - self.ctrl.y()) > 1.0:
            return self.ctrl
        return self.p1

    def _start_tangent_origin(self) -> QPointF:
        if self.curved and math.hypot(self.p1.x() - self.ctrl.x(), self.p1.y() - self.ctrl.y()) > 1.0:
            return self.ctrl
        return self.p2

    def get_arrow_geometries(self) -> list[dict]:
        heads = []
        w = self.pen().widthF()
        if self.arrow_mode in ("end", "both"):
            heads.append(compute_arrow_head(self.p2, self._end_tangent_origin(), w, self.arrow_style))
        if self.arrow_mode == "both":
            heads.append(compute_arrow_head(self.p1, self._start_tangent_origin(), w, self.arrow_style))
        return heads

    def get_local_rect(self) -> QRectF:
        r = self.path().boundingRect()
        return r.united(QRectF(self.ctrl, self.ctrl))

    def boundingRect(self) -> QRectF:
        r = self.get_local_rect()
        m = max(HANDLE_SIZE + 22, self.pen().widthF() * 4.5 + 22)
        return r.adjusted(-m, -m, m, m)

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(max(14.0, self.pen().widthF() + 8.0))
        return stroker.createStroke(self.path())

    def _get_handle_rects(self, _r: QRectF) -> dict:
        hs = HANDLE_SIZE
        hw = hs / 2.0
        # 彎曲控制點一律顯示於中點（直線時拖曳它即可直接彎曲！）
        c_pos = self.ctrl if self.curved else self.midpoint(self.p1, self.p2)
        return {
            self.StartPoint: QRectF(self.p1.x() - hw, self.p1.y() - hw, hs, hs),
            self.EndPoint: QRectF(self.p2.x() - hw, self.p2.y() - hw, hs, hs),
            self.ControlPoint: QRectF(c_pos.x() - hw, c_pos.y() - hw, hs, hs),
        }

    def paint_handles(self, painter) -> None:
        if not self.isSelected():
            return
        painter.save()
        if self.curved:
            guide_pen = QPen(QColor("#F59E0B"), 1.0, Qt.PenStyle.DashLine)
            guide_pen.setCosmetic(True)
            painter.setPen(guide_pen)
            painter.drawLine(self.p1, self.ctrl)
            painter.drawLine(self.ctrl, self.p2)

        handles = self._get_handle_rects(self.get_local_rect())
        for flag, h_rect in handles.items():
            if flag == self.ControlPoint:
                cpen = QPen(QColor("#D97706"), 1.4)
                cpen.setCosmetic(True)
                painter.setPen(cpen)
                painter.setBrush(QBrush(QColor("#F59E0B")))
            else:
                epen = QPen(QColor("#4F46E5"), 1.5)
                epen.setCosmetic(True)
                painter.setPen(epen)
                painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(h_rect)
        painter.restore()

    def paint(self, painter, option, widget=None):
        painter.save()
        pen = apply_line_style(QPen(self.pen()), self.line_style)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        # 繪製主線段／曲線
        draw_p1 = self.p1
        draw_p2 = self.p2
        heads = self.get_arrow_geometries()
        if not self.curved and heads:
            if self.arrow_mode in ("end", "both"):
                draw_p2 = heads[0]["shorten"]
            if self.arrow_mode == "both" and len(heads) > 1:
                draw_p1 = heads[1]["shorten"]
            painter.drawLine(draw_p1, draw_p2)
        else:
            painter.drawPath(self.path())

        # 繪製箭頭（不受虛線影響，維持銳利實線）
        solid_pen = QPen(pen.color(), pen.widthF())
        solid_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        solid_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        for head in heads:
            st = head["style"]
            if st == "dot":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(pen.color()))
                r = head["radius"]
                c = head["center"]
                painter.drawEllipse(c, r, r)
            elif st == "open" and len(head["points"]) == 3:
                painter.setPen(solid_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                pts = head["points"]
                painter.drawLine(pts[0], pts[1])
                painter.drawLine(pts[1], pts[2])
            elif len(head["points"]) >= 3:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(pen.color()))
                painter.drawPolygon(QPolygonF(head["points"]))

        painter.restore()
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        self._update_hover_cursor(event.pos())
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change in (
            QGraphicsItem.GraphicsItemChange.ItemPositionChange,
            QGraphicsItem.GraphicsItemChange.ItemRotationChange,
        ):
            self.setTransformOriginPoint(self.get_local_rect().center())
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.prepareGeometryChange()
            self.update()
        return super().itemChange(change, value)


class EditableImageItem(QGraphicsRectItem, ResizableMixin):
    """支援透明 PNG 與高解析 SVG 轉檔的圖片／印章標註物件。"""

    def __init__(self, png_bytes: bytes, x: float, y: float, w: float, h: float):
        super().__init__(0, 0, max(16.0, w), max(16.0, h))
        self.png_bytes: bytes = png_bytes
        self._pixmap = QPixmap()
        self._pixmap.loadFromData(png_bytes, "PNG")
        self.img_opacity: int = 100
        self.setPos(x, y)
        ResizableMixin.__init__(self)

    def aspect_ratio(self) -> float:
        if not self._pixmap.isNull() and self._pixmap.height() > 0:
            return self._pixmap.width() / self._pixmap.height()
        r = self.rect()
        return (r.width() / r.height()) if r.height() > 0 else 1.0

    def boundingRect(self) -> QRectF:
        return ResizableMixin.boundingRect(self)

    def paint(self, painter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setOpacity(max(0.05, min(1.0, self.img_opacity / 100.0)))
        if not self._pixmap.isNull():
            painter.drawPixmap(self.rect().toRect(), self._pixmap)
        painter.restore()
        self.paint_handles(painter)

    def hoverMoveEvent(self, event):
        self._update_hover_cursor(event.pos())
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change in (
            QGraphicsItem.GraphicsItemChange.ItemPositionChange,
            QGraphicsItem.GraphicsItemChange.ItemRotationChange,
        ):
            self.setTransformOriginPoint(self.rect().center())
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self.prepareGeometryChange()
            self.update()
        return super().itemChange(change, value)
