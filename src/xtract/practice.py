"""Practice mode: made-up Split and Extract results, in the shape Unsiloed returns them.

Lets someone try the app with no API key and no credits. For the sample packets
the values come from their answer keys, with invented scores. Any other PDF
comes back as one unsure group with blank fields.
"""
import functools
import hashlib
import io
import json
import random
import sys
from pathlib import Path

from pypdf import PdfReader

# the sample packets and their answer keys: bundled inside the packaged app, in the repo otherwise
if getattr(sys, "frozen", False):
    CLIENTS = Path(sys._MEIPASS) / "samples"
else:
    CLIENTS = Path(__file__).parents[2] / "test_data" / "clients"
PACKETS = {  # sample packet -> (the client whose answer key it matches, whether it's the rough scan)
    CLIENTS / "client_002" / "packet.pdf": ("client_002", False),
    CLIENTS / "client_002" / "packet_heavy.pdf": ("client_002", True),
    CLIENTS / "client_001" / "packet.pdf": ("client_001", False),
}
SECONDS = 1.2  # how long each practice step pretends to take, so the progress screen is visible


def documents(client):
    return json.loads((CLIENTS / client / "answer_key.json").read_text())["documents"]


def _pages(doc):
    first, last = doc["packet_pages"]
    return range(first, last + 1)


@functools.cache
def _known():
    return {hashlib.sha256(path.read_bytes()).hexdigest(): match for path, match in PACKETS.items() if path.exists()}


def split(pdf, categories):
    """A Split result for the packet."""
    match = _known().get(hashlib.sha256(pdf).hexdigest())
    groups = {}
    if match:
        for doc in documents(match[0]):  # split by category: every form of one type lands in the same file
            groups.setdefault(doc["form_type"], []).extend(_pages(doc))
    else:
        groups[categories[0]["name"]] = list(range(1, len(PdfReader(io.BytesIO(pdf)).pages) + 1))
    files = [{"name": f"{category}.pdf", "category": category, "pages": pages,
              "confidence_score": 0.9999 if match else 0.5} for category, pages in groups.items()]
    if match and match[1]:
        files[-1]["confidence_score"] = 0.58  # so the "not sure about this one" state can be seen
    return {"success": True, "message": f"Successfully split PDF into {len(files)} files", "files": files}


def extract(packet_id, pages, schema):
    """An Extract result for the form on these pages of a sample packet. Blank for anything else."""
    match = _known().get(packet_id)
    if not match:
        return fields(None, False, schema)
    doc = next((d for d in documents(match[0]) if pages[0] in _pages(d)), None)
    return fields(doc, match[1], schema)


def fields(doc, rough, schema):
    """The schema's fields for one answer-key form, with invented scores."""
    known = {f["key"]: f for f in doc["fields"]} if doc else {}
    result = {}
    for key in schema["properties"]:
        if key not in known:  # a box this form leaves empty; this is how Unsiloed reports one
            result[key] = {"value": None, "score": {"grounding_score": 0.0, "extraction_score": 0.97}, "citation": None}
            continue
        rng = random.Random(f"{rough}-{doc['file']}-{key}")
        r, green, yellow = rng.random(), *((0.75, 0.93) if rough else (0.90, 0.98))
        grounding = rng.uniform(0.95, 0.99) if r < green else rng.uniform(0.62, 0.89) if r < yellow else rng.uniform(0.20, 0.55)
        result[key] = {
            "value": known[key]["value"],
            "score": {"grounding_score": round(grounding, 2), "extraction_score": round(rng.uniform(0.96, 0.99), 2)},
            "citation": {"bbox": [0, 0, 10, 10], "page": 1, "page_width": 612, "page_height": 792},
        }
        if rough and doc["form_type"] == "federal_k1" and key == "box_13":
            # the real misread from the playground test on the heavy scan
            result[key]["value"] = 3881
            result[key]["score"] = {"grounding_score": 0.41, "extraction_score": 0.98}
    return result
