"""Calls to the Unsiloed API: Split and Extract. Each is a submit followed by polling.

Everything that knows the shape of Unsiloed's requests and responses lives here.
Raw results are saved on disk, so running the same file with the same setup
again costs nothing.
"""
import hashlib
import json
import os
import time

import httpx

from . import practice, settings

REAL = "https://prod.visionapi.unsiloed.ai"
BASE = os.environ.get("XTRACT_UNSILOED_URL", REAL)  # tests point this at a local stand-in
POLL_SECONDS = 2
GIVE_UP_SECONDS = 15 * 60
CACHE = settings.FOLDER / "cache"


class UnsiloedError(Exception):
    """A problem with a message that can be shown to the user as is."""


def _detail(response):
    try:
        body = response.json()
    except ValueError:
        return response.text[:200]
    detail = body.get("detail") or (body.get("error") or {}).get("message") or body
    return detail if isinstance(detail, str) else json.dumps(detail)[:200]


def _request(method, path, key, **kwargs):
    for attempt in range(4):
        try:
            response = httpx.request(method, BASE + path, headers={"api-key": key}, timeout=120, **kwargs)
        except httpx.HTTPError:
            raise UnsiloedError("Couldn't reach Unsiloed. Check your internet connection and try again.")
        # busy or rate limited: Unsiloed says how long to wait
        if response.status_code in (429, 503) and attempt < 3:
            time.sleep(min(60, float(response.headers.get("Retry-After", 5))))
            continue
        break
    if response.status_code in (401, 403):
        raise UnsiloedError("Unsiloed didn't accept the API key. Change it in Setup.")
    if response.status_code == 402:
        raise UnsiloedError("Your Unsiloed account is out of credits.")
    if response.status_code == 429:
        raise UnsiloedError("Unsiloed is limiting how fast this account can send requests. Wait a minute and try again.")
    if response.status_code >= 400:
        raise UnsiloedError(f"Unsiloed returned an error ({response.status_code}): {_detail(response)}")
    return response.json()


def _wait(path, key):
    deadline = time.time() + GIVE_UP_SECONDS
    while time.time() < deadline:
        job = _request("GET", path, key)
        if job["status"] in ("completed", "review"):
            return job["result"]
        if job["status"] == "failed":
            raise UnsiloedError(f"Unsiloed couldn't process the file: {job.get('error') or 'no reason given'}")
        time.sleep(POLL_SECONDS)
    raise UnsiloedError("Unsiloed is taking too long. Try again later.")


def _saved(fingerprint, run):
    """The saved result for this exact request, or run it and save the result."""
    digest = hashlib.sha256(json.dumps([BASE, fingerprint], sort_keys=True).encode()).hexdigest()
    file = CACHE / f"{digest}.json"
    if file.exists():
        return json.loads(file.read_text())
    result = run()
    CACHE.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(result))
    return result


def split(key, name, pdf, categories, practicing=False):
    """Which pages belong to which category: [{category, pages, confidence}]."""
    def run():
        job = _request("POST", "/splitter", key,
                       files={"file": (name, pdf, "application/pdf")}, data={"categories": json.dumps(categories)})
        return _wait(f"/splitter/{job['job_id']}", key)

    if practicing:
        time.sleep(practice.SECONDS)
        result = practice.split(pdf, categories)
    else:
        result = _saved(["split", hashlib.sha256(pdf).hexdigest(), categories], run)
    groups = []
    for file in result["files"]:
        # the docs don't list "pages" or "category", but the real response has them
        if "pages" not in file:
            raise UnsiloedError("Unsiloed's Split result didn't say which pages are in each file, so the packet can't be divided.")
        category = file.get("category") or file["name"].removesuffix(".pdf")
        groups.append({"category": category, "pages": file["pages"], "confidence": file.get("confidence_score") or 0})
    return groups


def extract(key, name, pdf, schema, packet_id, pages, practicing=False):
    """The schema's fields read from one form: {field key: {value, grounding_score, extraction_score, page}}.

    packet_id and pages say which form this is, for the saved results.
    """
    def run():
        job = _request("POST", "/v2/extract", key, files={"pdf_file": (name, pdf, "application/pdf")},
                       data={"schema_data": json.dumps(schema), "enable_citations": "true", "mode": "basic"})
        return _wait(f"/extract/{job['job_id']}", key)

    if practicing:
        time.sleep(practice.SECONDS)
        result = practice.extract(packet_id, pages, schema)
    else:
        result = _saved(["extract", [packet_id, pages], schema], run)
    fields = {}
    for field_key in schema["properties"]:
        entry = result.get(field_key) or {}
        score = entry.get("score") or {}
        if not isinstance(score, dict):  # one docs page shows a single number instead of the two scores
            score = {"grounding_score": score, "extraction_score": score}
        fields[field_key] = {
            "value": entry.get("value"),
            "grounding_score": score.get("grounding_score") or 0,
            "extraction_score": score.get("extraction_score") or 0,
            "page": (entry.get("citation") or {}).get("page"),
        }
    return fields
