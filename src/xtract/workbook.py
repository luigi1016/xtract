"""Turns extracted fields into the Excel: a rollup sheet, then one sheet per form.

Rollup totals are formulas that point at the form sheets, so a value a reviewer
corrects on a form sheet flows into the total.
"""
import re

import xlsxwriter
from xlsxwriter.utility import quote_sheetname, xl_rowcol_to_cell

COLORS = {"green": "#C6EFCE", "yellow": "#FFEB9C", "red": "#FFC7CE"}
WORST_FIRST = ["red", "yellow", "green"]
AMOUNT = "#,##0;(#,##0)"  # negatives in parentheses, the way the forms print them


def _sheet_name(form_name, pages):
    first, last = pages[0], pages[-1]
    suffix = f" p{first}" if first == last else f" p{first}-{last}"
    clean = re.sub(r"[\[\]:*?/\\']", " ", form_name)  # characters Excel doesn't allow in sheet names
    return clean[: 31 - len(suffix)] + suffix


def build(forms, form_types, cutoffs, path):
    """forms: [{form_type, pages, fields}], each field with value, confidence, color and page.
    form_types is the setup: it gives the form names and the order of the rollup rows."""
    form_names = {f["id"]: f["name"] for f in form_types}
    setup_order = {(f["id"], field["key"]): (i, j) for i, f in enumerate(form_types) for j, field in enumerate(f["fields"])}
    path.parent.mkdir(parents=True, exist_ok=True)
    book = xlsxwriter.Workbook(path)
    bold = book.add_format({"bold": True})
    text = {c: book.add_format({"bg_color": h, "text_wrap": True, "valign": "top"}) for c, h in COLORS.items()}
    amount = {c: book.add_format({"bg_color": h, "num_format": AMOUNT}) for c, h in COLORS.items()}

    def sheet(name, titles, widths):
        s = book.add_worksheet(name)
        s.write_row(0, 0, titles, bold)
        for column, width in enumerate(widths):
            s.set_column(column, column, width)
        s.freeze_panes(1, 0)
        return s

    rollup = sheet("Rollup", ["Form", "Field", "Total", "Forms", "Confidence", "Where to check"], [18, 64, 16, 8, 12, 24])
    totals = {}  # (form type, field key) -> the cells that add up to it

    for form in forms:
        name = form_names.get(form["form_type"], form["form_type"])
        title = _sheet_name(name, form["pages"])
        s = sheet(title, ["Field", "Value", "Confidence", "Where to check"], [64, 28, 12, 18])
        for row, field in enumerate(form["fields"], start=1):
            value = field["value"]
            # only whole amounts are totaled: a decimal is a percentage, and those don't add up across forms
            is_amount = isinstance(value, int) and not isinstance(value, bool)
            s.write(row, 0, field["name"])
            s.write(row, 1, value, (amount if is_amount else text).get(field["color"]))  # a blank field has no color
            if field["color"] != "blank":
                s.write(row, 2, field["confidence"])
            s.write(row, 3, f"Packet page {field['page']}")
            if is_amount:
                total = totals.setdefault((form["form_type"], field["key"]), {"form": name, "field": field["name"], "parts": []})
                total["parts"].append((f"{quote_sheetname(title)}!{xl_rowcol_to_cell(row, 1)}", field))

    in_setup_order = sorted(totals, key=lambda key: setup_order.get(key, (len(form_types), 0)))
    for row, total in enumerate((totals[key] for key in in_setup_order), start=1):
        fields = [field for _, field in total["parts"]]
        color = min((f["color"] for f in fields), key=WORST_FIRST.index)
        to_check = sorted({f["page"] for f in fields if f["color"] != "green"})
        rollup.write(row, 0, total["form"])
        rollup.write(row, 1, total["field"])
        # the summed value is stored next to the formula, so previews that don't calculate still show it
        rollup.write_formula(row, 2, "=" + "+".join(ref for ref, _ in total["parts"]), amount[color], sum(f["value"] for f in fields))
        rollup.write(row, 3, len(fields))
        rollup.write(row, 4, min(f["confidence"] for f in fields))
        rollup.write(row, 5, "Packet page " + ", ".join(map(str, to_check)) if to_check else "")

    green, red = cutoffs
    rollup.set_column(8, 8, 60)
    rollup.write(0, 8, f"Green: confidence {green:.2f} and up. No need to check.", text["green"])
    rollup.write(1, 8, f"Yellow: confidence {red:.2f} to {green:.2f}. Glance at it.", text["yellow"])
    rollup.write(2, 8, f"Red: confidence below {red:.2f}. Check this.", text["red"])
    rollup.write(3, 8, "Confidence is the lower of Unsiloed's two scores for the field.")
    rollup.write(4, 8, "A total takes the color of its least confident part.")

    book.close()
    return path
