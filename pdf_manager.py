"""PDF 載入、頁面管理、SVG/PNG 印章解析與高精度標註匯出模組。"""

import math
import os
import fitz  # PyMuPDF
from PyQt6.QtCore import QBuffer, QIODevice, QPointF, Qt
from PyQt6.QtGui import QImage, QPainter, QPainterPath, QTransform

RENDER_SCALE = 1.5
THUMBNAIL_SCALE = 0.22
A4_WIDTH = 595.0
A4_HEIGHT = 842.0


def _image_has_visible_pixels(img: QImage) -> bool:
    """快速抽樣檢查圖片是否包含非完全透明像素，避免渲染出隱形空圖。"""
    if img.isNull() or img.width() <= 0 or img.height() <= 0:
        return False
    step_x = max(1, img.width() // 24)
    step_y = max(1, img.height() // 24)
    for y in range(0, img.height(), step_y):
        for x in range(0, img.width(), step_x):
            if img.pixelColor(x, y).alpha() > 0:
                return True
    return False


def _render_svg_with_qtsvg(raw_bytes: bytes) -> tuple[bytes, int, int] | None:
    """使用 Qt6 原生 QSvgRenderer 高解析度渲染 SVG（支援 CSS style / defs / 透明背景）。"""
    try:
        from PyQt6.QtCore import QByteArray, QRectF
        from PyQt6.QtSvg import QSvgRenderer

        # 處理 UTF-8 BOM 與 currentColor，避免圖示變成無色透明
        text = raw_bytes.decode("utf-8-sig", errors="ignore")
        if "currentColor" in text or "currentcolor" in text:
            text = text.replace("currentColor", "#1E293B").replace("currentcolor", "#1E293B")
            data = QByteArray(text.encode("utf-8"))
        else:
            data = QByteArray(raw_bytes)

        renderer = QSvgRenderer(data)
        if not renderer.isValid():
            return None

        default_size = renderer.defaultSize()
        vb = renderer.viewBoxF()
        src_w = float(default_size.width() if default_size.width() > 0 else vb.width())
        src_h = float(default_size.height() if default_size.height() > 0 else vb.height())
        if src_w <= 0 or src_h <= 0:
            src_w, src_h = 300.0, 300.0

        # 正規化至高解析度（長邊至少 600px，上限 1200px）確保縮放與匯出銳利
        max_side = max(src_w, src_h)
        target_scale = max(1.0, min(1200.0 / max_side, 600.0 / max_side if max_side < 600.0 else 1.5))
        out_w = max(32, int(round(src_w * target_scale)))
        out_h = max(32, int(round(src_h * target_scale)))

        img = QImage(out_w, out_h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter, QRectF(0, 0, out_w, out_h))
        painter.end()

        if not _image_has_visible_pixels(img):
            return None

        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        return bytes(buf.data()), out_w, out_h
    except Exception as e:
        print(f"QSvgRenderer 渲染失敗，嘗試備援引擎：{e}")
        return None


def load_stamp_as_png(file_path: str) -> tuple[bytes, int, int] | None:
    """
    載入 PNG / SVG / JPG 印章或圖片，統一轉為保留透明通道的高解析 PNG bytes。
    SVG 優先使用 QtSvg 引擎，失敗時自動降級至 PyMuPDF 備援引擎。
    """
    try:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".svg":
            with open(file_path, "rb") as f:
                raw_svg = f.read()

            qt_res = _render_svg_with_qtsvg(raw_svg)
            if qt_res is not None:
                return qt_res

            # 備援：使用 PyMuPDF 渲染
            svg_doc = fitz.open(stream=raw_svg, filetype="svg")
            try:
                page = svg_doc[0]
                max_side = max(page.rect.width, page.rect.height, 1.0)
                zoom = min(4.0, max(2.0, 600.0 / max_side))
                pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=True)
                return pix.tobytes("png"), pix.width, pix.height
            finally:
                svg_doc.close()

        # PNG / JPG 等位圖
        img = QImage(file_path)
        if not img.isNull():
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            img.save(buf, "PNG")
            return bytes(buf.data()), img.width(), img.height()

        img_doc = fitz.open(file_path)
        try:
            pix = img_doc[0].get_pixmap(alpha=True)
            return pix.tobytes("png"), pix.width, pix.height
        finally:
            img_doc.close()
    except Exception as e:
        print(f"載入圖片印章失敗：{e}")
        return None


def _find_cjk_font_path(font_family: str = "") -> str | None:
    fonts_dir = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    family_lower = (font_family or "").lower()

    preferred = []
    if "kai" in family_lower or "標楷" in family_lower:
        preferred.append("kaiu.ttf")
    elif "ming" in family_lower or "細明" in family_lower or "明體" in family_lower:
        preferred.extend(["mingliu.ttc", "msjh.ttc"])
    elif "hei" in family_lower or "正黑" in family_lower or "黑體" in family_lower:
        preferred.extend(["msjh.ttc", "msjhl.ttc"])

    candidates = preferred + [
        "msjh.ttc",
        "msjhl.ttc",
        "mingliu.ttc",
        "kaiu.ttf",
        "arial.ttf",
    ]
    for name in candidates:
        path = os.path.join(fonts_dir, name)
        if os.path.exists(path):
            return path
    return None


def _render_transformed_image_png(
    png_bytes: bytes,
    w: float,
    h: float,
    rotation: float,
    transform: QTransform,
    opacity_pct: int,
) -> tuple[bytes, float, float]:
    """將印章圖片依縮放、翻轉、旋轉與不透明度合成為透明 PNG，供 PDF 精準貼入。"""
    src = QImage()
    src.loadFromData(png_bytes)
    if src.isNull():
        return png_bytes, w, h

    # 偵測翻轉（transform 對角線正負號）
    flip_h = transform.m11() < 0
    flip_v = transform.m22() < 0
    if flip_h or flip_v:
        src = src.mirrored(flip_h, flip_v)

    # 2x 高畫質目標尺寸
    scale_hi = 2.0
    tw = max(4, int(round(w * scale_hi)))
    th = max(4, int(round(h * scale_hi)))
    scaled = src.scaled(tw, th, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)

    if abs(rotation) > 0.01:
        rot_t = QTransform().rotate(rotation)
        scaled = scaled.transformed(rot_t, Qt.TransformationMode.SmoothTransformation)

    out_img = QImage(scaled.size(), QImage.Format.Format_ARGB32_Premultiplied)
    out_img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out_img)
    painter.setOpacity(max(0.05, min(1.0, opacity_pct / 100.0)))
    painter.drawImage(0, 0, scaled)
    painter.end()

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    out_img.save(buf, "PNG")
    return bytes(buf.data()), out_img.width() / scale_hi, out_img.height() / scale_hi


