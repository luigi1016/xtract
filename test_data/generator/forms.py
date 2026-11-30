"""Field maps for the blank forms in test_data/blank_forms/, and a function to fill them.

Each map is {key: (pdf_field_name, label)}. The official forms have no tooltips,
so the names were matched to boxes by position with list_fields.py.
"""
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, FloatObject, NameObject

BLANK = Path(__file__).parent.parent / "blank_forms"

# ---------------------------------------------------------------- federal K-1

FEDERAL_K1 = {
    "partnership_ein": ("f1_6[0]", "A Partnership's EIN"),
    "partnership_name_address": ("f1_7[0]", "B Partnership's name and address"),
    "irs_center": ("f1_8[0]", "C IRS center where partnership filed return"),
    "partner_tin": ("f1_9[0]", "E Partner's SSN or TIN"),
    "partner_name_address": ("f1_10[0]", "F Partner's name and address"),
    "partner_entity_type": ("f1_13[0]", "I1 Type of entity"),
    "profit_pct_begin": ("f1_14[0]", "J Profit % beginning"),
    "profit_pct_end": ("f1_15[0]", "J Profit % ending"),
    "loss_pct_begin": ("f1_16[0]", "J Loss % beginning"),
    "loss_pct_end": ("f1_17[0]", "J Loss % ending"),
    "capital_pct_begin": ("f1_18[0]", "J Capital % beginning"),
    "capital_pct_end": ("f1_19[0]", "J Capital % ending"),
    "liab_nonrecourse_begin": ("f1_20[0]", "K1 Nonrecourse beginning"),
    "liab_nonrecourse_end": ("f1_21[0]", "K1 Nonrecourse ending"),
    "liab_qualified_begin": ("f1_22[0]", "K1 Qualified nonrecourse financing beginning"),
    "liab_qualified_end": ("f1_23[0]", "K1 Qualified nonrecourse financing ending"),
    "liab_recourse_begin": ("f1_24[0]", "K1 Recourse beginning"),
    "liab_recourse_end": ("f1_25[0]", "K1 Recourse ending"),
    "capital_begin": ("f1_26[0]", "L Beginning capital account"),
    "capital_contributed": ("f1_27[0]", "L Capital contributed during the year"),
    "capital_net_income": ("f1_28[0]", "L Current year net income (loss)"),
    "capital_withdrawals": ("f1_30[0]", "L Withdrawals and distributions"),
    "capital_end": ("f1_31[0]", "L Ending capital account"),
    "box_1": ("f1_34[0]", "1 Ordinary business income (loss)"),
    "box_2": ("f1_35[0]", "2 Net rental real estate income (loss)"),
    "box_5": ("f1_40[0]", "5 Interest income"),
    "box_6a": ("f1_41[0]", "6a Ordinary dividends"),
    "box_6b": ("f1_42[0]", "6b Qualified dividends"),
    "box_7": ("f1_44[0]", "7 Royalties"),
    "box_8": ("f1_45[0]", "8 Net short-term capital gain (loss)"),
    "box_9a": ("f1_46[0]", "9a Net long-term capital gain (loss)"),
    "box_10": ("f1_49[0]", "10 Net section 1231 gain (loss)"),
    "box_12": ("f1_54[0]", "12 Section 179 deduction"),
    "box_13_code": ("Line13[0]", "13 Other deductions, code"),
    "box_13": ("f1_55[0]", "13 Other deductions, amount"),
    "box_17_code": ("Line17[0]", "17 AMT items, code"),
    "box_17": ("f1_79[0]", "17 AMT items, amount"),
    "box_18_code": ("Line18[0]", "18 Tax-exempt income and nondeductible expenses, code"),
    "box_18": ("f1_84[0]", "18 Tax-exempt income and nondeductible expenses, amount"),
    "box_19_code": ("Line19[0]", "19 Distributions, code"),
    "box_19": ("f1_89[0]", "19 Distributions, amount"),
    "box_20a_code": ("Line20[0]", "20 Other information, first code"),
    "box_20a": ("f1_92[0]", "20 Other information, first amount"),
    "box_20b_code": ("f1_93[0]", "20 Other information, second code"),
    "box_20b": ("f1_94[0]", "20 Other information, second amount"),
    "box_21": ("f1_66[0]", "21 Foreign taxes paid or accrued"),
}
# Checkboxes set on every K-1: limited partner, domestic, no built-in gain, K-3 attached.
FEDERAL_K1_CHECKS = {"c1_4[1]": "/2", "c1_5[0]": "/1", "c1_11[1]": "/2", "c1_12[0]": "/1"}

# ---------------------------------------------------------------- federal K-3

