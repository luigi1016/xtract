"""Checks a built app works: starts it without its window and does a practice run end to end.

    python packaging/smoke_test.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

DIST = Path(__file__).parent.parent / "dist"
APP = DIST / "xtract.exe" if sys.platform == "win32" else DIST / "xtract.app" / "Contents" / "MacOS" / "xtract"
URL = "http://127.0.0.1:8791"


def call(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(URL + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read())


def wait_for(run_id, status):
    for _ in range(60):
        run = call(f"/api/runs/{run_id}")
        if run["status"] == status:
            return run
        assert run["status"] != "error", run
        time.sleep(1)
    raise AssertionError(f"never reached {status}: {run}")


# a fresh settings folder: no key saved, so the app is in practice mode and can't call Unsiloed
env = os.environ | {"XTRACT_HOME": tempfile.mkdtemp()}
app = subprocess.Popen([str(APP), "--no-open", "--port", "8791"], env=env)
try:
    for _ in range(60):
        try:
            state = call("/api/state")
            break
        except OSError:
            time.sleep(1)
    assert state["practice"] and not state["has_key"], state
    assert len(state["samples"]) == 3 and len(state["form_types"]) == 4, state

    run_id = call("/api/runs", {"packet": "clean"})["id"]
    groups = wait_for(run_id, "review")["groups"]
    assert [len(g["pages"]) for g in groups] == [1, 4, 5], groups
    call(f"/api/runs/{run_id}/groups", groups)
    done = wait_for(run_id, "done")
    summary = done["summary"]
    assert summary["green"] + summary["yellow"] + summary["red"] == 104, summary
    assert (Path(done["folder"]) / done["excel"]).exists(), done
    print("ok:", done["excel"], summary)
finally:
    app.terminate()
