"""A run: split the packet, let the user confirm the split, extract each form, build the Excel.

The two steps run in the background and report progress by updating the run,
which the page polls.
"""
import hashlib
import io
import threading
import time
import traceback

from pypdf import PdfReader, PdfWriter

from . import unsiloed, workbook

GREEN, RED = 0.90, 0.60  # a field's confidence is the lower of its two scores


def in_background(run, step, *args):
    def work():
        try:
            step(run, *args)
        except unsiloed.UnsiloedError as error:
            run.update(status="error", error=str(error))
        except Exception as error:
            traceback.print_exc()
            run.update(status="error", error=f"Something went wrong: {error}")

    threading.Thread(target=work, daemon=True).start()


def split(run, key, form_types):
    """Asks Unsiloed which pages are which form type, then waits for the user to check it."""
    categories = [{"name": f["id"], "description": f"{f['name']}. {f['description']}".strip()} for f in form_types]
    known = {f["id"] for f in form_types}
    groups = unsiloed.split(key, run["file"], run["path"].read_bytes(), categories, run["practice"])
    run["groups"] = [
        {"form_type": g["category"] if g["category"] in known else "skip", "pages": g["pages"], "confidence": g["confidence"]}
        for g in groups if g["pages"]
    ]
    run["status"] = "review"


def _color(value, confidence):
    if value in (None, ""):
        return "blank"  # nothing was found for the field, which is normal for a box left empty
    return "green" if confidence >= GREEN else "red" if confidence < RED else "yellow"


def extract(run, key, form_types, output):
    """Extracts every confirmed group as its own form, then builds the Excel."""
    forms = {f["id"]: f for f in form_types}
    packet = run["path"].read_bytes()
    packet_id = hashlib.sha256(packet).hexdigest()
    reader = PdfReader(io.BytesIO(packet))

    for done, group in enumerate(run["groups"]):
        run.update(done=done, current=group["form_type"])
        form = forms[group["form_type"]]
        fields = [f for f in form["fields"] if f["key"]]
        pages = group["pages"]

        writer = PdfWriter()  # a PDF of just this form's pages
        for page in pages:
            writer.add_page(reader.pages[page - 1])
        pdf = io.BytesIO()
        writer.write(pdf)

        schema = {"type": "object", "required": [], "properties": {
            f["key"]: {
                "type": "number" if f["type"] == "number" else "string",
                "description": f"{f['name']}. {f['description']}" if f["description"] else f["name"],
            } for f in fields
        }}
        result = unsiloed.extract(key, f"{form['id']}.pdf", pdf.getvalue(), schema, packet_id, pages, run["practice"])

        group["fields"] = []
        for f in fields:
            found = result[f["key"]]
            confidence = min(found["grounding_score"], found["extraction_score"])
            # Unsiloed cites the page within the form it was sent; turn that back into the packet's page
            in_form = found["page"] if found["page"] and 1 <= found["page"] <= len(pages) else 1
            group["fields"].append({
                "key": f["key"], "name": f["name"], "value": found["value"], "confidence": confidence,
                "page": pages[in_form - 1], "color": _color(found["value"], confidence),
            })

    run["status"] = "building"
    label = " practice" if run["practice"] else ""  # so a practice Excel is never mistaken for a real one
    name = f"{run['file'].removesuffix('.pdf')}{label} {time.strftime('%Y-%m-%d %H%M%S')}.xlsx"
    run["excel"] = workbook.build(run["groups"], form_types, (GREEN, RED), output / name)
    run["status"] = "done"