K3_COLUMNS = ["country", "us_source", "foreign_branch", "passive", "general", "other", "by_partner", "total"]
# Part II (foreign tax credit limitation). line: (page, label). Section 1 is gross income, Section 2 deductions.
K3_PART2 = {
    "1": (2, "Sales"), "3": (2, "Gross rental real estate income"), "6": (2, "Interest income"),
    "7": (2, "Ordinary dividends"), "8": (3, "Qualified dividends"), "10": (3, "Royalties and license fees"),
    "11": (3, "Net short-term capital gain"), "12": (3, "Net long-term capital gain"),
    "15": (3, "Net section 1231 gain"), "24": (4, "Total gross income"),
    "25": (5, "Expenses allocable to sales income"), "27": (5, "Net short-term capital loss"),
    "28": (5, "Net long-term capital loss"), "30": (5, "Net section 1231 loss"),
    "33": (5, "Allocable rental expenses, depreciation"), "34": (5, "Allocable rental expenses, other"),
    "37": (5, "Depreciation not included on line 33 or 35"), "38": (5, "Charitable contributions"),
    "42": (5, "Other interest expense, investment"), "54": (6, "Total deductions"), "55": (6, "Net income (loss)"),
}
# Part III Section 2 (interest expense apportionment factors), page 7.
K3_PART3_S2 = {"1": "Total average value of assets", "6a": "Total assets used for apportionment",
               "6c": "Assets attracting investment interest expense"}
# Part III Section 4 (foreign taxes), line 1 row A. The row continues from page 8 onto page 9.
K3_S4_PAGE8 = ["country", "type_of_tax", "section_951a_us", "section_951a_foreign",
               "branch_us", "branch_foreign", "branch_partner"]
K3_S4_PAGE9 = ["passive_us", "passive_foreign", "passive_partner", "general_us", "general_foreign",
               "general_partner", "other", "total"]
K3_HEADER = {
    "partnership_ein": ("f1_06[0]", "A Partnership's EIN"),
    "partnership_name_address": ("f1_07[0]", "B Partnership's name and address"),
    "partner_tin": ("f1_08[0]", "C Partner's SSN or TIN"),
    "partner_name_address": ("f1_09[0]", "D Partner's name and address"),
}
# "Does Part N apply?" Yes for Parts II and III only.
K3_CHECKS = {"c1_2[0]": "/1", "c1_3[0]": "/1",
             **{f"c1_{n}[1]": "/2" for n in (1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13)}}
K3_TAXES_PAID_CHECK = {"c8_1[0]": "/1"}


def k3_map():
    """K-3 tables are regular: each row is a named group whose fields run left to right as the columns."""
    rows = {}  # (page, row name) -> [(x, field name)]
    reader = PdfReader(BLANK / "federal_k3_1065.pdf")
    for number, page in enumerate(reader.pages[:9], start=1):
        for ref in page["/Annots"]:
            annot = ref.get_object()
            if annot.get("/Subtype") != "/Widget" or "/Parent" not in annot:
                continue
            x, y = float(annot["/Rect"][0]), float(annot["/Rect"][1])
            if number == 7 and y < 150:  # Section 3 at the bottom of page 7 reuses the row names
                continue
            row = str(annot["/Parent"].get_object().get("/T", "")).split("[")[0]
            rows.setdefault((number, row), []).append((x, str(annot["/T"])))
    fields = dict(K3_HEADER)

    def add(page, row, key, label, columns):
        names = [name for _, name in sorted(rows[(page, row)])]
        if len(names) != len(columns):
            raise ValueError(f"K-3 page {page} {row}: expected {len(columns)} fields, found {len(names)}")
        for column, name in zip(columns, names):
            fields[f"{key}_{column}"] = (name, f"{label}, {column.replace('_', ' ')}")

    for line, (page, label) in K3_PART2.items():
        if (page, f"Row{line}A") in rows:  # lines split by country: row A and row B
            for letter in "AB":
                add(page, f"Row{line}{letter}", f"line_{line}_{letter}", f"Part II line {line}{letter} {label}", K3_COLUMNS)
        if (page, f"Row{line}") in rows:  # single-row lines and totals have no country column
            add(page, f"Row{line}", f"line_{line}", f"Part II line {line} {label}", K3_COLUMNS[1:])
    for line, label in K3_PART3_S2.items():
        add(7, f"Row{line}", f"p3s2_line_{line}", f"Part III Section 2 line {line} {label}", K3_COLUMNS[1:])
    add(8, "Row1A", "p3s4_line_1A", "Part III Section 4 line 1A Foreign taxes", K3_S4_PAGE8)
    add(9, "Row1A", "p3s4_line_1A", "Part III Section 4 line 1A Foreign taxes", K3_S4_PAGE9)
    return fields


# ------------------------------------------------------------ California K-1 (565)

