"""Make scanned-looking copies of a PDF. The values stay the same, so the answer key still applies.

Each copy is image-only (no text layer), so it has to be read by OCR.

    python test_data/generator/dirty.py test_data/clients/client_002/forms/01_cedar_ridge_federal_k1.pdf
"""
import argparse
import random
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageFilter

LEVELS = {
    # a clean picture of the page: only the text layer is gone
    "raster": dict(dpi=200, quality=95),
    "light": dict(dpi=200, skew=0.5, quality=60),
    "medium": dict(dpi=150, skew=1.5, blur=0.6, fade=0.65, noise=12, speckle=0.0004, quality=45),
    "heavy": dict(dpi=110, skew=3.0, blur=0.5, shadow=0.4, noise=16, speckle=0.001, streak=True, threshold=140),
}


def dirty_page(img, rng, skew=0, blur=0, fade=1, shadow=0, noise=0, speckle=0, streak=False, threshold=None, **_):
    if skew:
        img = img.rotate(rng.choice([-1, 1]) * skew, resample=Image.BICUBIC, fillcolor=255)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    px = np.asarray(img, dtype=np.float32)
    h, w = px.shape
    nrng = np.random.default_rng(rng.getrandbits(32))
    if fade < 1:  # faded toner: ink gets lighter, paper gets slightly gray
        px = 245 - (245 - px) * fade
    if shadow:  # darker toward one side, like a page lifting off the glass
        px = px * np.linspace(1, 1 - shadow, w, dtype=np.float32)[None, :]
    if noise:
        px = px + nrng.normal(0, noise, px.shape)
    if speckle:
        px[nrng.random(px.shape) < speckle] = 0
    if streak:  # vertical scanner streak
        x = int(w * rng.uniform(0.55, 0.9))
        px[:, x:x + 2] = 0
    px = np.clip(px, 0, 255)
    if threshold:  # fax-style black and white
        return Image.fromarray(px > threshold)
    return Image.fromarray(px.astype(np.uint8))


def dirty(pdf_path, level, seed=1):
    opts = LEVELS[level]
    rng = random.Random(f"{seed}-{level}")
    pages = [
        dirty_page(page.render(scale=opts["dpi"] / 72, grayscale=True).to_pil(), rng, **opts)
        for page in pdfium.PdfDocument(pdf_path)
    ]
    out = pdf_path.with_name(f"{pdf_path.stem}_{level}.pdf")
    extra = {"quality": opts["quality"]} if "quality" in opts else {}  # black and white pages aren't JPEG
    pages[0].save(out, "PDF", resolution=opts["dpi"], save_all=True, append_images=pages[1:], **extra)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--levels", nargs="+", choices=LEVELS, default=list(LEVELS))
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    for level in args.levels:
        print(dirty(args.pdf, level, args.seed))
