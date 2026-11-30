"""Generate one sample client: fake but consistent data, an answer key, filled forms, one merged packet.

The data is generated first and the forms are filled from it, so the answer key
is correct by construction. Nothing here is real taxpayer data.

Usage: python test_data/generator/make_client.py [seed] [--name NAME] [--only PARTNERSHIP] [--skip FORM_TYPE ...]
Output: test_data/clients/client_<seed>/packet.pdf, answer_key.json, forms/*.pdf
"""
import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from pypdf import PdfWriter  # noqa: E402

from forms import CA_PCT_DECIMALS, K3_TAXES_PAID_CHECK, field_map, fill  # noqa: E402

ROOT = Path(__file__).parent.parent  # test_data/

PARTNER = {"name": "Jordan A. Whitfield", "tin": "XXX-XX-4821",
           "address": "18 Sample Lane", "city": "Naples", "state": "FL", "zip": "34102"}

# ranges: (low, high) dollars for the partner's share. states: {state: % of business income sourced there}.
PARTNERSHIPS = [
    {"id": "harborline", "name": "Harborline Real Estate Fund III, LP", "ein": "89-4410372",
     "address": "400 Example Plaza, Suite 1200", "city": "San Francisco", "state": "CA", "zip": "94105",
     "pct": 1.25, "states": {"ca": 100.0}, "foreign": None, "deduction_code": "H",
     "ranges": {"box_2": (-60000, 90000), "box_5": (300, 4000), "box_9a": (1000, 40000),
                "box_10": (5000, 120000), "box_13": (500, 6000)},
     "liabilities": {"nonrecourse": (50000, 400000), "qualified": (200000, 900000)}},
    {"id": "hudson_row", "name": "Hudson Row Hospitality Partners, LP", "ein": "79-2085516",
     "address": "75 Placeholder Street, 9th Floor", "city": "New York", "state": "NY", "zip": "10013",
     "pct": 3.5, "states": {"ny": 85.0}, "foreign": None, "deduction_code": "A",
     "ranges": {"box_1": (-40000, 150000), "box_5": (100, 2500), "box_10": (-15000, 30000),
                "box_12": (2000, 25000), "box_13": (200, 3000), "box_17": (-4000, 4000), "box_18": (300, 5000)},
     "liabilities": {"nonrecourse": (20000, 150000), "recourse": (5000, 60000)}},
    {"id": "cedar_ridge", "name": "Cedar Ridge Energy Partners, LP", "ein": "69-3317420",
     "address": "2200 Demo Parkway", "city": "Houston", "state": "TX", "zip": "77002",
     "pct": 0.75, "states": {"ca": 22.0, "ny": 15.0}, "foreign": ("UK", 0.30), "deduction_code": "H",
     "ranges": {"box_1": (20000, 200000), "box_5": (500, 8000), "box_6a": (2000, 30000), "box_7": (1000, 25000),
                "box_8": (-8000, 12000), "box_9a": (-5000, 60000), "box_13": (300, 5000)},
     "liabilities": {"nonrecourse": (10000, 120000)}},
]

INCOME = ["box_1", "box_2", "box_5", "box_6a", "box_7", "box_8", "box_9a", "box_10"]
REDUCTIONS = ["box_12", "box_13", "box_18", "box_21"]
PCT_KEYS = [f"{n}_pct_{w}" for n in ("profit", "loss", "capital") for w in ("begin", "end")]