def _ca(n):
    return f"Sch K-1 (565) Form {n}"


CA_K1 = {
    "partner_name": (_ca(1003), "Partner's name"),
    "partner_tin": (_ca(1004), "Partner's identifying number"),
    "partner_address": (_ca(1005), "Partner's address"),
    "partner_city": (_ca(1006), "Partner's city"),
    "partner_state": (_ca(1007), "Partner's state"),
    "partner_zip": (_ca(1008), "Partner's ZIP code"),
    "partnership_ein": (_ca(1009), "Partnership's FEIN"),
    "partnership_sos_number": (_ca(1010), "California Secretary of State file number"),
    "partnership_name": (_ca(1011), "Partnership's name"),
    "partnership_address": (_ca(1012), "Partnership's address"),
    "partnership_city": (_ca(1013), "Partnership's city"),
    "partnership_state": (_ca(1014), "Partnership's state"),
    "partnership_zip": (_ca(1015), "Partnership's ZIP code"),
    "liab_nonrecourse_begin": (_ca(1034), "E Nonrecourse beginning"),
    "liab_nonrecourse_end": (_ca(1035), "E Nonrecourse ending"),
    "liab_qualified_begin": (_ca(1036), "E Qualified nonrecourse financing beginning"),
    "liab_qualified_end": (_ca(1037), "E Qualified nonrecourse financing ending"),
    "liab_recourse_begin": (_ca(1038), "E Recourse beginning"),
    "liab_recourse_end": (_ca(1039), "E Recourse ending"),
    "capital_begin": (_ca(2007), "Capital account beginning"),
    "capital_contributed": (_ca(2008), "Capital contributed during year"),
    "capital_net_income": (_ca(2009), "Current year net income (loss)"),
    "capital_withdrawals": (_ca(2010), "Withdrawals and distributions"),
    "capital_end": (_ca(2011), "Capital account ending"),
}
# D: each percentage is two fields, whole number then decimals. The map points at the
# whole-number field; CA_PCT_DECIMALS gives the field for the decimals.
CA_PCT_DECIMALS = {}
for _i, _name in enumerate(["profit", "loss", "capital"]):
    for _j, _when in enumerate(["begin", "end"]):
        _n = 1021 + 4 * _i + 2 * _j
        CA_K1[f"{_name}_pct_{_when}"] = (_ca(_n), f"D {_name.capitalize()} % {'beginning' if _when == 'begin' else 'ending'}")
        CA_PCT_DECIMALS[f"{_name}_pct_{_when}"] = _ca(_n + 1)
# Income lines: first field number of the row. Columns (b) federal, (c) adjustment, (d) total, (e) CA source.
CA_LINES = {
    "1": ("2012", "Ordinary income (loss) from trade or business"),
    "2": ("2016", "Net income (loss) from rental real estate"),
    "5": ("2028", "Interest income"),
    "6": ("2032", "Dividends"),
    "7": ("2036", "Royalties"),
    "8": ("2040", "Net short-term capital gain (loss)"),
    "9": ("2044", "Net long-term capital gain (loss)"),
    "10a": ("2048", "Total gain under IRC Section 1231"),
    "10b": ("2052", "Total loss under IRC Section 1231"),
    "12": ("3001", "Expense deduction for recovery property (Section 179)"),
    "13a": ("3005", "Cash contributions"),
    "13c": ("3011", "Investment interest expense"),
}
CA_COLUMNS = [("federal", "(b) federal"), ("adjustment", "(c) California adjustment"),
              ("total", "(d) total using California law"), ("ca_source", "(e) California source")]
for _line, (_first, _label) in CA_LINES.items():
    for _i, (_col, _col_label) in enumerate(CA_COLUMNS[: 3 if _line == "13a" else 4]):
        CA_K1[f"line_{_line}_{_col}"] = (_ca(int(_first) + _i), f"{_line} {_label}, {_col_label}")
# Limited partner, individual, not foreign, not a CA resident, no built-in gain.
CA_K1_CHECKS = {_ca("1016 RB"): "/1", _ca("1017 RB"): "/0", _ca("1020 RB"): "/1",
                _ca("2004 RB"): "/1", _ca("2005 RB"): "/1"}

# ------------------------------------------------------------- New York IT-204-IP

