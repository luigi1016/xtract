"""A local stand-in for the Unsiloed API, for testing the real HTTP code without spending credits.

It answers the same four endpoints in the same shapes, with the results practice
mode uses. (To just try the app without credits, use the app's practice mode.)

    uv run python tests/stub_unsiloed.py
    XTRACT_UNSILOED_URL=http://127.0.0.1:8766 uv run xtract

An API key of "bad" is rejected, and "broke" is out of credits.
"""
import json
import time
import uuid

import pypdfium2 as pdfium
import uvicorn
from fastapi import FastAPI, Form, Header, HTTPException, UploadFile

from xtract import practice

JOB_SECONDS = 1.5

app = FastAPI()
jobs = {}


def check(key):
    if key == "bad":
        raise HTTPException(401, "Invalid API key")
    if key == "broke":
        raise HTTPException(402, "Insufficient credits")


def start(result):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"ready": time.time() + JOB_SECONDS, "result": result}
    return job_id


def status(job_id):
    if job_id not in jobs:
        raise HTTPException(404, "Job not found")
    job = jobs[job_id]
    done = time.time() >= job["ready"]
    return {"job_id": job_id, "status": "completed" if done else "processing",
            "result": job["result"] if done else None, "error": None}


@app.post("/splitter")
async def split(file: UploadFile, categories: str = Form(...), api_key: str = Header(...)):
    check(api_key)
    result = practice.split(await file.read(), json.loads(categories))
    return {"job_id": start(result), "status": "processing", "quota_remaining": 1000}


@app.get("/splitter/{job_id}")
def split_status(job_id: str, api_key: str = Header(...)):
    check(api_key)
    return status(job_id)


@app.post("/v2/extract")
async def extract(pdf_file: UploadFile, schema_data: str = Form(...), api_key: str = Header(...)):
    check(api_key)
    schema = json.loads(schema_data)
    keys = set(schema["properties"])
    text = pdfium.PdfDocument(await pdf_file.read())[0].get_textpage().get_text_range()
    rough = not text.strip()  # the rough scan is a picture with no text
    # all this endpoint gets is the form's own pages, so find the answer-key form it is:
    # the form type with the most matching fields, then the EIN printed on page 1
    docs = practice.documents("client_002") if rough else practice.documents("client_001") + practice.documents("client_002")
    form_type = max(docs, key=lambda d: len(keys & {f["key"] for f in d["fields"]}))["form_type"]
    docs = [d for d in docs if d["form_type"] == form_type]
    doc = next((d for d in docs if d["ein"] in text), docs[0])
    result = practice.fields(doc, rough, schema)
    return {"job_id": start(result), "status": "queued", "message": "PDF citation processing started", "quota_remaining": 1000}


@app.get("/extract/{job_id}")
def extract_status(job_id: str, api_key: str = Header(...)):
    check(api_key)
    return status(job_id)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8766, log_level="warning")