def federal_values(p, rng):
    """The partner's federal K-1 amounts, built so the totals reconcile."""
    v = {key: rng.randint(lo, hi) for key, (lo, hi) in p["ranges"].items()}
    v["box_13_code"] = p["deduction_code"]
    if "box_6a" in v:
        v["box_6b"] = round(v["box_6a"] * rng.uniform(0.5, 0.9))  # qualified is part of ordinary
    if "box_17" in v:
        v["box_17_code"] = "A"
    if "box_18" in v:
        v["box_18_code"] = "C"
    if p["foreign"]:
        v["box_21"] = round(v["box_6a"] * p["foreign"][1] * 0.15)  # 15% withheld on foreign dividends
    v["box_19_code"], v["box_19"] = "A", rng.randint(1000, 60000)
    portfolio = v.get("box_5", 0) + v.get("box_6a", 0) + v.get("box_7", 0)
    v["box_20a_code"], v["box_20a"] = "A", portfolio  # investment income
    v["box_20b_code"], v["box_20b"] = "B", rng.randint(50, max(100, portfolio // 10))  # investment expenses

    net = sum(v.get(k, 0) for k in INCOME) - sum(v.get(k, 0) for k in REDUCTIONS)
    v["capital_begin"] = rng.randint(150000, 900000)
    v["capital_contributed"] = rng.choice([0, rng.randint(10000, 100000)])
    v["capital_net_income"] = net
    v["capital_withdrawals"] = v["box_19"]
    v["capital_end"] = v["capital_begin"] + v["capital_contributed"] + net - v["box_19"]
    for kind, (lo, hi) in p["liabilities"].items():
        v[f"liab_{kind}_begin"] = rng.randint(lo, hi)
        v[f"liab_{kind}_end"] = rng.randint(lo, hi)
    for key in PCT_KEYS:
        v[key] = p["pct"]
    return {k: val for k, val in v.items() if val != 0}


def k3_values(p, fed, rng):
    """K-3 Parts II and III, tied to the K-1 boxes: gross income and deductions by source,
    assets for interest apportionment, and foreign taxes."""
    code, share = p["foreign"] or (None, 0)
    v, gross, deductions = {}, defaultdict(int), defaultdict(int)

    def income(line, amount, column, foreign=False):
        abroad = round(amount * share) if foreign else 0
        for letter, country, col, part in [("A", "US" if column == "us_source" else "XX", column, amount - abroad),
                                           ("B", code, "passive", abroad)]:
            if part:
                v.update({f"line_{line}_{letter}_country": country, f"line_{line}_{letter}_{col}": part,
                          f"line_{line}_{letter}_total": part})
                gross[col] += part
                gross["total"] += part

    def deduction(line, amount, column):
        if amount:
            v.update({f"line_{line}_{column}": amount, f"line_{line}_total": amount})
            deductions[column] += amount
            deductions["total"] += amount

    # Gross amounts are invented, then expenses are set so gross minus expenses equals the K-1 box.
    if "box_1" in fed:
        sales = round(abs(fed["box_1"]) * rng.uniform(4, 9))
        income("1", sales, "us_source")
        deduction("25", sales - fed["box_1"], "us_source")
    if "box_2" in fed:
        rents = round(abs(fed["box_2"]) * rng.uniform(3, 6))
        income("3", rents, "us_source")
        depreciation = round((rents - fed["box_2"]) * 0.4)
        deduction("33", depreciation, "us_source")
        deduction("34", rents - fed["box_2"] - depreciation, "us_source")
    income("6", fed.get("box_5", 0), "us_source", foreign=True)
    income("7", fed.get("box_6a", 0) - fed.get("box_6b", 0), "us_source", foreign=True)  # line 7 excludes qualified
    income("8", fed.get("box_6b", 0), "us_source", foreign=True)
    income("10", fed.get("box_7", 0), "us_source")
    # Gains go in Section 1, losses in Section 2 as positive numbers.
    for box, gain_line, loss_line, column in [("box_8", "11", "27", "by_partner"), ("box_9a", "12", "28", "by_partner"),
                                              ("box_10", "15", "30", "us_source")]:
        amount = fed.get(box, 0)
        if amount > 0:
            income(gain_line, amount, column)
        else:
            deduction(loss_line, -amount, column)
    deduction("37", fed.get("box_12", 0), "us_source")
    if fed["box_13_code"] == "A":
        deduction("38", fed["box_13"], "us_source")
    else:
        deduction("42", fed["box_13"], "by_partner")
    for column in sorted(set(gross) | set(deductions)):
        v[f"line_24_{column}"] = gross[column]
        v[f"line_54_{column}"] = deductions[column]
        v[f"line_55_{column}"] = gross[column] - deductions[column]

    # Part III Section 2: the partner's share of average assets, with a slice held abroad.
    assets = round((fed["capital_begin"] + fed["capital_end"]) / 2)
    abroad = round(assets * share / 4)
    for line in ["1", "6a"] + (["6c"] if fed["box_13_code"] == "H" else []):
        v.update({f"p3s2_line_{line}_us_source": assets - abroad, f"p3s2_line_{line}_passive": abroad,
                  f"p3s2_line_{line}_total": assets})

    # Part III Section 4: foreign taxes, equal to K-1 box 21.
    if code:
        v.update({"p3s4_line_1A_country": code, "p3s4_line_1A_type_of_tax": "WHTD",
                  "p3s4_line_1A_passive_foreign": fed["box_21"], "p3s4_line_1A_total": fed["box_21"]})
    return {k: val for k, val in v.items() if val != 0}


CA_FROM = {"1": "box_1", "2": "box_2", "5": "box_5", "6": "box_6a", "7": "box_7",
           "8": "box_8", "9": "box_9a", "12": "box_12"}
NY_FROM = {"1": "box_1", "2": "box_2", "5": "box_5", "6": "box_6a", "7": "box_7", "8": "box_8",
           "9": "box_9a", "10": "box_10", "12": "box_12", "13": "box_13", "16": "box_18", "17": "box_19"}
SHARED = ["capital_begin", "capital_contributed", "capital_net_income", "capital_withdrawals", "capital_end"]


def ca_values(p, fed, rng):
    """California K-1: federal amounts, state adjustments, and the share sourced to California."""
    lines = {line: fed[box] for line, box in CA_FROM.items() if box in fed}
    if "box_10" in fed:
        lines["10a" if fed["box_10"] > 0 else "10b"] = abs(fed["box_10"])
    lines["13a" if fed["box_13_code"] == "A" else "13c"] = fed["box_13"]
    v = {}
    for line, amount in lines.items():
        business = line in ("1", "2", "10a", "10b", "12")
        adjustment = rng.randint(-3000, 3000) if line in ("1", "2") else 0  # depreciation difference
        v[f"line_{line}_federal"] = amount
        v[f"line_{line}_adjustment"] = adjustment
        v[f"line_{line}_total"] = amount + adjustment
        if business:
            v[f"line_{line}_ca_source"] = round((amount + adjustment) * p["states"]["ca"] / 100)
    v.update({k: fed[k] for k in SHARED + PCT_KEYS if k in fed})
    v.update({k: val for k, val in fed.items() if k.startswith("liab_")})
    return {k: val for k, val in v.items() if val != 0}


def ny_values(p, fed):
    """New York IT-204-IP: federal amounts and the share allocated to New York."""
    v = {"business_allocation_pct": p["states"]["ny"]}
    for line, box in NY_FROM.items():
        if box in fed:
            v[f"line_{line}_federal"] = fed[box]
            if line in ("1", "2", "10", "12"):
                v[f"line_{line}_ny"] = round(fed[box] * p["states"]["ny"] / 100)
    v["line_13_identify"] = "Cash contributions" if fed["box_13_code"] == "A" else "Investment interest expense"
    v.update({k: fed[k] for k in SHARED + PCT_KEYS if k in fed})
    v.update({k: val for k, val in fed.items() if k.startswith("liab_") and k.endswith("_end")})
    return {k: val for k, val in v.items() if val != 0}


def identity(p, form_type):
    """Names, addresses and tax IDs, in the layout each form uses."""
    if form_type in ("federal_k1", "federal_k3"):
        block = lambda who: f"{who['name']}\n{who['address']}\n{who['city']}, {who['state']} {who['zip']}"
        v = {"partnership_ein": p["ein"], "partnership_name_address": block(p),
             "partner_tin": PARTNER["tin"], "partner_name_address": block(PARTNER)}
        if form_type == "federal_k1":
            v.update({"irs_center": "E-FILE", "partner_entity_type": "Individual"})
        return v
    v = {"partnership_name": p["name"], "partnership_ein": p["ein"], "partner_name": PARTNER["name"],
         "partner_tin": PARTNER["tin"], "partner_address": PARTNER["address"], "partner_city": PARTNER["city"],
         "partner_state": PARTNER["state"], "partner_zip": PARTNER["zip"]}
    if form_type == "ca_k1":
        v.update({"partnership_address": p["address"], "partnership_city": p["city"],
                  "partnership_state": p["state"], "partnership_zip": p["zip"]})
    return v


def printed(key, value, form_type):
    """The text as it appears on the form."""
    if isinstance(value, str):
        return value
    if "_pct" in key:
        return f"{value:g}" if form_type == "federal_k1" else f"{value:.4f}"
    return f"({-value:,})" if value < 0 else f"{value:,}"


def build_document(p, form_type, values):
    values = {**identity(p, form_type), **values}
    texts = {key: printed(key, value, form_type) for key, value in values.items()}
    extra = {}
    if form_type == "ca_k1":  # percentage split across two boxes: "1" and "2500"
        for key, decimals_field in CA_PCT_DECIMALS.items():
            texts[key], extra[decimals_field] = texts[key].split(".")
        texts["capital_withdrawals"] = "   " + texts["capital_withdrawals"]  # clear the printed "("
    if form_type == "federal_k3":  # name and ID repeat in the header of every page
        if p["foreign"]:
            extra.update(K3_TAXES_PAID_CHECK)
        for page in range(2, 22):
            for i, text in enumerate([p["name"], p["ein"], PARTNER["name"], PARTNER["tin"]], start=1):
                extra[f"f{page}_0{i}[0]"] = text
    labels = field_map(form_type)
    fields = [{"key": key, "label": labels[key][1], "value": value, "printed": printed(key, value, form_type)}
              for key, value in values.items()]
    return fill(form_type, texts, extra), fields


def main(seed, name=None, only=None, skip=()):
    """only: keep one partnership (its id). skip: form types to leave out.
    All values are still generated, so a smaller client has the same numbers as the full one."""
    rng = random.Random(seed)
    out_dir = ROOT / "clients" / (name or f"client_{seed:03d}")
    (out_dir / "forms").mkdir(parents=True, exist_ok=True)

    packet, documents, page = PdfWriter(), [], 1
    for p in PARTNERSHIPS:
        fed = federal_values(p, rng)
        forms = [("federal_k1", fed), ("federal_k3", k3_values(p, fed, rng))]
        if "ca" in p["states"]:
            forms.append(("ca_k1", ca_values(p, fed, rng)))
        if "ny" in p["states"]:
            forms.append(("ny_k1", ny_values(p, fed)))
        for form_type, values in forms:
            if (only and p["id"] != only) or form_type in skip:
                continue
            pdf, fields = build_document(p, form_type, values)
            name = f"{len(documents) + 1:02d}_{p['id']}_{form_type}.pdf"
            pdf.write(out_dir / "forms" / name)
            packet.append(out_dir / "forms" / name)
            pages = len(pdf.pages)
            documents.append({"file": f"forms/{name}", "form_type": form_type, "partnership": p["name"],
                              "ein": p["ein"], "packet_pages": [page, page + pages - 1], "fields": fields})
            page += pages
    packet.write(out_dir / "packet.pdf")

    # Client rollup: each dollar amount summed across partnerships, per form type.
    rollup = {}
    for doc in documents:
        totals = rollup.setdefault(doc["form_type"], {})
        for f in doc["fields"]:
            if isinstance(f["value"], int):
                totals[f["key"]] = totals.get(f["key"], 0) + f["value"]

    key = {"seed": seed, "partner": PARTNER, "pages": page - 1, "documents": documents, "rollup": rollup}
    (out_dir / "answer_key.json").write_text(json.dumps(key, indent=2))
    n = sum(len(d["fields"]) for d in documents)
    print(f"{out_dir.relative_to(ROOT.parent)}: {len(documents)} forms, {page - 1} pages, {n} fields")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("seed", type=int, nargs="?", default=1)
    parser.add_argument("--name", help="output folder name, default client_<seed>")
    parser.add_argument("--only", choices=[p["id"] for p in PARTNERSHIPS], help="keep one partnership")
    parser.add_argument("--skip", nargs="*", default=[], help="form types to leave out, e.g. federal_k3")
    args = parser.parse_args()
    main(args.seed, args.name, args.only, args.skip)
