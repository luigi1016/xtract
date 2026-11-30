"""The local endpoints the page calls."""
import io
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import pypdfium2 as pdfium
from fastapi import Body, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles

from . import pipeline, practice, settings, unsiloed

# what Unsiloed's playground charges per page; the docs don't publish per-step prices
SPLIT_CREDITS, EXTRACT_CREDITS = 10, 40

# where the Excel files are saved
OUTPUT = settings.FOLDER / "output" if "XTRACT_HOME" in os.environ else Path.home() / "Documents" / "xtract"

SAMPLES = {
    "clean": ("Clean, 10 pages", practice.CLIENTS / "client_002" / "packet.pdf"),
    "rough": ("Rough scan, 10 pages", practice.CLIENTS / "client_002" / "packet_heavy.pdf"),
    "three": ("Three partnerships, 84 pages", practice.CLIENTS / "client_001" / "packet.pdf"),
}

app = FastAPI()
uploads = Path(tempfile.mkdtemp(prefix="xtract-"))
packets = {  # PDFs that can be run: the samples, plus anything the user picks
    sample: {"path": path, "name": path.name, "pages": len(pdfium.PdfDocument(path))}
    for sample, (_, path) in SAMPLES.items() if path.exists()
}
runs = {}


@app.get("/api/state")
def state():
    s = settings.load()
    return {
        "has_key": bool(s["api_key"]),
        "practice": s["practice"],
        "key_ending": s["api_key"][-4:] if len(s["api_key"]) >= 8 else "",  # enough to tell which key is saved
        "key_file": str(settings.FILE),
        "form_types": s["form_types"],
        "samples": [{"id": k, "label": SAMPLES[k][0], "name": p["name"], "pages": p["pages"], "path": str(p["path"])}
                    for k, p in packets.items() if k in SAMPLES],
        "credits": {"split": SPLIT_CREDITS, "extract": EXTRACT_CREDITS},
        "test_server": unsiloed.BASE != unsiloed.REAL,
    }


@app.post("/api/key")
def set_key(body: dict = Body(...)):
    key = body.get("key", "").strip()
    if not key:
        raise HTTPException(400, "Enter your API key")
    s = settings.load()
    s["api_key"] = key
    s["practice"] = False  # saving a key means they want the real thing
    settings.save(s)
    return {"has_key": True}


@app.post("/api/practice")
def set_practice(body: dict = Body(...)):
    s = settings.load()
    if not body.get("on") and not s["api_key"]:
        raise HTTPException(400, "Add your API key to turn practice mode off.")
    s["practice"] = bool(body.get("on"))
    settings.save(s)
    return {"practice": s["practice"]}


@app.put("/api/form-types")
def set_form_types(form_types: list = Body(...)):
    s = settings.load()
    s["form_types"] = form_types
    settings.save(s)
    return form_types


@app.post("/api/form-types/reset")
def reset_form_types():
    return set_form_types(settings.default_form_types())


@app.post("/api/packets")
async def add_packet(request: Request, name: str):
    """Takes the PDF the user picked (sent as the raw request body) and counts its pages."""
    packet_id = uuid.uuid4().hex[:8]
    path = uploads / packet_id / Path(name).name
    path.parent.mkdir()
    path.write_bytes(await request.body())
    try:
        pages = len(pdfium.PdfDocument(path))
    except pdfium.PdfiumError:
        raise HTTPException(400, "That file isn't a PDF this app can read.")
    packets[packet_id] = {"path": path, "name": path.name, "pages": pages}
    return {"id": packet_id, "name": path.name, "pages": pages}


