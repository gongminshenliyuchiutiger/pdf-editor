"""主視窗介面：完整標註工具列（含區塊文字／圖片印章／可彎曲箭頭）、真正可拖曳排序縮圖欄與低調置中頁尾。"""

import copy
import os
from PyQt6.QtCore import Qt, QRect, QSize, QUrl, pyqtSignal
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QDesktopServices,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QUndoStack,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from batch_dialogs import BatchPageNumberDialog, BatchStampDialog, BatchWatermarkDialog
from canvas import EditorScene, EditorView
from commands import PropertyChangeCommand
from fa_icons import fa_icon, get_fa_font, get_glyph
from items import EditableImageItem, EditableTextItem
from locales import COPYRIGHT_TEXT, FB_PAGE_NAME, FB_PAGE_URL, STRINGS
from pdf_manager import PDFManager, RENDER_SCALE, THUMBNAIL_SCALE, load_stamp_as_png
from properties_panel import PropertiesPanel

THUMB_PIXMAP_ROLE = Qt.ItemDataRole.UserRole + 1
SUPPORTED_IMAGE_EXTS = (".png", ".svg", ".jpg", ".jpeg")


class ThumbnailDelegate(QStyledItemDelegate):
    """在 ListMode 下自繪圓角卡片縮圖與底部頁碼，同時完整保留原生拖曳排序插入線。"""

    CARD_W = 166
    CARD_H = 196

    def sizeHint(self, option, index) -> QSize:
        return QSize(self.CARD_W, self.CARD_H)

    def paint(self, painter: QPainter, option, index) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        rect = option.rect.adjusted(6, 4, -6, -4)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        # 卡片背景與邊框
        if selected:
            bg, border, bw = QColor("#EEF2FF"), QColor("#6366F1"), 1.6
        elif hovered:
            bg, border, bw = QColor("#F1F5F9"), QColor("#CBD5E1"), 1.0
        else:
            bg, border, bw = QColor("#F8FAFC"), QColor("#E2E8F0"), 1.0

        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, bw))
        painter.drawRoundedRect(rect, 8.0, 8.0)

        # 上方頁面縮圖預覽區
        img_box = rect.adjusted(10, 10, -10, -28)
        pixmap = index.data(THUMB_PIXMAP_ROLE)
        if isinstance(pixmap, QPixmap) and not pixmap.isNull():
            scaled = pixmap.scaled(
                img_box.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            px = img_box.x() + (img_box.width() - scaled.width()) // 2
            py = img_box.y() + (img_box.height() - scaled.height()) // 2
            thumb_rect = QRect(px, py, scaled.width(), scaled.height())
            painter.drawPixmap(thumb_rect, scaled)
            painter.setPen(QPen(QColor("#CBD5E1"), 0.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(thumb_rect)

        # 下方置中頁碼文字
        text_rect = QRect(rect.x(), rect.bottom() - 24, rect.width(), 20)
        painter.setPen(QColor("#3730A3") if selected else QColor("#475569"))
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, index.data(Qt.ItemDataRole.DisplayRole) or "")
        painter.restore()


class DraggableThumbnailList(QListWidget):
    """使用 ListMode + InternalMove + 自訂卡片委派，提供 100% 可靠的拖曳排序體驗。"""

    pagesReordered = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.ViewMode.ListMode)
        self.setItemDelegate(ThumbnailDelegate(self))
        self.setUniformItemSizes(True)
        self.setSpacing(2)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        # 監聽 Qt Model 真實列移動訊號（比覆寫 dropEvent 更準確可靠）
        self.model().rowsMoved.connect(self._on_rows_moved)

    def _on_rows_moved(self, *_args) -> None:
        new_order = [self.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.count())]
        if len(new_order) == self.count() and new_order != list(range(self.count())):
            self.pagesReordered.emit(new_order)


