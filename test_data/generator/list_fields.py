"""List the fillable fields of a PDF form with the printed text on the same row.

The official forms have no tooltips, so the row text is how a field name
(f1_34) gets matched to its box (1 Ordinary business income).

Usage: python test_data/generator/list_fields.py test_data/blank_forms/federal_k1_1065.pdf [page]
"""
import sys

from pypdf import PdfReader


def page_text(page):
    """Text chunks on a page as (x, y, text)."""
    chunks = []

    def visit(text, cm, tm, font_dict, font_size):
        if text.strip():
            x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4]
            y = cm[1] * tm[4] + cm[3] * tm[5] + cm[5]
            chunks.append((x, y, text.strip()))

    page.extract_text(visitor_text=visit)
    return chunks


def fields(path, only_page=None):
    reader = PdfReader(path)
    for page_no, page in enumerate(reader.pages, start=1):
        if only_page and page_no != only_page:
            continue
        chunks = page_text(page)
        for ref in page.get("/Annots") or []:
            annot = ref.get_object()
            if annot.get("/Subtype") != "/Widget":
                continue
            # Walk up to build the full dotted name and find the field type.
            parts, node, ftype = [], annot, None
            while node is not None:
                if "/T" in node:
                    parts.append(str(node["/T"]))
                ftype = ftype or node.get("/FT")
                parent = node.get("/Parent")
                node = parent.get_object() if parent is not None else None
            x0, y0, x1, y1 = (float(v) for v in annot["/Rect"])
            row = sorted(c for c in chunks if y0 - 3 <= c[1] <= y1 + 3 and c[0] < x1)
            yield {
                "name": ".".join(reversed(parts)),
                "type": str(ftype),
                "page": page_no,
                "rect": tuple(round(v) for v in (x0, y0, x1, y1)),
                "row_text": " ".join(c[2] for c in row),
            }


if __name__ == "__main__":
    only = int(sys.argv[2]) if len(sys.argv) > 2 else None
    for f in fields(sys.argv[1], only):
        short = ".".join(f["name"].split(".")[-2:])
        print(f"p{f['page']}\t{f['type']}\t{f['rect']}\t{short}\t{f['row_text'][:110]}")
