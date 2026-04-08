import pymupdf

def annotate_pdf(pdf_path: str, output_path: str):
    with pymupdf.open(pdf_path) as doc:
        for page in doc:
            words = page.get_text("words")
            for word in words:
                x0, y0, x1, y1, text, *_ = word
                rect = pymupdf.Rect(x0, y0, x1, y1)
                page.draw_rect(rect, color=(1, 0, 0), width=0.5)
        doc.save(output_path)

def markup_pdf(pdf_path: str, output_path: str):
    with pymupdf.open(pdf_path) as doc:
        page = doc[0]  # Get the first page
        bbox = page.rect # Get the bounding box

        print(f"Bbox: {bbox.x0}, {bbox.y0}, {bbox.x1}, {bbox.y1}")
        
        x = 0
        y = 0
        while x < bbox.x1:
            p1 = pymupdf.Point(x, bbox.y0) 
            p2 = pymupdf.Point(x, bbox.y1)
            if x % 50 == 0:
                page.draw_line(p1, p2, color=(0.25, 0.25, 0.25), width=0.5)
                page.insert_text(p2, str(x), fontsize=10, color=(0.25, 0.25, 0.25))
            else:
                page.draw_line(p1, p2, color=(0.75, 0, 0), width=0.5)
            
            x += 10

        while y < bbox.y1:
            p1 = pymupdf.Point(bbox.x0, y) 
            p2 = pymupdf.Point(bbox.x1, y)
            if y % 50 == 0:
                page.draw_line(p1, p2, color=(0.25, 0.25, 0.25), width=0.5)
                page.insert_text(p1, str(y), fontsize=10, color=(0.25, 0.25, 0.25))
            else:
                page.draw_line(p1, p2, color=(0.75, 0, 0), width=0.5)
            
            y += 10

        doc.save(output_path)


if __name__ == "__main__":
    from settings import STATEMENT_PATH, STATEMENT_NAME
    pdf = file_input = STATEMENT_PATH + STATEMENT_NAME

    markup_pdf(pdf, "output.pdf")