class MainWindow(QMainWindow):
    """PDF 編輯器主視窗。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(STRINGS["window_title"])
        self.resize(1280, 850)
        self.setMinimumSize(960, 640)
        self.setAcceptDrops(True)

        self.undo_stack = QUndoStack(self)
        self.pdf_manager = PDFManager()
        self.scene = EditorScene(self.undo_stack)
        self.view = EditorView(self.scene)

        self.current_page = 0
        self.page_annotations: dict[int, list] = {}
        self.tool_actions: dict[str, QAction] = {}

        self._setup_ui()
        self._connect_signals()
        self.set_tool("select")

    def _setup_ui(self) -> None:
        self._create_toolbar()

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.setCentralWidget(root)

        # 左側頁面縮圖與管理側欄
        sidebar = QWidget()
        sidebar.setObjectName("SidebarContainer")
        sidebar.setMinimumWidth(196)
        sidebar.setMaximumWidth(250)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        sidebar_top = QHBoxLayout()
        sidebar_title = QLabel(STRINGS["panel_pages"])
        sidebar_title.setObjectName("SidebarHeader")
        self.page_counter_label = QLabel("")
        self.page_counter_label.setObjectName("PageCounter")
        sidebar_top.addWidget(sidebar_title)
        sidebar_top.addStretch()
        sidebar_top.addWidget(self.page_counter_label)
        sidebar_layout.addLayout(sidebar_top)

        # 頁面操作微型工具列
        page_ops_bar = QFrame()
        page_ops_bar.setObjectName("PageOpsBar")
        ops_layout = QHBoxLayout(page_ops_bar)
        ops_layout.setContentsMargins(8, 4, 8, 4)
        ops_layout.setSpacing(4)

        def make_page_btn(icon_name: str, tip: str, slot, style: str = "solid", color: str = "#475569", active: str = "#1E293B"):
            btn = QToolButton()
            btn.setObjectName("PageOpBtn")
            btn.setIcon(fa_icon(icon_name, color=color, active_color=active, size=13, style=style))
            btn.setIconSize(QSize(13, 13))
            btn.setToolTip(tip)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(slot)
            ops_layout.addWidget(btn)
            return btn

        make_page_btn("page-add", STRINGS["page_add_blank"], self.add_blank_page)
        make_page_btn("clone", STRINGS["page_duplicate"], self.duplicate_current_page, style="regular")
        make_page_btn("rotate", STRINGS["page_rotate"], self.rotate_current_page)
        ops_layout.addStretch()
        make_page_btn(
            "trash",
            STRINGS["page_delete"],
            self.delete_current_page,
            style="regular",
            color="#94A3B8",
            active="#DC2626",
        )
        sidebar_layout.addWidget(page_ops_bar)

        self.thumbnail_list = DraggableThumbnailList()
        self.thumbnail_list.setToolTip(STRINGS["page_drag_hint"])
        self.thumbnail_list.itemClicked.connect(self.on_thumbnail_clicked)
        self.thumbnail_list.pagesReordered.connect(self.on_pages_reordered)
        self.thumbnail_list.customContextMenuRequested.connect(self._show_thumbnail_menu)
        sidebar_layout.addWidget(self.thumbnail_list, 1)

        # 中央畫布堆疊
        self.workspace_stack = QStackedWidget()
        self.workspace_stack.addWidget(self._create_empty_state())
        self.workspace_stack.addWidget(self.view)
        self.workspace_stack.setCurrentIndex(0)

        # 右側屬性面板容器
        prop_container = QWidget()
        prop_container.setObjectName("SidebarContainer")
        prop_container.setMinimumWidth(256)
        prop_container.setMaximumWidth(340)
        prop_layout = QVBoxLayout(prop_container)
        prop_layout.setContentsMargins(0, 0, 0, 0)
        prop_layout.setSpacing(0)

        prop_header = QLabel(STRINGS["panel_properties"])
        prop_header.setObjectName("SidebarHeader")
        prop_layout.addWidget(prop_header)

        prop_scroll = QScrollArea()
        prop_scroll.setWidgetResizable(True)
        prop_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.properties_panel = PropertiesPanel()
        prop_scroll.setWidget(self.properties_panel)
        prop_layout.addWidget(prop_scroll, 1)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(sidebar)
        splitter.addWidget(self.workspace_stack)
        splitter.addWidget(prop_container)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([204, 796, 280])
        splitter.setHandleWidth(1)
        root_layout.addWidget(splitter, 1)

        # 細緻操作狀態提示列
        status_strip = QFrame()
        status_strip.setObjectName("StatusStrip")
        status_layout = QHBoxLayout(status_strip)
        status_layout.setContentsMargins(14, 4, 14, 4)
        self.status_hint_label = QLabel(STRINGS["status_ready"])
        self.status_hint_label.setObjectName("StatusHint")
        status_layout.addWidget(self.status_hint_label)
        status_layout.addStretch()
        root_layout.addWidget(status_strip)

        # 最底部置中頁尾
        root_layout.addWidget(self._create_footer())

        self.properties_panel.set_properties(self.scene.get_defaults())
        self.properties_panel.clear_properties()

    def _create_empty_state(self) -> QWidget:
        page = QWidget()
        page.setObjectName("EmptyStatePage")
        outer = QVBoxLayout(page)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setObjectName("EmptyCard")
        card.setFixedSize(380, 250)
        card_layout = QVBoxLayout(card)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.setSpacing(10)
        card_layout.setContentsMargins(28, 28, 28, 28)

        icon_label = QLabel(get_glyph("file-pdf", style="regular"))
        icon_label.setObjectName("EmptyIcon")
        icon_label.setFont(get_fa_font(style="regular", pixel_size=36))
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel(STRINGS["empty_title"])
        title.setObjectName("EmptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel(STRINGS["empty_subtitle"])
        subtitle.setObjectName("EmptySubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        open_btn = QPushButton(STRINGS["empty_button"])
        open_btn.setObjectName("EmptyOpenBtn")
        open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_btn.clicked.connect(self.open_pdf)

        blank_btn = QPushButton(STRINGS["empty_blank_button"])
        blank_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        blank_btn.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #334155; border: 1px solid #CBD5E1; border-radius: 7px; padding: 9px 16px; font-weight: 600; }"
            "QPushButton:hover { background-color: #F8FAFC; border-color: #94A3B8; }"
        )
        blank_btn.clicked.connect(self.add_blank_page)

        btn_row.addWidget(open_btn)
        btn_row.addWidget(blank_btn)

        card_layout.addWidget(icon_label)
        card_layout.addWidget(title)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(8)
        card_layout.addLayout(btn_row)

        outer.addWidget(card)
        return page

    def _create_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("FooterBar")
        layout = QVBoxLayout(footer)
        layout.setContentsMargins(12, 6, 12, 8)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        fb_btn = QPushButton(f" {FB_PAGE_NAME}")
        fb_btn.setObjectName("FbLinkBtn")
        fb_btn.setIcon(
            fa_icon(
                "facebook",
                color="#94A3B8",
                active_color="#64748B",
                size=12,
                style="brands",
            )
        )
        fb_btn.setIconSize(QSize(12, 12))
        fb_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        fb_btn.setToolTip(STRINGS["tip_fb"])
        fb_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(FB_PAGE_URL)))
        layout.addWidget(fb_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        copyright_label = QLabel(COPYRIGHT_TEXT)
        copyright_label.setObjectName("CopyrightLabel")
        copyright_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(copyright_label, alignment=Qt.AlignmentFlag.AlignCenter)
        return footer

    def _create_toolbar(self) -> None:
        toolbar = QToolBar("主工具列")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(15, 15))
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

        def add_action(
            label: str,
            icon_name: str,
            slot,
            *,
            style: str = "solid",
            checkable: bool = False,
            shortcut: str | None = None,
            tooltip: str = "",
            color: str = "#475569",
            active_color: str = "#3730A3",
            text_beside: bool = False,
        ) -> QAction:
            action = QAction(
                fa_icon(icon_name, color=color, active_color=active_color, size=15, style=style),
                label,
                self,
            )
            action.setCheckable(checkable)
            if shortcut:
                action.setShortcut(QKeySequence(shortcut))
            if tooltip:
                action.setToolTip(tooltip)
            action.triggered.connect(slot)
            toolbar.addAction(action)
            if text_beside:
                btn = toolbar.widgetForAction(action)
                if btn:
                    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            return action

        # 檔案區
        add_action(
            STRINGS["open_file"],
            "folder-open",
            self.open_pdf,
            style="regular",
            shortcut="Ctrl+O",
            tooltip=STRINGS["tip_open"],
            text_beside=True,
        )
        add_action(
            STRINGS["export_pdf"],
            "file-export",
            self.export_pdf,
            shortcut="Ctrl+S",
            tooltip=STRINGS["tip_export"],
            text_beside=True,
        )

        toolbar.addSeparator()

        # 復原與重做
        undo_action = self.undo_stack.createUndoAction(self, STRINGS["undo"])
        undo_action.setIcon(fa_icon("undo", size=15))
        undo_action.setShortcut(QKeySequence("Ctrl+Z"))
        undo_action.setToolTip(STRINGS["tip_undo"])
        toolbar.addAction(undo_action)

        redo_action = self.undo_stack.createRedoAction(self, STRINGS["redo"])
        redo_action.setIcon(fa_icon("redo", size=15))
        redo_action.setShortcut(QKeySequence("Ctrl+Y"))
        redo_action.setToolTip(STRINGS["tip_redo"])
        toolbar.addAction(redo_action)

        toolbar.addSeparator()

        # 剪貼簿
        add_action(STRINGS["copy"], "copy", self.scene.copy_selected_items, style="regular", shortcut="Ctrl+C", tooltip=STRINGS["tip_copy"])
        add_action(STRINGS["paste"], "paste", self.scene.paste_items, shortcut="Ctrl+V", tooltip=STRINGS["tip_paste"])

        toolbar.addSeparator()

        # 標註工具組（含直線、箭頭、曲線、文字、區塊文字、形狀）
        tool_defs = [
            ("select", STRINGS["tool_select"], "select", "solid", STRINGS["tip_select"]),
            ("hand", STRINGS["tool_hand"], "hand", "regular", STRINGS["tip_hand"]),
            ("pen", STRINGS["tool_pen"], "pen", "solid", STRINGS["tip_pen"]),
            ("highlight", STRINGS["tool_highlight"], "highlighter", "solid", STRINGS["tip_highlight"]),
            ("line", STRINGS["tool_line"], "line", "solid", STRINGS["tip_line"]),
            ("arrow", STRINGS["tool_arrow"], "arrow", "solid", STRINGS["tip_arrow"]),
            ("curve", STRINGS["tool_curve"], "curve", "solid", STRINGS["tip_curve"]),
            ("text", STRINGS["tool_text"], "font", "solid", STRINGS["tip_text"]),
            ("text_block", STRINGS["tool_text_block"], "note", "regular", STRINGS["tip_text_block"]),
            ("rect", STRINGS["tool_rect"], "square", "regular", STRINGS["tip_rect"]),
            ("circle", STRINGS["tool_circle"], "circle", "regular", STRINGS["tip_circle"]),
        ]
        for key, label, icon_name, style, tip in tool_defs:
            act = add_action(
                label,
                icon_name,
                lambda _checked=False, k=key: self.set_tool(k),
                style=style,
                checkable=True,
                tooltip=tip,
            )
            self.tool_actions[key] = act

        # 圖片／印章插入按鈕（點擊立即選檔插入 PNG / SVG / JPG）
        add_action(
            STRINGS["tool_stamp"],
            "image",
            self.insert_image_stamp_dialog,
            style="regular",
            tooltip=STRINGS["tip_stamp"],
        )

        # 批次工具下拉選單（批次圖片印章／批次頁碼／批次浮水印）
        batch_btn = QToolButton(self)
        batch_btn.setText(STRINGS["batch_menu"])
        batch_btn.setIcon(fa_icon("clone", color="#475569", active_color="#3730A3", size=14, style="regular"))
        batch_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        batch_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        batch_btn.setToolTip(STRINGS["tip_batch"])
        batch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        batch_menu = QMenu(batch_btn)
        batch_menu.addAction(STRINGS["batch_stamp"], self.open_batch_stamp)
        batch_menu.addAction(STRINGS["batch_page_num"], self.open_batch_page_numbers)
        batch_menu.addAction(STRINGS["batch_watermark"], self.open_batch_watermark)
        batch_btn.setMenu(batch_menu)
        toolbar.addWidget(batch_btn)

        toolbar.addSeparator()

        # 物件變換與刪除
        add_action(STRINGS["rotate"], "redo", lambda: self.scene.rotate_selected_items(90), tooltip=STRINGS["tip_rotate"])
        add_action(STRINGS["flip_h"], "flip-h", lambda: self.scene.flip_selected_items("H"), tooltip=STRINGS["tip_flip_h"])
        add_action(STRINGS["flip_v"], "flip-v", lambda: self.scene.flip_selected_items("V"), tooltip=STRINGS["tip_flip_v"])
        add_action(
            STRINGS["delete"],
            "trash",
            self.scene.delete_selected_items,
            style="regular",
            shortcut="Delete",
            tooltip=STRINGS["tip_delete"],
            color="#94A3B8",
            active_color="#DC2626",
        )

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)

        # 檢視縮放
        add_action(STRINGS["zoom_out"], "zoom-out", self.view.zoom_out, tooltip=STRINGS["tip_zoom_out"])
        self.zoom_btn = QPushButton("100%")
        self.zoom_btn.setObjectName("ZoomResetBtn")
        self.zoom_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.zoom_btn.setToolTip(STRINGS["tip_zoom_fit"])
        self.zoom_btn.clicked.connect(self.view.fit_page)
        toolbar.addWidget(self.zoom_btn)
        add_action(STRINGS["zoom_in"], "zoom-in", self.view.zoom_in, tooltip=STRINGS["tip_zoom_in"])

    def _connect_signals(self) -> None:
        self.scene.selectionChanged.connect(self.on_selection_changed)
        self.scene.itemMoved.connect(self.on_selection_changed)
        self.scene.toolChanged.connect(self.set_tool)
        self.properties_panel.propertyChanged.connect(self.on_property_changed)
        self.properties_panel.straightenRequested.connect(self.scene.straighten_selected_connectors)
        self.view.zoomChanged.connect(self._on_zoom_changed)

    def _on_zoom_changed(self, zoom: float) -> None:
        self.zoom_btn.setText(f"{int(round(zoom * 100))}%")

    def on_selection_changed(self) -> None:
        try:
            items = [i for i in self.scene.selectedItems() if i is not None and i != self.scene.page_item]
            if items:
                props = self.scene.get_item_properties(items[0])
                if props:
                    self.properties_panel.set_properties(props, selection_count=len(items))
                    return
            self.properties_panel.set_properties(self.scene.get_defaults(), selection_count=0)
            self.properties_panel.clear_properties()
        except RuntimeError:
            self.properties_panel.clear_properties()

    def on_property_changed(self, props: dict) -> None:
        try:
            items = [i for i in self.scene.selectedItems() if i is not None and i != self.scene.page_item]
            if items:
                for item in items:
                    old_props = self.scene.get_item_properties(item)
                    self.undo_stack.push(PropertyChangeCommand(self.scene, item, old_props, props))
            else:
                self.scene.update_defaults(props)
        except RuntimeError:
            pass

    # --- 圖片／印章插入 ---
    def insert_image_stamp_dialog(self) -> None:
        if not self.pdf_manager.is_loaded():
            QMessageBox.information(self, STRINGS["window_title"], STRINGS["error_no_pdf"])
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            STRINGS["open_stamp_dialog"],
            "",
            "圖片與向量印章 (*.png *.svg *.jpg *.jpeg)",
        )
        if path:
            self._insert_image_stamp_path(path)

    def _insert_image_stamp_path(self, path: str) -> None:
        loaded = load_stamp_as_png(path)
        if not loaded:
            QMessageBox.critical(self, STRINGS["error_title"], STRINGS["error_load_stamp"])
            return
        png_bytes, w, h = loaded
        self.scene.add_image_stamp(png_bytes, w, h)

    # --- 批次工具（批次圖片印章／批次頁碼／批次浮水印） ---
    def _calc_anchor_pos(
        self,
        page_w: float,
        page_h: float,
        item_w: float,
        item_h: float,
        pos_key: str,
        mx: float,
        my: float,
    ) -> tuple[float, float]:
        if "left" in pos_key:
            x = mx
        elif "right" in pos_key:
            x = page_w - item_w - mx
        else:
            x = (page_w - item_w) / 2.0

        if "top" in pos_key:
            y = my
        elif "bottom" in pos_key:
            y = page_h - item_h - my
        else:
            y = (page_h - item_h) / 2.0
        return x, y

    def apply_batch_stamp(self, cfg: dict) -> int:
        """將批次圖片／印章設定套用至指定多頁，回傳套用頁數。"""
        self.save_current_annotations()
        png_bytes, src_w, src_h = cfg["stamp"]
        w = float(cfg["width"])
        h = max(16.0, w * (src_h / max(1, src_w)))
        count = 0

        for page_idx in cfg["pages"]:
            pw, ph = self.pdf_manager.get_page_scene_size(page_idx)
            x, y = self._calc_anchor_pos(
                pw, ph, w, h, cfg["position"], float(cfg["margin_x"]), float(cfg["margin_y"])
            )
            item = EditableImageItem(png_bytes, x, y, w, h)
            item.img_opacity = int(cfg["opacity"])
            item.setTransformOriginPoint(item.rect().center())
            item.setRotation(float(cfg["rotation"]))
            data = self.scene._serialize_item(item)
            if data:
                self.page_annotations.setdefault(page_idx, []).append(data)
                count += 1

        self.load_page(self.current_page)
        return count

    def open_batch_stamp(self) -> None:
        if not self.pdf_manager.is_loaded():
            QMessageBox.information(self, STRINGS["window_title"], STRINGS["error_no_pdf"])
            return
        dlg = BatchStampDialog(self.pdf_manager.get_page_count(), self)
        if dlg.exec():
            count = self.apply_batch_stamp(dlg.get_config())
            self.status_hint_label.setText(f"已於 {count} 個頁面批次加入圖片／印章")

    def apply_batch_page_numbers(self, cfg: dict) -> int:
        """將批次頁碼套用至指定多頁，回傳套用頁數。"""
        from PyQt6.QtGui import QFont

        self.save_current_annotations()
        pages = cfg["pages"]
        total_display = cfg["start_num"] + len(pages) - 1
        color = QColor(cfg["color"])
        color.setAlpha(max(25, min(255, int(cfg["opacity"] * 2.55))))
        font = QFont("Microsoft JhengHei", int(cfg["font_size"]))
        count = 0

        for seq_idx, page_idx in enumerate(pages):
            pw, ph = self.pdf_manager.get_page_scene_size(page_idx)
            label_text = cfg["format"].format(n=cfg["start_num"] + seq_idx, total=total_display)
            item = EditableTextItem(label_text, is_block=False)
            item.setFont(font)
            item.setDefaultTextColor(color)
            br = item.box_rect()
            x, y = self._calc_anchor_pos(
                pw, ph, br.width(), br.height(), cfg["position"], float(cfg["margin"]), float(cfg["margin"])
            )
            item.setPos(x, y)
            data = self.scene._serialize_item(item)
            if data:
                self.page_annotations.setdefault(page_idx, []).append(data)
                count += 1

        self.load_page(self.current_page)
        return count

    def open_batch_page_numbers(self) -> None:
        if not self.pdf_manager.is_loaded():
            QMessageBox.information(self, STRINGS["window_title"], STRINGS["error_no_pdf"])
            return
        dlg = BatchPageNumberDialog(self.pdf_manager.get_page_count(), self)
        if dlg.exec():
            count = self.apply_batch_page_numbers(dlg.get_config())
            self.status_hint_label.setText(f"已於 {count} 個頁面批次加入頁碼")

    def apply_batch_watermark(self, cfg: dict) -> int:
        """將文字或圖片浮水印（單一置中／滿版平鋪）套用至指定多頁。"""
        from PyQt6.QtGui import QFont

        self.save_current_annotations()
        count = 0

        for page_idx in cfg["pages"]:
            pw, ph = self.pdf_manager.get_page_scene_size(page_idx)
            # 決定浮水印放置座標清單（單一置中或交錯平鋪網格）
            centers = (
                [(pw * 0.5, ph * 0.5)]
                if cfg["layout"] == "single"
                else [
                    (pw * cx, ph * cy)
                    for cy in (0.18, 0.50, 0.82)
                    for cx in (0.24, 0.76)
                ]
            )

            for cx, cy in centers:
                if cfg["kind"] == "text":
                    color = QColor(cfg["color"])
                    color.setAlpha(max(15, min(255, int(cfg["opacity"] * 2.55))))
                    item = EditableTextItem(cfg["text"], is_block=False)
                    item.setFont(QFont("Microsoft JhengHei", int(cfg["font_size"])))
                    item.setDefaultTextColor(color)
                    br = item.box_rect()
                    item.setPos(cx - br.width() / 2.0, cy - br.height() / 2.0)
                    item.setTransformOriginPoint(br.center())
                    item.setRotation(float(cfg["rotation"]))
                    item.setZValue(-10)
                else:
                    png_bytes, src_w, src_h = cfg["stamp"]
                    w = float(cfg["img_width"])
                    h = max(16.0, w * (src_h / max(1, src_w)))
                    item = EditableImageItem(png_bytes, cx - w / 2.0, cy - h / 2.0, w, h)
                    item.img_opacity = int(cfg["opacity"])
                    item.setTransformOriginPoint(item.rect().center())
                    item.setRotation(float(cfg["rotation"]))
                    item.setZValue(-10)

                data = self.scene._serialize_item(item)
                if data:
                    self.page_annotations.setdefault(page_idx, []).append(data)
            count += 1

        self.load_page(self.current_page)
        return count

    def open_batch_watermark(self) -> None:
        if not self.pdf_manager.is_loaded():
            QMessageBox.information(self, STRINGS["window_title"], STRINGS["error_no_pdf"])
            return
        dlg = BatchWatermarkDialog(self.pdf_manager.get_page_count(), self)
        if dlg.exec():
            count = self.apply_batch_watermark(dlg.get_config())
            self.status_hint_label.setText(f"已於 {count} 個頁面批次加入浮水印")

    # --- 頁面管理功能（拖曳排序／新增空白頁／複製／旋轉／刪除） ---
    def _clone_annotations_list(self, items: list) -> list:
        cloned = []
        for d in items:
            nd = {}
            for k, v in d.items():
                if hasattr(v, "__class__") and v.__class__.__name__ in ("QColor", "QPainterPath", "QTransform"):
                    nd[k] = v.__class__(v)
                elif isinstance(v, bytes):
                    nd[k] = bytes(v)
                else:
                    nd[k] = copy.deepcopy(v)
            cloned.append(nd)
        return cloned

    def on_pages_reordered(self, new_order: list[int]) -> None:
        if not self.pdf_manager.is_loaded():
            return
        self.save_current_annotations()
        old_current = self.current_page
        if self.pdf_manager.reorder_pages(new_order):
            new_annots = {}
            for new_idx, old_idx in enumerate(new_order):
                if old_idx in self.page_annotations:
                    new_annots[new_idx] = self.page_annotations[old_idx]
            self.page_annotations = new_annots
            target_page = new_order.index(old_current) if old_current in new_order else 0
            self.populate_thumbnails()
            self.load_page(target_page)

    def add_blank_page(self, after_index: int | None = None) -> None:
        if not self.pdf_manager.is_loaded():
            self.pdf_manager.create_blank_pdf()
            self.current_page = 0
            self.page_annotations = {}
            self.populate_thumbnails()
            self.load_page(0)
            self.workspace_stack.setCurrentIndex(1)
            self.view.fit_page()
            self.setWindowTitle(STRINGS["window_title"])
            return

        self.save_current_annotations()
        ref = self.current_page if after_index is None or isinstance(after_index, bool) else after_index
        new_idx = self.pdf_manager.insert_blank_page(ref)
        shifted = {}
        for k, v in self.page_annotations.items():
            shifted[k + 1 if k >= new_idx else k] = v
        shifted[new_idx] = []
        self.page_annotations = shifted
        self.populate_thumbnails()
        self.load_page(new_idx)

    def duplicate_current_page(self, target_index: int | None = None) -> None:
        if not self.pdf_manager.is_loaded():
            return
        self.save_current_annotations()
        idx = self.current_page if target_index is None or isinstance(target_index, bool) else target_index
        new_idx = self.pdf_manager.duplicate_page(idx)
        if new_idx < 0:
            return
        src_annots = self._clone_annotations_list(self.page_annotations.get(idx, []))
        shifted = {}
        for k, v in self.page_annotations.items():
            shifted[k + 1 if k >= new_idx else k] = v
        shifted[new_idx] = src_annots
        self.page_annotations = shifted
        self.populate_thumbnails()
        self.load_page(new_idx)

    def rotate_current_page(self, target_index: int | None = None) -> None:
        if not self.pdf_manager.is_loaded():
            return
        self.save_current_annotations()
        idx = self.current_page if target_index is None or isinstance(target_index, bool) else target_index
        if self.pdf_manager.rotate_page(idx, 90):
            self.populate_thumbnails()
            self.load_page(idx)

    def delete_current_page(self, target_index: int | None = None) -> None:
        if not self.pdf_manager.is_loaded():
            return
        if self.pdf_manager.get_page_count() <= 1:
            QMessageBox.information(self, STRINGS["window_title"], STRINGS["page_delete_last_warn"])
            return

        self.save_current_annotations()
        idx = self.current_page if target_index is None or isinstance(target_index, bool) else target_index
        if self.pdf_manager.delete_page(idx):
            shifted = {}
            for k, v in self.page_annotations.items():
                if k < idx:
                    shifted[k] = v
                elif k > idx:
                    shifted[k - 1] = v
            self.page_annotations = shifted
            next_idx = min(idx, self.pdf_manager.get_page_count() - 1)
            self.populate_thumbnails()
            self.load_page(next_idx)

    def _move_page_by(self, idx: int, delta: int) -> None:
        total = self.pdf_manager.get_page_count()
        target = idx + delta
        if target < 0 or target >= total:
            return
        order = list(range(total))
        order[idx], order[target] = order[target], order[idx]
        self.on_pages_reordered(order)

    def _show_thumbnail_menu(self, pos) -> None:
        item = self.thumbnail_list.itemAt(pos)
        if not item:
            return
        idx = item.data(Qt.ItemDataRole.UserRole)
        total = self.pdf_manager.get_page_count()

        menu = QMenu(self)
        menu.addAction(STRINGS["page_add_blank"], lambda: self.add_blank_page(idx))
        menu.addAction(STRINGS["page_duplicate"], lambda: self.duplicate_current_page(idx))
        menu.addAction(STRINGS["page_rotate"], lambda: self.rotate_current_page(idx))
        menu.addSeparator()
        act_up = menu.addAction(STRINGS["page_move_up"], lambda: self._move_page_by(idx, -1))
        act_up.setEnabled(idx > 0)
        act_down = menu.addAction(STRINGS["page_move_down"], lambda: self._move_page_by(idx, 1))
        act_down.setEnabled(idx + 1 < total)
        menu.addSeparator()
        act_del = menu.addAction(STRINGS["page_delete"], lambda: self.delete_current_page(idx))
        act_del.setEnabled(total > 1)
        menu.exec(self.thumbnail_list.mapToGlobal(pos))

    # --- PDF 開啟與匯出 ---
    def _open_pdf_path(self, path: str) -> None:
        if self.pdf_manager.load_pdf(path):
            self.current_page = 0
            self.page_annotations = {}
            self.undo_stack.clear()
            self.populate_thumbnails()
            self.load_page(0)
            self.workspace_stack.setCurrentIndex(1)
            self.view.fit_page()
            file_name = os.path.basename(path)
            self.setWindowTitle(f"{STRINGS['window_title']} — {file_name}")
        else:
            QMessageBox.critical(self, STRINGS["error_title"], STRINGS["error_load"])

    def open_pdf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            STRINGS["open_file_dialog"],
            "",
            "PDF 檔案 (*.pdf)",
        )
        if path:
            self._open_pdf_path(path)

    def populate_thumbnails(self) -> None:
        self.thumbnail_list.blockSignals(True)
        self.thumbnail_list.clear()
        total = self.pdf_manager.get_page_count()
        for i in range(total):
            img = self.pdf_manager.render_page(i, scale=THUMBNAIL_SCALE)
            if img:
                item = QListWidgetItem(STRINGS["page_label"].format(n=i + 1))
                item.setData(Qt.ItemDataRole.UserRole, i)
                item.setData(THUMB_PIXMAP_ROLE, QPixmap.fromImage(img))
                self.thumbnail_list.addItem(item)
        self.thumbnail_list.blockSignals(False)
        self._update_page_counter()

    def _update_page_counter(self) -> None:
        total = self.pdf_manager.get_page_count()
        if total > 0:
            self.page_counter_label.setText(
                STRINGS["page_counter"].format(current=self.current_page + 1, total=total)
            )
            if 0 <= self.current_page < self.thumbnail_list.count():
                self.thumbnail_list.setCurrentRow(self.current_page)
        else:
            self.page_counter_label.setText("")

    def save_current_annotations(self) -> None:
        if self.pdf_manager.is_loaded():
            self.scene.finish_text_editing()
            self.page_annotations[self.current_page] = self.scene.get_annotations()

    def on_thumbnail_clicked(self, item: QListWidgetItem) -> None:
        page_num = item.data(Qt.ItemDataRole.UserRole)
        if page_num == self.current_page:
            return
        self.save_current_annotations()
        self.load_page(page_num)

    def load_page(self, page_num: int) -> None:
        total = self.pdf_manager.get_page_count()
        if page_num < 0 or page_num >= total:
            return
        self.current_page = page_num
        img = self.pdf_manager.render_page(page_num, scale=RENDER_SCALE)
        if img:
            self.scene.set_page_image(img)
            if page_num in self.page_annotations:
                self.scene.load_annotations(self.page_annotations[page_num])
        self.undo_stack.clear()
        self._update_page_counter()
        self.on_selection_changed()

    def export_pdf(self) -> None:
        if not self.pdf_manager.is_loaded():
            QMessageBox.information(self, STRINGS["window_title"], STRINGS["error_no_pdf"])
            return

        self.save_current_annotations()
        default_dir = "document_edited.pdf"
        if self.pdf_manager.path:
            base, _ = os.path.splitext(self.pdf_manager.path)
            default_dir = f"{base}_edited.pdf"

        filename, _ = QFileDialog.getSaveFileName(
            self,
            STRINGS["save_file"],
            default_dir,
            "PDF 檔案 (*.pdf)",
        )
        if filename:
            if not filename.lower().endswith(".pdf"):
                filename += ".pdf"
            if self.pdf_manager.save_pdf(filename, self.page_annotations):
                QMessageBox.information(self, STRINGS["success_title"], STRINGS["success_export"])
            else:
                QMessageBox.critical(self, STRINGS["error_title"], STRINGS["error_export"])

    def set_tool(self, tool_name: str) -> None:
        self.scene.set_tool(tool_name, emit_signal=False)

        cursor_map = {
            "pen": (self.view.DragMode.NoDrag, Qt.CursorShape.CrossCursor, STRINGS["status_pen"]),
            "highlight": (self.view.DragMode.NoDrag, Qt.CursorShape.CrossCursor, STRINGS["status_highlight"]),
            "line": (self.view.DragMode.NoDrag, Qt.CursorShape.CrossCursor, STRINGS["status_line"]),
            "arrow": (self.view.DragMode.NoDrag, Qt.CursorShape.CrossCursor, STRINGS["status_arrow"]),
            "curve": (self.view.DragMode.NoDrag, Qt.CursorShape.CrossCursor, STRINGS["status_curve"]),
            "rect": (self.view.DragMode.NoDrag, Qt.CursorShape.CrossCursor, STRINGS["status_rect"]),
            "circle": (self.view.DragMode.NoDrag, Qt.CursorShape.CrossCursor, STRINGS["status_circle"]),
            "text": (self.view.DragMode.NoDrag, Qt.CursorShape.IBeamCursor, STRINGS["status_text"]),
            "text_block": (self.view.DragMode.NoDrag, Qt.CursorShape.CrossCursor, STRINGS["status_text_block"]),
            "hand": (self.view.DragMode.ScrollHandDrag, Qt.CursorShape.OpenHandCursor, STRINGS["status_hand"]),
            "select": (self.view.DragMode.NoDrag, Qt.CursorShape.ArrowCursor, STRINGS["status_select"]),
        }
        drag_mode, cursor, hint = cursor_map.get(tool_name, cursor_map["select"])
        self.view.setDragMode(drag_mode)
        self.view.setCursor(cursor)
        self.status_hint_label.setText(hint)

        for key, action in self.tool_actions.items():
            action.setChecked(key == tool_name)

    def keyPressEvent(self, event):
        if self.scene.has_active_text_editor():
            if event.key() == Qt.Key.Key_Escape:
                self.scene.finish_text_editing()
                return
            super().keyPressEvent(event)
            return

        key = event.key()
        mods = event.modifiers()

        if key == Qt.Key.Key_Escape:
            self.set_tool("select")
            return
        if mods == Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_0:
            self.view.fit_page()
            return
        if key == Qt.Key.Key_PageUp and self.current_page > 0:
            self.save_current_annotations()
            self.load_page(self.current_page - 1)
            return
        if key == Qt.Key.Key_PageDown and self.current_page + 1 < self.pdf_manager.get_page_count():
            self.save_current_annotations()
            self.load_page(self.current_page + 1)
            return

        step = 10.0 if (mods & Qt.KeyboardModifier.ShiftModifier) else 1.0
        if key == Qt.Key.Key_Left:
            self.scene.nudge_selected_items(-step, 0)
            return
        if key == Qt.Key.Key_Right:
            self.scene.nudge_selected_items(step, 0)
            return
        if key == Qt.Key.Key_Up:
            self.scene.nudge_selected_items(0, -step)
            return
        if key == Qt.Key.Key_Down:
            self.scene.nudge_selected_items(0, step)
            return

        if mods == Qt.KeyboardModifier.NoModifier:
            if key == Qt.Key.Key_I:
                self.insert_image_stamp_dialog()
                return
            shortcut_tools = {
                Qt.Key.Key_V: "select",
                Qt.Key.Key_H: "hand",
                Qt.Key.Key_P: "pen",
                Qt.Key.Key_L: "line",
                Qt.Key.Key_A: "arrow",
                Qt.Key.Key_C: "curve",
                Qt.Key.Key_T: "text",
                Qt.Key.Key_B: "text_block",
                Qt.Key.Key_R: "rect",
                Qt.Key.Key_O: "circle",
            }
            if key in shortcut_tools:
                self.set_tool(shortcut_tools[key])
                return

        super().keyPressEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls:
                low = urls[0].toLocalFile().lower()
                if low.endswith(".pdf") or (self.pdf_manager.is_loaded() and low.endswith(SUPPORTED_IMAGE_EXTS)):
                    event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            low = file_path.lower()
            if low.endswith(".pdf"):
                self._open_pdf_path(file_path)
            elif self.pdf_manager.is_loaded() and low.endswith(SUPPORTED_IMAGE_EXTS):
                self._insert_image_stamp_path(file_path)

    def closeEvent(self, event):
        self.pdf_manager.close()
        super().closeEvent(event)
