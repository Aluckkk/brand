#!/usr/bin/env python3
"""Prepare transparent SKYROKU marks and slogans from the original artwork."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


ASSETS = Path(__file__).resolve().parents[1] / "assets" / "skyroku"
MINT = (123, 189, 169)
WHITE = (255, 255, 255)
OUTLINE_INK = (97, 55, 17)
SOLID_INK = (3, 1, 4)


def render(source, destination, background, foreground, color, crop=None):
    with Image.open(ASSETS / source) as artwork:
        rgb = artwork.convert("RGB")
    if crop is not None:
        rgb = rgb.crop(crop)

    # Recover each pixel's coverage from the art and its known solid backdrop.
    base = np.array(background, dtype=np.float32)
    ink = np.array(foreground, dtype=np.float32) - base
    coverage = (np.asarray(rgb, dtype=np.float32) - base) @ ink / (ink @ ink)
    alpha_pixels = np.clip((coverage - 0.022) / 0.956, 0.0, 1.0)

    # Retain antialiasing beside the artwork and reject stray JPEG noise.
    body = Image.fromarray(np.where(coverage >= 0.35, 255, 0).astype(np.uint8))
    nearby = np.asarray(body.filter(ImageFilter.MaxFilter(5))) > 0
    alpha = Image.fromarray(np.rint(alpha_pixels * nearby * 255).astype(np.uint8))
    bounds = alpha.getbbox()
    if bounds is None:
        raise ValueError(f"No artwork found in {source}")
    left, top, right, bottom = bounds
    alpha = alpha.crop((left - 2, top - 2, right + 2, bottom + 2))
    alpha = alpha.resize((alpha.width * 2, alpha.height * 2), Image.Resampling.LANCZOS)

    mark = Image.new("RGBA", alpha.size, color)
    mark.putalpha(alpha)
    mark.save(ASSETS / "identity" / destination, optimize=True)
    print(f"{destination} {mark.width} × {mark.height} px")


def main():
    (ASSETS / "identity").mkdir(exist_ok=True)
    render("logo-after.jpg", "green-wordmark.png", WHITE, SOLID_INK, MINT,
           (0, 530, 843, 724))
    render("logo-after.jpg", "green-bear.png", WHITE, SOLID_INK, MINT)
    render("logo-outline.jpg", "white-wordmark.png", WHITE, OUTLINE_INK, WHITE,
           (0, 0, 500, 504))
    render("logo-outline.jpg", "white-outline-bear.png", WHITE, OUTLINE_INK, WHITE,
           (500, 0, 1007, 504))
    render("slogan-horizontal.jpg", "slogan-horizontal.png", (84, 191, 161), WHITE, WHITE)
    render("slogan-stacked.jpg", "slogan-stacked.png", WHITE, (114, 74, 38), MINT)


if __name__ == "__main__":
    main()
