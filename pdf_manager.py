import fitz  # PyMuPDF
from PyQt6.QtGui import QImage, QPixmap, QPainterPath

class PDFManager:
    def __init__(self):
        self.doc = None
        self.path = None

    def load_pdf(self, path):
        try:
            self.doc = fitz.open(path)
            self.path = path
            return True
        except Exception as e:
            print(f"Error loading PDF: {e}")
            return False

    def get_page_count(self):
        if self.doc:
            return len(self.doc)
        return 0

    def render_page(self, page_num, scale=1.0):
        if not self.doc or page_num < 0 or page_num >= len(self.doc):
            return None
        
        page = self.doc[page_num]
        matrix = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=matrix)
        
        # Convert to QImage
        img_format = QImage.Format.Format_RGB888
        image = QImage(pix.samples, pix.width, pix.height, pix.stride, img_format)
        
        # Copy to ensure data ownership
        return image.copy()

    def save_pdf(self, path, annotations_dict):
        """
        Save the PDF with annotations.
        annotations_dict: {page_num: [list of item dicts]}
        Standard scene scale is 1.5 (hardcoded in app_ui for now)
        """
        if not self.doc:
            return False
            
        try:
            # Iterate through pages that have annotations
            for page_num, items in annotations_dict.items():
                if page_num < 0 or page_num >= len(self.doc):
                    continue
                    
                page = self.doc[page_num]
                
                # Scale factor to convert from Scene coords to PDF coords
                # In app_ui.load_page, we use scale=1.5
                scale = 1.5
                
                for item in items:
                    try:
                        # Convert color QColor to (r, g, b) 0-1 range for fitz
                        qc = item["color"]
                        color = (qc.redF(), qc.greenF(), qc.blueF())
                        width = item.get("width", 2) / scale
                        
                        if item["type"] == "path":
                            # item["path"] is a QPainterPath. 
                            qpath = item["path"]
                            
                            # Convert to polygons
                            polygons = qpath.toSubpathPolygons()
                            
                            for polygon in polygons:
                                if polygon.isEmpty(): continue
                                
                                # Convert QPolygonF to list of fitz.Point
                                points = []
                                off_x = item.get("pos", (0,0))[0]
                                off_y = item.get("pos", (0,0))[1]
                                
                                for i in range(polygon.count()):
                                    pt = polygon.at(i)
                                    points.append(fitz.Point((off_x + pt.x())/scale, (off_y + pt.y())/scale))
                                
                                # Use draw_polyline
                                page.draw_polyline(points, color=color, width=width, stroke_opacity=qc.alphaF())

                        elif item["type"] == "rect":
                            r = item["rect"]
                            rect = fitz.Rect(r[0]/scale, r[1]/scale, (r[0]+r[2])/scale, (r[1]+r[3])/scale)
                            page.draw_rect(rect, color=color, width=width, stroke_opacity=qc.alphaF())
    
                        elif item["type"] == "circle":
                            r = item["rect"]
                            # fitz draw_oval or draw_circle
                            rect = fitz.Rect(r[0]/scale, r[1]/scale, (r[0]+r[2])/scale, (r[1]+r[3])/scale)
                            page.draw_oval(rect, color=color, width=width, stroke_opacity=qc.alphaF())
    
                        elif item["type"] == "text":
                            pos = item["pos"]
                            content = item["content"]
                            text_scale = item.get("scale", 2.0)
                            # Font size? Default QGraphicsTextItem is usually 12pt?
                            fontsize = 12 * text_scale / scale * 1.3 # heuristic adjustment
                            
                            # Use system Chinese font to avoid "..." issue
                            # MS JhengHei is standard on Windows
                            font_path = "C:/Windows/Fonts/msjh.ttc"
                            import os
                            if os.path.exists(font_path):
                                page.insert_text((pos[0]/scale, pos[1]/scale + fontsize), 
                                               content, 
                                               fontsize=fontsize, 
                                               color=color,
                                               fontname="msjh",
                                               fontfile=font_path)
                            else:
                                # Fallback to default
                                page.insert_text((pos[0]/scale, pos[1]/scale + fontsize), 
                                               content, 
                                               fontsize=fontsize, 
                                               color=color)
                    except Exception as item_error:
                         print(f"Skipping invalid item during export: {item_error}")
                         continue

            # We will save to a new file
            self.doc.save(path)
            return True
        except Exception as e:
            print(f"Error saving PDF: {e}")
            import traceback
            traceback.print_exc()
            return False

    def close(self):
        if self.doc:
            self.doc.close()
            self.doc = None
