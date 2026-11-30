# xtract

A desktop app for Windows and Mac. Give it a partnership tax packet (K-1, K-3, state K-1) and get back an Excel workbook where every value is color-coded by confidence. A reviewer checks the few uncertain fields instead of all of them.

Built on the [Unsiloed AI](https://www.unsiloed.ai/docs) document API. Status: works against the real Unsiloed API on the sample federal, California and New York K-1s. The K-3 setup is not verified yet.

Run it from source with [uv](https://docs.astral.sh/uv/):

```bash
uv run xtract
```

Or build the double-clickable app (`dist/xtract.app` on Mac, `dist/xtract.exe` on Windows):

```bash
uv run python packaging/build.py
```

## Why

OCR tools can pull numbers out of a K-1, but without a trustworthy confidence score per field, a consultant still reviews every number by hand. This project tests whether per-field confidence can shrink that review to the fields that need it.

## How it works

```mermaid
flowchart LR
  S[Setup<br/>form types and schemas] --> A[Desktop app]
  P[PDF packet<br/>K-1, K-3, state K-1] --> A
  A <--> D[Unsiloed Split<br/>which pages are which form]
  A <--> E[Unsiloed Extract<br/>value, scores, page]
  A --> F[Excel workbook<br/>color-coded by confidence]
```

1. **Set up form types.** List the forms a packet can contain, each with a name and a description. This is what Split uses to tell the forms apart.
2. **Set up a schema per form type.** List the fields to pull from that form. This is what Extract uses.
3. **Submit a packet.** Pick a PDF. One PDF is one client's packet, with K-1s from several partnerships.
4. **Split.** Unsiloed finds which pages belong to which form type.
5. **Extract.** Unsiloed pulls each form's fields. Every field comes back with two scores and the page it came from.
6. **Get the Excel.** The app builds the workbook and shows a summary, such as "212 fields: 190 green, 17 yellow, 5 red".

The setup is saved, so steps 1 and 2 are done once. The app ships with the K-1 setup already filled in.

There is no server. The app calls Unsiloed directly with your own API key, which stays on your computer. Results are saved there too, so running the same packet with the same setup again uses no credits.

To try it without a key or credits, turn on **Practice mode** in the top bar. It answers from built-in sample results, and it's on by default until a key is saved.

## What the app sends to Unsiloed

Both steps are asynchronous, so each is a submit followed by polling.

```
Split    POST /splitter            the packet + categories            <- your form types
           categories: [ { "name": "federal_k1", "description": "Schedule K-1 (Form 1065)..." } ]
         GET  /splitter/{job_id}
           files: [ { "category": "federal_k1", "pages": [1], "url": "https://..." } ]

Extract  POST /v2/extract          one form + schema_data             <- your schema for that form type
           schema_data: { "box_1": { "type": "number", "description": "Part III box 1" } }
         GET  /extract/{job_id}
           box_1: { "value": 125000,
                    "score": { "grounding_score": 0.98, "extraction_score": 0.98 },
                    "citation": { "page": 1, "bbox": [411, 84, 446, 98] } }
```

## The Excel

One sheet per form, plus a client rollup sheet that sums each box across partnerships. A total takes the color of its least confident part.

| Column | Example |
|---|---|
| Field | Box 1 Ordinary business income |
| Value | 125,000 (cell filled green, yellow, or red) |
| Confidence | 0.98 |
| Where to check | Federal K-1, page 1 |

Unsiloed returns two scores per field. The app colors by the lower one. In testing, a misread value scored 0.98 on one score and 0.41 on the other, so using the lower one is what gets it flagged.