NY_K1 = {
    "partnership_name": ("partnername", "Partnership's name"),
    "partnership_ein": ("partner ein", "Partnership's EIN"),
    "business_allocation_pct": ("c dollars", "C Business allocation percentage"),
    "partner_name": ("partner's name", "Partner's name"),
    "partner_tin": ("partners id", "Partner's identifying number"),
    "partner_address": ("partners address", "Partner's address"),
    "partner_city": ("partners city", "Partner's city"),
    "partner_state": ("partners state", "Partner's state"),
    "partner_zip": ("partners zipcode", "Partner's ZIP code"),
    "profit_pct_begin": ("h1b dollars", "H1 Profit % beginning"),
    "profit_pct_end": ("h1e dollars", "H1 Profit % ending"),
    "loss_pct_begin": ("h2b dollars", "H2 Loss % beginning"),
    "loss_pct_end": ("h2e dollars", "H2 Loss % ending"),
    "capital_pct_begin": ("h3b dollars", "H3 Capital % beginning"),
    "capital_pct_end": ("h3e dollars", "H3 Capital % ending"),
    "liab_nonrecourse_end": ("i1", "I1 Nonrecourse"),
    "liab_qualified_end": ("i2", "I2 Qualified nonrecourse financing"),
    "liab_recourse_end": ("i3", "I3 Recourse"),
    "capital_begin": ("j1", "J1 Beginning capital account"),
    "capital_contributed": ("j2", "J2 Capital contributed during the year, cash"),
    "capital_net_income": ("j4", "J4 Current year increase (decrease)"),
    "capital_withdrawals": ("j5", "J5 Withdrawals and distributions, cash"),
    "capital_end": ("j7", "J7 Ending capital account"),
    "line_13_identify": ("13 Identify", "13 Other deductions, identify"),
}
NY_LINES = {
    "1": "Ordinary business income (loss)", "2": "Net rental real estate income (loss)",
    "5": "Interest income", "6": "Ordinary dividends", "7": "Royalties",
    "8": "Net short-term capital gain (loss)", "9": "Net long-term capital gain (loss)",
    "10": "Net section 1231 gain (loss)", "12": "Section 179 deduction", "13": "Other deductions",
    "16": "Tax-exempt income and nondeductible expenses", "17": "Distributions, cash and marketable securities",
}
for _line, _label in NY_LINES.items():
    NY_K1[f"line_{_line}_federal"] = (f"b{_line} amount", f"{_line} {_label}, federal K-1 amount")
    NY_K1[f"line_{_line}_ny"] = (f"c{_line} amount", f"{_line} {_label}, New York State amount")
# Limited partner, individual, did not sell interest, tax basis, NYS nonresident.
NY_K1_CHECKS = {"d": "/LLP/LLC", "e": "/ind", "g": "/Nein", "8": "/tax basis", "k7": "/Ja"}

FORMS = {
    "federal_k1": ("federal_k1_1065.pdf", FEDERAL_K1, FEDERAL_K1_CHECKS),
    "federal_k3": ("federal_k3_1065.pdf", None, K3_CHECKS),  # map built by k3_map()
    "ca_k1": ("ca_k1_565.pdf", CA_K1, CA_K1_CHECKS),
    "ny_k1": ("ny_it204ip.pdf", NY_K1, NY_K1_CHECKS),
}


def field_map(form_type):
    return k3_map() if form_type == "federal_k3" else FORMS[form_type][1]


def fill(form_type, values, extra=None):
    """Fill a blank form and flatten it, so values are drawn on the page like a printed K-1.

    values: {key: text} using the form's field map. extra: {pdf_field_name: text}.
    """
    filename, _, checks = FORMS[form_type]
    fmap = field_map(form_type)
    by_field = {fmap[key][0]: text for key, text in values.items()}
    by_field.update(extra or {})
    by_field.update(checks)

    writer = PdfWriter(clone_from=BLANK / filename)
    writer._root_object["/AcroForm"].pop("/XFA", None)  # XFA layer would override the values
    seen = set()
    for page in writer.pages:
        for ref in page.get("/Annots") or []:
            annot = ref.get_object()
            if annot.get("/Subtype") != "/Widget":
                continue
            owner = annot if "/T" in annot else annot["/Parent"].get_object()
            name = str(owner["/T"])
            seen.add(name)
            # Some boxes are stored upside down, which misplaces the flattened mark.
            x0, y0, x1, y1 = (float(v) for v in annot["/Rect"])
            annot[NameObject("/Rect")] = ArrayObject(
                FloatObject(v) for v in (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
            # Short boxes: shrink the font so commas and parentheses are not clipped.
            height = abs(y1 - y0)
            if height < 11.5 and isinstance(by_field.get(name), str) and owner.get("/FT") == "/Tx":
                by_field[name] = (by_field[name], "", round(height * 0.75, 1))
        writer.update_page_form_field_values(page, by_field, auto_regenerate=False, flatten=True)
    missing = set(by_field) - seen
    if missing:
        raise KeyError(f"{form_type}: fields not on the form: {sorted(missing)}")
    writer.remove_annotations(subtypes="/Widget")
    del writer._root_object["/AcroForm"]
    return writer
