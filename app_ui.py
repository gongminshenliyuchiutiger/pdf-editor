from PyQt6.QtWidgets import (QSizePolicy, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QToolBar, QFileDialog, QListWidget, QListWidgetItem, 
                             QSplitter, QMessageBox, QLabel, QDockWidget)
from PyQt6.QtGui import QIcon, QAction, QPixmap, QUndoStack
from PyQt6.QtCore import Qt, QSize
from locales import STRINGS, COPYRIGHT_TEXT
from pdf_manager import PDFManager
from canvas import EditorScene, EditorView
from properties_panel import PropertiesPanel
from items import EditableTextItem
from styles import PREMIUM_LIGHT_THEME
from commands import PropertyChangeCommand
import os
import qtawesome as qta

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(STRINGS["window_title"])
        self.resize(1200, 800)
        self.setAcceptDrops(True) # Enable Drag and Drop
        
        self.undo_stack = QUndoStack(self)
        
        self.pdf_manager = PDFManager()
        self.scene = EditorScene(self.undo_stack) # Pass stack to scene
        self.view = EditorView(self.scene)
        
        # State
        self.current_page = 0
        self.page_annotations = {} # {page_num: [data]}
        
        self.setup_ui()
        
    def setup_ui(self):
        # Main Central Widget (holds splitter)
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        
        # We need a layout for the central widget to hold the splitter
        central_layout = QHBoxLayout(main_widget) # Keep QHBoxLayout for splitter
        central_layout.setContentsMargins(0, 0, 0, 0)
        
        # Sidebar (Thumbnails)
        self.thumbnail_list = QListWidget()
        self.thumbnail_list.setIconSize(QSize(150, 200))
        self.thumbnail_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.thumbnail_list.setMovement(QListWidget.Movement.Static)
        self.thumbnail_list.setFixedWidth(240) # Slightly wider for better spacing
        self.thumbnail_list.setSpacing(5)
        self.thumbnail_list.itemClicked.connect(self.on_thumbnail_clicked)
        
        # Splitter for resizable sidebar
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.thumbnail_list)
        splitter.addWidget(self.view)
        splitter.setStretchFactor(1, 1)
        splitter.setHandleWidth(2)
        
        central_layout.addWidget(splitter)
        
        # Properties Deck
        self.properties_dock = QDockWidget("Properties", self)
        self.properties_dock.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea | Qt.DockWidgetArea.LeftDockWidgetArea)
        self.properties_panel = PropertiesPanel()
        self.properties_dock.setWidget(self.properties_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.properties_dock)
        
        # Connect Properties
        self.scene.selectionChanged.connect(self.on_selection_changed)
        self.scene.itemMoved.connect(self.on_selection_changed) # Update panel on move
        self.properties_panel.propertyChanged.connect(self.on_property_changed)

        # Initial Sync
        defaults = self.scene.get_defaults()
        self.properties_panel.set_properties(defaults)
        self.properties_panel.clear_properties() # Hide geometry, keep settings
        
        # Toolbar
        self.create_toolbar()
        
        # Status Bar
        # self.statusBar().showMessage(COPYRIGHT_TEXT) # Removed temporary message
        
        # Add Permanent Copyright Label
        copyright_label = QLabel(COPYRIGHT_TEXT)
        copyright_label.setStyleSheet("color: #666; padding: 5px;")
        self.statusBar().addPermanentWidget(copyright_label)

    def on_selection_changed(self):
        try:
            # Get properties of first selected item
            items = self.scene.selectedItems()
            if items:
                # Filter out deleted items correctly
                valid_items = [i for i in items if i is not None]
                if not valid_items:
                    self.properties_panel.set_properties(self.scene.get_defaults())
                    self.properties_panel.clear_properties()
                    return

                item = valid_items[0]
                props = self.scene.get_item_properties(item)
                if props:
                    self.properties_panel.set_properties(props)
            else:
                # Load Default properties
                defaults = self.scene.get_defaults()
                self.properties_panel.set_properties(defaults)
                self.properties_panel.clear_properties() # This hides Geometry but keeps enabled
        except RuntimeError:
            # Catch C++ object deleted errors
            self.properties_panel.clear_properties()

    def on_property_changed(self, props):
        try:
            items = self.scene.selectedItems()
            if items:
                for item in items:
                    if item is None: continue
                    old_props = self.scene.get_item_properties(item)
                    cmd = PropertyChangeCommand(self.scene, item, old_props, props)
                    self.undo_stack.push(cmd)
            else:
                # Update Defaults
                self.scene.update_defaults(props)
        except RuntimeError:
            pass

    def open_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, STRINGS["open_file"], "", "PDF Files (*.pdf)")
        if path:
            if self.pdf_manager.load_pdf(path):
                self.current_page = 0
                self.page_annotations = {} # Reset
                self.undo_stack.clear() # Clear undo stack to prevent crash
                self.populate_thumbnails()
                self.load_page(0)
            else:
                QMessageBox.critical(self, STRINGS["error_title"], STRINGS["error_load"])

    def populate_thumbnails(self):
        self.thumbnail_list.clear() # Clear existing
        for i in range(self.pdf_manager.get_page_count()):
            # Render a small thumbnail
            img = self.pdf_manager.render_page(i, scale=0.2)
            if img:
                item = QListWidgetItem(f"Page {i+1}")
                item.setIcon(QIcon(QPixmap.fromImage(img)))
                item.setData(Qt.ItemDataRole.UserRole, i)
                self.thumbnail_list.addItem(item)
    
    def save_current_annotations(self):
        # Save current scene items to dict
        self.page_annotations[self.current_page] = self.scene.get_annotations()

    def on_thumbnail_clicked(self, item):
        page_num = item.data(Qt.ItemDataRole.UserRole)
        if page_num == self.current_page:
            return
            
        # Save before switching
        self.save_current_annotations()
        self.load_page(page_num)

    def load_page(self, page_num):
        self.current_page = page_num
        img = self.pdf_manager.render_page(page_num, scale=1.5) 
        if img:
            self.scene.set_page_image(img)
            
            # Load annotations if exist
            if page_num in self.page_annotations:
                self.scene.load_annotations(self.page_annotations[page_num])
        
        # Clear undo stack after page load to prevent undoing into previous page's state (which causes crash)
        # self.undo_stack.clear() # Keep this commented out if we want to experimental with undo across pages, 
        # but the way load_annotations works (it re-creates items), undoing into old items will crash.
        # So it's best to clear it.
        self.undo_stack.clear()

    def export_pdf(self):
        # Save current page first
        self.save_current_annotations()
        
        filename, _ = QFileDialog.getSaveFileName(self, STRINGS["save_file"], "", "PDF Files (*.pdf)")
        if filename:
            if self.pdf_manager.save_pdf(filename, self.page_annotations):
                QMessageBox.information(self, STRINGS["success_export"], STRINGS["success_export"])
            else:
                QMessageBox.critical(self, STRINGS["error_title"], "Failed to save PDF")
        
    def create_toolbar(self):
        toolbar = QToolBar("Main Toolbar")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(18, 18)) # Smaller icon size
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly) # More compact
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
        
        # Helper to add actions
        def add_btn(text, icon, slot, checkable=False, tooltip=""):
            action = QAction(icon, text, self)
            action.triggered.connect(slot)
            action.setCheckable(checkable)
            if tooltip: action.setToolTip(tooltip)
            toolbar.addAction(action)
            return action

        # Colors for icons (using Indigo-600 #4F46E5 for active, Gray-600 #4B5563 for normal)
        color_active = "#4F46E5"
        color_normal = "#4B5563"
        
        # File Actions
        # Open
        open_icon = qta.icon('fa5s.folder-open', color=color_normal)
        open_action = QAction(open_icon, STRINGS["open_file"], self) # Emoji icon fallback
        open_action.setStatusTip("Open a PDF file")
        open_action.triggered.connect(self.open_pdf)
        toolbar.addAction(open_action)
        
        # Save
        save_icon = qta.icon('fa5s.file-export', color=color_normal)
        save_action = QAction(save_icon, STRINGS["export_pdf"], self)
        save_action.setStatusTip("Export current annotations to PDF")
        save_action.triggered.connect(self.export_pdf)
        toolbar.addAction(save_action)
        
        toolbar.addSeparator()
        
        # Undo/Redo
        undo_icon = qta.icon('fa5s.undo-alt', color=color_normal)
        undo_action = self.undo_stack.createUndoAction(self, STRINGS["undo"])
        undo_action.setIcon(undo_icon)
        undo_action.setShortcut("Ctrl+Z")
        toolbar.addAction(undo_action)
        
        redo_icon = qta.icon('fa5s.redo-alt', color=color_normal)
        redo_action = self.undo_stack.createRedoAction(self, STRINGS["redo"])
        redo_action.setIcon(redo_icon)
        redo_action.setShortcut("Ctrl+Y")
        toolbar.addAction(redo_action)
        
        toolbar.addSeparator()

        # Copy/Paste Actions
        copy_icon = qta.icon('fa5s.copy', color=color_normal)
        self.action_copy = QAction(copy_icon, STRINGS["copy"], self)
        self.action_copy.setShortcut("Ctrl+C")
        self.action_copy.triggered.connect(self.scene.copy_selected_items)
        toolbar.addAction(self.action_copy)

        paste_icon = qta.icon('fa5s.paste', color=color_normal)
        self.action_paste = QAction(paste_icon, STRINGS["paste"], self)
        self.action_paste.setShortcut("Ctrl+V")
        self.action_paste.triggered.connect(self.scene.paste_items)
        toolbar.addAction(self.action_paste)
        
        toolbar.addSeparator()
        
        # Tools
        self.tool_actions = []
        
        # Select
        self.action_select = add_btn(STRINGS["tool_select"], qta.icon('fa5s.mouse-pointer', color=color_active), lambda: self.set_tool("select"), True, "Select and move objects")
        self.tool_actions.append(self.action_select)
        
        # Hand (Pan)
        self.action_hand = add_btn("Pan", qta.icon('fa5s.hand-paper', color=color_normal), lambda: self.set_tool("hand"), True, "Pan the view")
        self.tool_actions.append(self.action_hand)
        
        toolbar.addSeparator()

        # Drawing Tools
        self.action_pen = add_btn(STRINGS["tool_pen"], qta.icon('fa5s.pen', color=color_normal), lambda: self.set_tool("pen"), True, "Freehand drawing")
        self.tool_actions.append(self.action_pen)
        
        self.action_high = add_btn(STRINGS["tool_highlight"], qta.icon('fa5s.highlighter', color=color_normal), lambda: self.set_tool("highlight"), True, "Highlight text")
        self.tool_actions.append(self.action_high)
        
        self.action_text = add_btn(STRINGS["tool_text"], qta.icon('fa5s.font', color=color_normal), lambda: self.set_tool("text"), True, "Add text box")
        self.tool_actions.append(self.action_text)

        self.action_rect = add_btn(STRINGS["tool_rect"], qta.icon('fa5s.vector-square', color=color_normal), lambda: self.set_tool("rect"), True, "Draw rectangle")
        self.tool_actions.append(self.action_rect)
        
        self.action_circ = add_btn(STRINGS["tool_circle"], qta.icon('fa5s.circle', color=color_normal), lambda: self.set_tool("circle"), True, "Draw circle")
        self.tool_actions.append(self.action_circ)
        
        toolbar.addSeparator()
        
        # Delete Action
        self.action_delete = QAction(qta.icon('fa5s.trash-alt', color="#EF4444"), STRINGS["delete"], self)
        self.action_delete.setShortcut("Delete")
        self.action_delete.triggered.connect(self.scene.delete_selected_items)
        toolbar.addAction(self.action_delete)

        toolbar.addSeparator()
        
        # Transformations
        self.action_rotate_btn = add_btn(STRINGS["rotate"], qta.icon('fa5s.redo', color=color_normal), self.rotate_90, False, "Rotate 90° CW")
        self.action_flip_h = add_btn(STRINGS["flip_h"], qta.icon('fa5s.arrows-alt-h', color=color_normal), self.flip_h, False, STRINGS["flip_h"])
        self.action_flip_v = add_btn(STRINGS["flip_v"], qta.icon('fa5s.arrows-alt-v', color=color_normal), self.flip_v, False, STRINGS["flip_v"])
        
        # Set default
        self.action_select.setChecked(True) 
        
        toolbar.addSeparator()
        
        # Zoom
        toolbar.addAction(QAction(qta.icon('fa5s.search-plus', color=color_normal), STRINGS["zoom_in"], self, triggered=lambda: self.view.scale(1.25, 1.25)))
        toolbar.addAction(QAction(qta.icon('fa5s.search-minus', color=color_normal), STRINGS["zoom_out"], self, triggered=lambda: self.view.scale(0.8, 0.8)))

        # Spacer
        empty = QWidget()
        empty.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(empty)

    def rotate_90(self):
        self.scene.rotate_selected_items(90)

    def flip_h(self):
        self.scene.flip_selected_items('H')

    def flip_v(self):
        self.scene.flip_selected_items('V')

    def set_tool(self, tool_name):
        # Reset text interaction for all items
        for item in self.scene.items():
            if isinstance(item, EditableTextItem):
                item.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        
        self.scene.set_tool(tool_name)
        
        # Cursor & Status Feedback
        status_msg = ""
        if tool_name in ["pen", "highlight", "rect", "circle"]:
            self.view.setDragMode(self.view.DragMode.NoDrag)
            self.view.setCursor(Qt.CursorShape.CrossCursor)
            status_msg = f"Tool: {tool_name.title()} - Click and drag to draw"
        elif tool_name == "text":
            self.view.setDragMode(self.view.DragMode.NoDrag)
            self.view.setCursor(Qt.CursorShape.IBeamCursor)
            status_msg = "Tool: Text - Click to add text"
        elif tool_name == "hand":
            self.view.setDragMode(self.view.DragMode.ScrollHandDrag)
            self.view.setCursor(Qt.CursorShape.OpenHandCursor)
            status_msg = "Tool: Pan - Drag to move view"
        else:
            self.view.setDragMode(self.view.DragMode.NoDrag)
            self.view.setCursor(Qt.CursorShape.ArrowCursor)
            status_msg = "Tool: Select - Click to select items"
            
        self.statusBar().showMessage(status_msg)
        
        # Update UI state
        for action in self.tool_actions:
            action.setChecked(False)
            
        # Map tool_name to index in self.tool_actions
        # list order: select, hand, pen, highlight, text, rect, circle
        tool_map = {
            "select": 0,
            "hand": 1,
            "pen": 2,
            "highlight": 3,
            "text": 4,   # Reordered
            "rect": 5,
            "circle": 6
        }
        
        if tool_name in tool_map:
            idx = tool_map[tool_name]
            if idx < len(self.tool_actions):
                self.tool_actions[idx].setChecked(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and urls[0].toLocalFile().lower().endswith('.pdf'):
                event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if file_path.lower().endswith('.pdf'):
                if self.pdf_manager.load_pdf(file_path):
                    self.current_page = 0
                    self.page_annotations = {}
                    self.undo_stack.clear()
                    self.populate_thumbnails()
                    self.load_page(0)
                else:
                    QMessageBox.critical(self, STRINGS["error_title"], STRINGS["error_load"])