class PDFManager:
    """負責管理 PDF 文件的開啟、頁面結構異動、渲染與無損重複匯出。"""

    def __init__(self):
        self.doc: fitz.Document | None = None
        self.path: str | None = None

    def load_pdf(self, path: str) -> bool:
        try:
            with open(path, "rb") as f:
                raw_bytes = f.read()
            new_doc = fitz.open(stream=raw_bytes, filetype="pdf")
            self.close()
            self.doc = new_doc
            self.path = path
            return True
        except Exception as e:
            print(f"載入 PDF 失敗：{e}")
            return False

    def create_blank_pdf(self, width: float = A4_WIDTH, height: float = A4_HEIGHT) -> bool:
        self.close()
        self.doc = fitz.open()
        self.doc.new_page(width=width, height=height)
        self.path = None
        return True

    def is_loaded(self) -> bool:
        return self.doc is not None and len(self.doc) > 0

    def get_page_count(self) -> int:
        return len(self.doc) if self.doc else 0

    def get_page_scene_size(self, page_num: int) -> tuple[float, float]:
        """取得指定頁面在畫布座標系中的寬與高（含 RENDER_SCALE）。"""
        if not self.doc or page_num < 0 or page_num >= len(self.doc):
            return A4_WIDTH * RENDER_SCALE, A4_HEIGHT * RENDER_SCALE
        rect = self.doc[page_num].rect
        return rect.width * RENDER_SCALE, rect.height * RENDER_SCALE

    # --- 頁面結構管理 ---
    def insert_blank_page(self, after_index: int = -1) -> int:
        if not self.doc or len(self.doc) == 0:
            self.create_blank_pdf()
            return 0
        ref_idx = max(0, min(after_index, len(self.doc) - 1))
        ref_rect = self.doc[ref_idx].rect
        insert_pos = ref_idx + 1
        self.doc.new_page(pno=insert_pos, width=ref_rect.width, height=ref_rect.height)
        return insert_pos

    def duplicate_page(self, index: int) -> int:
        if not self.doc or index < 0 or index >= len(self.doc):
            return -1
        target_pos = index + 1
        to_pos = target_pos if target_pos < len(self.doc) else -1
        self.doc.fullcopy_page(index, to_pos)
        return target_pos

    def delete_page(self, index: int) -> bool:
        if not self.doc or len(self.doc) <= 1 or index < 0 or index >= len(self.doc):
            return False
        self.doc.delete_page(index)
        return True

    def reorder_pages(self, new_order: list[int]) -> bool:
        if not self.doc or len(new_order) != len(self.doc):
            return False
        if sorted(new_order) != list(range(len(self.doc))):
            return False
        self.doc.select(new_order)
        return True

    def rotate_page(self, index: int, delta: int = 90) -> bool:
        if not self.doc or index < 0 or index >= len(self.doc):
            return False
        page = self.doc[index]
        page.set_rotation((page.rotation + delta) % 360)
        return True

    def render_page(self, page_num: int, scale: float = RENDER_SCALE) -> QImage | None:
        if not self.doc or page_num < 0 or page_num >= len(self.doc):
            return None
        page = self.doc[page_num]
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        image = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
        return image.copy()

    def _map_point(self, pt: QPointF, transform: QTransform, scale: float) -> fitz.Point:
        mapped = transform.map(pt)
        return fitz.Point(mapped.x() / scale, mapped.y() / scale)

    def _build_scene_transform(self, item: dict) -> QTransform:
        st = item.get("scene_transform")
        if isinstance(st, QTransform):
            return st
        px, py = item.get("pos", (0.0, 0.0))
        t = QTransform()
        t.translate(px, py)
        if "transform" in item and isinstance(item["transform"], QTransform):
            t = item["transform"] * t
        return t

    def _dash_pattern(self, line_style: str, width: float) -> str | None:
        if line_style == "dash":
            d = max(4.0, width * 3.0)
            g = max(3.0, width * 2.0)
            return f"[{d:.1f} {g:.1f}] 0"
        if line_style == "dot":
            d = max(1.0, width * 0.8)
            g = max(2.5, width * 2.0)
            return f"[{d:.1f} {g:.1f}] 0"
        return None

    def save_pdf(self, path: str, annotations_dict: dict) -> bool:
        if not self.is_loaded():
            return False

        export_doc = None
        try:
            export_doc = fitz.open(stream=self.doc.tobytes(), filetype="pdf")
            scale = RENDER_SCALE

            for page_num, items in annotations_dict.items():
                if page_num < 0 or page_num >= len(export_doc) or not items:
                    continue

                page = export_doc[page_num]

                for item in items:
                    try:
                        item_type = item.get("type")
                        scene_t = self._build_scene_transform(item)

                        if item_type == "image":
                            rx, ry, rw, rh = item["rect"]
                            center_local = QPointF(rx + rw / 2.0, ry + rh / 2.0)
                            center_scene = scene_t.map(center_local)
                            png_out, out_w, out_h = _render_transformed_image_png(
                                item["png_bytes"],
                                rw,
                                rh,
                                float(item.get("rotation", 0.0)),
                                item.get("transform", QTransform()),
                                int(item.get("img_opacity", 100)),
                            )
                            cx = center_scene.x() / scale
                            cy = center_scene.y() / scale
                            hw = (out_w / scale) / 2.0
                            hh = (out_h / scale) / 2.0
                            target_rect = fitz.Rect(cx - hw, cy - hh, cx + hw, cy + hh)
                            page.insert_image(target_rect, stream=png_out, keep_proportion=False)
                            continue

                        qc = item["color"]
                        color = (qc.redF(), qc.greenF(), qc.blueF())
                        opacity = qc.alphaF()
                        sx = math.hypot(scene_t.m11(), scene_t.m12())
                        sy = math.hypot(scene_t.m21(), scene_t.m22())
                        avg_scale = max(0.01, (sx + sy) / 2.0)
                        width = max(0.5, item.get("width", 2) * avg_scale / scale)

                        if item_type == "path":
                            qpath: QPainterPath = item["path"]
                            for polygon in qpath.toSubpathPolygons():
                                if polygon.count() < 2:
                                    continue
                                points = [
                                    self._map_point(polygon.at(i), scene_t, scale)
                                    for i in range(polygon.count())
                                ]
                                page.draw_polyline(
                                    points,
                                    color=color,
                                    width=width,
                                    lineCap=1,
                                    lineJoin=1,
                                    stroke_opacity=opacity,
                                )

                        elif item_type == "connector":
                            p1 = QPointF(*item["p1"])
                            p2 = QPointF(*item["p2"])
                            ctrl = QPointF(*item["ctrl"])
                            curved = bool(item.get("curved", False))
                            heads = item.get("heads", [])
                            dashes = self._dash_pattern(item.get("line_style", "solid"), width)

                            if curved:
                                steps = 42
                                pts = []
                                for i in range(steps + 1):
                                    t = i / steps
                                    omt = 1.0 - t
                                    bx = omt * omt * p1.x() + 2 * omt * t * ctrl.x() + t * t * p2.x()
                                    by = omt * omt * p1.y() + 2 * omt * t * ctrl.y() + t * t * p2.y()
                                    pts.append(self._map_point(QPointF(bx, by), scene_t, scale))
                                page.draw_polyline(
                                    pts,
                                    color=color,
                                    width=width,
                                    lineCap=1,
                                    lineJoin=1,
                                    dashes=dashes,
                                    stroke_opacity=opacity,
                                )
                            else:
                                dp1, dp2 = p1, p2
                                arrow_mode = item.get("arrow_mode", "none")
                                if heads:
                                    if arrow_mode in ("end", "both"):
                                        dp2 = QPointF(*heads[0]["shorten"])
                                    if arrow_mode == "both" and len(heads) > 1:
                                        dp1 = QPointF(*heads[1]["shorten"])
                                page.draw_line(
                                    self._map_point(dp1, scene_t, scale),
                                    self._map_point(dp2, scene_t, scale),
                                    color=color,
                                    width=width,
                                    lineCap=1,
                                    dashes=dashes,
                                    stroke_opacity=opacity,
                                )

                            # 繪製各端點箭頭（支援實心／開放／燕尾／圓點與雙箭頭）
                            for h in heads:
                                hstyle = h.get("style", "solid")
                                if hstyle == "dot" and "center" in h:
                                    c_pt = self._map_point(QPointF(*h["center"]), scene_t, scale)
                                    rad = max(1.5, h.get("radius", 4.0) * avg_scale / scale)
                                    page.draw_circle(
                                        c_pt,
                                        rad,
                                        color=None,
                                        fill=color,
                                        fill_opacity=opacity,
                                    )
                                elif hstyle == "open" and len(h.get("points", [])) == 3:
                                    hpts = [self._map_point(QPointF(*pt), scene_t, scale) for pt in h["points"]]
                                    page.draw_polyline(
                                        hpts,
                                        color=color,
                                        width=width,
                                        lineCap=1,
                                        lineJoin=1,
                                        stroke_opacity=opacity,
                                    )
                                elif len(h.get("points", [])) >= 3:
                                    hpts = [self._map_point(QPointF(*pt), scene_t, scale) for pt in h["points"]]
                                    page.draw_polyline(
                                        hpts,
                                        color=None,
                                        fill=color,
                                        closePath=True,
                                        fill_opacity=opacity,
                                    )

                        elif item_type == "rect":
                            rx, ry, rw, rh = item["rect"]
                            corners = [
                                QPointF(rx, ry),
                                QPointF(rx + rw, ry),
                                QPointF(rx + rw, ry + rh),
                                QPointF(rx, ry + rh),
                            ]
                            points = [self._map_point(pt, scene_t, scale) for pt in corners]
                            dashes = self._dash_pattern(item.get("line_style", "solid"), width)
                            raw_w = int(item.get("width", 2))
                            stroke_rgb = color if raw_w > 0 else None
                            fill_rgb = None
                            fill_op = 1.0
                            if item.get("fill_enabled") and "fill_color" in item:
                                fc = item["fill_color"]
                                fill_rgb = (fc.redF(), fc.greenF(), fc.blueF())
                                fill_op = max(0.0, min(1.0, float(item.get("fill_opacity", 40)) / 100.0))
                            page.draw_polyline(
                                points,
                                color=stroke_rgb,
                                fill=fill_rgb,
                                width=width if raw_w > 0 else 0,
                                closePath=True,
                                lineJoin=1,
                                dashes=dashes,
                                stroke_opacity=opacity,
                                fill_opacity=fill_op,
                            )

                        elif item_type == "circle":
                            rx, ry, rw, rh = item["rect"]
                            cx = rx + rw / 2.0
                            cy = ry + rh / 2.0
                            rad_x = rw / 2.0
                            rad_y = rh / 2.0
                            steps = 64
                            points = [
                                self._map_point(
                                    QPointF(
                                        cx + rad_x * math.cos(2.0 * math.pi * i / steps),
                                        cy + rad_y * math.sin(2.0 * math.pi * i / steps),
                                    ),
                                    scene_t,
                                    scale,
                                )
                                for i in range(steps)
                            ]
                            dashes = self._dash_pattern(item.get("line_style", "solid"), width)
                            raw_w = int(item.get("width", 2))
                            stroke_rgb = color if raw_w > 0 else None
                            fill_rgb = None
                            fill_op = 1.0
                            if item.get("fill_enabled") and "fill_color" in item:
                                fc = item["fill_color"]
                                fill_rgb = (fc.redF(), fc.greenF(), fc.blueF())
                                fill_op = max(0.0, min(1.0, float(item.get("fill_opacity", 40)) / 100.0))
                            page.draw_polyline(
                                points,
                                color=stroke_rgb,
                                fill=fill_rgb,
                                width=width if raw_w > 0 else 0,
                                closePath=True,
                                lineJoin=1,
                                dashes=dashes,
                                stroke_opacity=opacity,
                                fill_opacity=fill_op,
                            )

                        elif item_type == "text":
                            bg_enabled = bool(item.get("bg_enabled", False))
                            bg_opacity = max(0.0, min(1.0, float(item.get("bg_opacity", 100)) / 100.0))
                            border_w = int(item.get("border_width", 0))
                            box_rect = item.get("box_rect")
                            if (bg_enabled or border_w > 0) and box_rect:
                                bx, by, bw, bh = box_rect
                                corners = [
                                    QPointF(bx, by),
                                    QPointF(bx + bw, by),
                                    QPointF(bx + bw, by + bh),
                                    QPointF(bx, by + bh),
                                ]
                                box_pts = [self._map_point(pt, scene_t, scale) for pt in corners]
                                fill_rgb = None
                                if bg_enabled and "bg_color" in item:
                                    bgc = item["bg_color"]
                                    fill_rgb = (bgc.redF(), bgc.greenF(), bgc.blueF())
                                stroke_rgb = None
                                stroke_w = 0.0
                                if border_w > 0 and "border_color" in item:
                                    bc = item["border_color"]
                                    stroke_rgb = (bc.redF(), bc.greenF(), bc.blueF())
                                    stroke_w = max(0.5, border_w * avg_scale / scale)
                                page.draw_polyline(
                                    box_pts,
                                    color=stroke_rgb,
                                    fill=fill_rgb,
                                    width=stroke_w,
                                    closePath=True,
                                    lineJoin=1,
                                    stroke_opacity=opacity,
                                    fill_opacity=bg_opacity,
                                )

                            content = item.get("content", "")
                            if not content.strip():
                                continue

                            base_pt_size = float(item.get("font_size", 14))
                            item_scale = float(item.get("scale", 1.0))
                            fontsize = max(4.0, base_pt_size * item_scale * (96.0 / 72.0) / scale)
                            rotation = float(item.get("rotation", 0.0)) % 360.0
                            font_path = _find_cjk_font_path(item.get("font_family", ""))
                            is_block = bool(item.get("is_block", False))

                            # 區塊文字未旋轉時使用 insert_textbox 精準自動換行與對齊
                            if is_block and box_rect and abs(rotation) < 0.01:
                                bx, by, bw, bh = box_rect
                                tl = self._map_point(QPointF(bx + 6.0, by + 4.0), scene_t, scale)
                                br_pt = self._map_point(QPointF(bx + bw - 6.0, by + bh - 2.0), scene_t, scale)
                                tb_rect = fitz.Rect(
                                    min(tl.x, br_pt.x),
                                    min(tl.y, br_pt.y),
                                    max(tl.x, br_pt.x),
                                    max(tl.y, br_pt.y) + fontsize,
                                )
                                align_map = {"left": 0, "center": 1, "right": 2}
                                kwargs = {
                                    "fontsize": fontsize,
                                    "color": color,
                                    "align": align_map.get(item.get("text_align", "left"), 0),
                                    "fill_opacity": opacity,
                                }
                                if font_path:
                                    kwargs["fontname"] = "cjk_custom"
                                    kwargs["fontfile"] = font_path
                                page.insert_textbox(tb_rect, content, **kwargs)
                            else:
                                origin_scene = scene_t.map(QPointF(4.0, 4.0))
                                base_x = origin_scene.x() / scale
                                base_y = origin_scene.y() / scale
                                line_height = fontsize * 1.32
                                lines = content.splitlines() or [content]
                                rad = math.radians(rotation)
                                cos_r, sin_r = math.cos(rad), math.sin(rad)

                                for idx, line in enumerate(lines):
                                    if not line:
                                        continue
                                    local_dy = fontsize + idx * line_height
                                    lx = base_x - local_dy * sin_r
                                    ly = base_y + local_dy * cos_r
                                    insert_pt = fitz.Point(lx, ly)
                                    morph = (
                                        (insert_pt, fitz.Matrix(-rotation))
                                        if abs(rotation) > 0.01
                                        else None
                                    )
                                    kwargs = {
                                        "fontsize": fontsize,
                                        "color": color,
                                        "fill_opacity": opacity,
                                    }
                                    if morph:
                                        kwargs["morph"] = morph
                                    if font_path:
                                        kwargs["fontname"] = "cjk_custom"
                                        kwargs["fontfile"] = font_path
                                    page.insert_text(insert_pt, line, **kwargs)

                    except Exception as item_error:
                        print(f"略過無效標註項目：{item_error}")
                        continue

            try:
                export_doc.subset_fonts()
            except Exception:
                pass

            export_doc.save(path, garbage=3, deflate=True)
            return True
        except Exception as e:
            print(f"匯出 PDF 失敗：{e}")
            return False
        finally:
            if export_doc is not None:
                export_doc.close()

    def close(self) -> None:
        if self.doc is not None:
            self.doc.close()
            self.doc = None
        self.path = None