@app.post("/api/runs")
def start_run(body: dict = Body(...)):
    packet = packets.get(body.get("packet"))
    if not packet:
        raise HTTPException(400, "Pick a packet first.")
    s = settings.load()
    if not s["form_types"]:
        raise HTTPException(400, "Add at least one form type in Setup first.")
    if not s["practice"] and not s["api_key"]:
        raise HTTPException(400, "Add your API key first.")
    if s["practice"] and body["packet"] not in SAMPLES:
        raise HTTPException(400, "Your own PDFs are unavailable in practice mode. Pick a sample packet.")
    run_id = uuid.uuid4().hex[:8]
    run = runs[run_id] = {
        "path": packet["path"], "file": packet["name"], "pages": packet["pages"], "status": "splitting",
        "practice": s["practice"],  # fixed for the whole run, even if the switch is flipped halfway
        # where the PDF lives, for samples. A file the user picked is a copy, so its original location isn't known
        "source": str(packet["path"]) if body["packet"] in SAMPLES else None,
    }
    pipeline.in_background(run, pipeline.split, s["api_key"], s["form_types"])
    return {"id": run_id}


def _run(run_id):
    if run_id not in runs:
        raise HTTPException(404, "Run not found")
    return runs[run_id]


@app.get("/api/runs/{run_id}")
def run_status(run_id: str):
    run = _run(run_id)
    status = run["status"]
    out = {"file": run["file"], "pages": run["pages"], "status": status, "practice": run["practice"]}
    if status == "error":
        out["error"] = run["error"]
    elif status == "review":
        out["groups"] = run["groups"]
    elif status != "splitting":
        out["forms"] = len(run["groups"])
    if status == "extracting":
        out |= {"done": run["done"], "current": run["current"]}
    if status == "done":
        colors = [f["color"] for g in run["groups"] for f in g["fields"]]
        out["summary"] = {c: colors.count(c) for c in ("green", "yellow", "red", "blank")}
        out |= {"excel": run["excel"].name, "folder": str(OUTPUT), "source": run["source"]}
    return out


@app.post("/api/runs/{run_id}/groups")
def confirm_groups(run_id: str, groups: list = Body(...)):
    """The split as the user confirmed it. Starts Extract on each group."""
    run = _run(run_id)
    s = settings.load()
    known = {f["id"] for f in s["form_types"]}
    groups = [{"form_type": g["form_type"], "pages": g["pages"]} for g in groups if g["form_type"] in known and g["pages"]]
    if not groups:
        raise HTTPException(400, "There's nothing to extract. Assign at least one group to a form type.")
    run.update(groups=groups, status="extracting", done=0, current=groups[0]["form_type"])
    pipeline.in_background(run, pipeline.extract, s["api_key"], s["form_types"], OUTPUT)
    return {"forms": len(groups)}


@app.post("/api/runs/{run_id}/open")
def open_excel(run_id: str, body: dict = Body(...)):
    """Opens the Excel, shows it in its folder, or opens the packet PDF the run used."""
    run = _run(run_id)
    what = body.get("what")
    return _show(run["path"] if what == "packet" else run.get("excel"), in_folder=what == "folder")


@app.post("/api/packets/{packet_id}/open")
def open_packet(packet_id: str):
    """Opens a sample packet, or a PDF the user picked, in the system's PDF viewer."""
    return _show(packets.get(packet_id, {}).get("path"))


def _show(file, in_folder=False):
    if not file or not file.exists():
        raise HTTPException(404, "That file is missing")
    if sys.platform == "darwin":
        subprocess.run(["open", "-R", file] if in_folder else ["open", file])
    elif sys.platform == "win32":
        subprocess.run(["explorer", f"/select,{file}"]) if in_folder else os.startfile(file)
    else:
        subprocess.run(["xdg-open", file.parent if in_folder else file])
    return {"opened": file.name}


@app.get("/api/runs/{run_id}/pages/{number}")
def page_image(run_id: str, number: int):
    run = _run(run_id)
    if not 1 <= number <= run["pages"]:
        raise HTTPException(404, "No such page")
    image = pdfium.PdfDocument(run["path"])[number - 1].render(scale=1.2).to_pil()
    png = io.BytesIO()
    image.save(png, "PNG")
    return Response(png.getvalue(), media_type="image/png", headers={"Cache-Control": "max-age=3600"})


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))
