# xtract

Give it a partnership tax packet (K-1, K-3, state K-1) and get back an Excel workbook where every value is color-coded by confidence. A reviewer checks the few uncertain fields instead of all of them.

A desktop app for Mac and Windows, built on the [Unsiloed AI](https://www.unsiloed.ai/docs) document API.

![The app checking how a packet was split into forms](docs/check-the-split.png)

## Try it

1. Download the app for **[Mac](https://github.com/luigi1016/xtract/releases/latest/download/xtract-mac.zip)** (Apple Silicon) or **[Windows](https://github.com/luigi1016/xtract/releases/latest/download/xtract-windows.exe)**.
2. Open it. The first time, your system blocks it because it's from an unidentified developer. You only have to get past this once.
   - **Mac:** unzip it, double-click the app, and close the warning. Then open System Settings, go to **Privacy & Security**, and scroll down to **Security**. An **Open Anyway** button for xtract appears there after you've tried to open the app. Click it.

     ![The Security section of Privacy & Security, where Open Anyway appears](docs/mac-security-settings.png)
   - **Windows:** click More info, then Run anyway.
3. Pick a sample packet and click **Split packet**.

It starts in **Practice mode**, which answers from built-in sample results. No account, no key, no credits. For real results, untick Practice mode and paste your Unsiloed API key.

## Results

Two real runs through the Unsiloed API on a 10-page sample packet: a federal, a California and a New York K-1, with 104 filled-in fields. Every value was compared to the known correct one.

| Packet | Correct | Wrong | Flagged for review | Wrong but shown green |
|---|---|---|---|---|
| Clean PDF | 104 of 104 | 0 | 5, all of them correct | 0 |
| Rough scan | 81 of 104 | 23 | 36, of which 15 were wrong | 8 |

- **On a clean PDF, the reviewer checks 5 fields instead of 104.**
- **On a rough scan, the scores caught 15 of the 23 wrong values and missed 8.** The scan is deliberately harsh: 110 DPI, black and white, tilted 3 degrees, with a shadow down one side. 18 of the 23 misses are on the New York form, whose small print the scan makes nearly unreadable.
- In both runs, all 28 boxes that are empty on the forms came back empty.

This is one packet, so it's a first look, not a benchmark.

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
4. **Split.** Unsiloed finds which pages belong to which form type. You check the result, and the app flags a group with the wrong page count, such as three K-1s merged into one.
5. **Extract.** Unsiloed pulls each form's fields. Every field comes back with two scores and the page it came from.
6. **Get the Excel.** The app builds the workbook and shows a summary, such as "104 fields: 99 green, 2 yellow, 3 red".

The setup is saved, so steps 1 and 2 are done once. The app ships with the K-1 setup already filled in.

There is no server. The app calls Unsiloed directly with your own API key, which stays on your computer. Results are saved there too, so running the same packet with the same setup again uses no credits.

## What the app sends to Unsiloed

Both steps are asynchronous, so each is a submit followed by polling.

```
Split    POST /splitter            the packet + categories            <- your form types
           categories: [ { "name": "federal_k1", "description": "Schedule K-1 (Form 1065)..." } ]
         GET  /splitter/{job_id}
           files: [ { "category": "federal_k1", "pages": [1], "confidence_score": 0.99 } ]

Extract  POST /v2/extract          one form + schema_data             <- your schema for that form type
           schema_data: { "box_1": { "type": "number", "description": "Part III box 1" } }
         GET  /extract/{job_id}
           box_1: { "value": 125000,
                    "score": { "grounding_score": 0.98, "extraction_score": 0.98 },
                    "citation": { "page": 1, "bbox": [411, 84, 446, 98] } }
```

## The Excel

One sheet per form, plus a client rollup sheet that sums each box across partnerships. A total takes the color of its least confident part.

![The rollup sheet from the rough-scan run](docs/excel-rollup.png)

| Column | Example |
|---|---|
| Field | Box 1 Ordinary business income |
| Value | 125,000 (cell filled green, yellow, or red) |
| Confidence | 0.98 |
| Where to check | Packet page 1 |

Unsiloed returns two scores per field. The app colors by the lower one. In testing, a misread value scored 0.98 on one score and 0.41 on the other, so using the lower one is what gets it flagged.

## Limits

- **The K-3 setup is untested.** It has never been run against the real API.
- **All sample data is made up.** The partnerships, names and tax IDs are fake, written onto blank official forms.
- **Credit estimates are approximate.** They use 10 credits a page for Split and 40 for Extract, which is what the Unsiloed playground showed.
- **Windows is lightly tested.** The Windows app is built and passes an automated run, but nobody has used it by hand yet.

## Run from source

With [uv](https://docs.astral.sh/uv/):

```bash
uv run xtract
```

To build the app yourself (`dist/xtract.app` on Mac, `dist/xtract.exe` on Windows):

```bash
uv run python packaging/build.py
```
