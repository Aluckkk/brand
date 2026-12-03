#!/usr/bin/env python3
"""Export the SKYROKU case study with its vector text and original-size artwork."""

from __future__ import annotations

import argparse
from collections import defaultdict
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from math import ceil, isclose
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import unquote, urlsplit

import fitz
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
BOARD = '[data-board="brand"]'
CSS_WIDTH = 1200
PDF_WIDTH = 1800
PNG_WIDTH = 2400
STEM = "skyroku-brand-upgrade-longform"


class PortfolioHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def print_board(pdf: Path) -> tuple[int, dict[Path, tuple[int, int]]]:
    handler = partial(PortfolioHandler, directory=str(ROOT))
    chromium = os.environ.get("CHROMIUM_EXECUTABLE_PATH", "/usr/bin/chromium")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as playwright:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            browser = playwright.chromium.launch(
                executable_path=chromium,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            try:
                page = browser.new_page(viewport={"width": CSS_WIDTH, "height": 1000})
                page.emulate_media(media="print")
                response = page.goto(f"{origin}/index.html", wait_until="load")
                if response is None or not response.ok:
                    raise RuntimeError("Could not load index.html.")
                board = page.locator(BOARD)
                if board.count() != 1:
                    raise RuntimeError("Expected one printable brand case-study board.")
                page.add_style_tag(content=f"""
                    html, body {{ margin: 0; padding: 0; width: {CSS_WIDTH}px; }}
                    html {{ print-color-adjust: exact; }}
                """)
                page.evaluate("() => document.fonts.ready")
                details = board.evaluate("""async board => {
                    const images = Array.from(board.querySelectorAll('img'))
                        .filter(image => image.getBoundingClientRect().width > 0);
                    await Promise.all(images.map(image => image.decode()));
                    const {x, y, width, height} = board.getBoundingClientRect();
                    return {x, y, width, height, scrollWidth: board.scrollWidth,
                        images: images.map(image => ({src: image.currentSrc,
                            width: image.naturalWidth, height: image.naturalHeight}))};
                }""")
                if (
                    abs(details["x"]) > 0.1
                    or abs(details["y"]) > 0.1
                    or not isclose(details["width"], CSS_WIDTH, abs_tol=0.1)
                    or details["scrollWidth"] > CSS_WIDTH
                ):
                    raise RuntimeError(f"The printed board must start at (0, 0) and fit {CSS_WIDTH}px.")
                height = ceil(details["height"] / 4) * 4
                if height <= 0 or not details["images"]:
                    raise RuntimeError("The print board does not contain visible artwork.")
                artwork = {}
                for item in details["images"]:
                    src = urlsplit(item["src"])
                    if f"{src.scheme}://{src.netloc}" != origin:
                        raise RuntimeError(f"Artwork must use a local asset: {item['src']}")
                    asset = (ROOT / unquote(src.path).lstrip("/")).resolve()
                    asset.relative_to(ROOT)
                    artwork[asset] = (item["width"], item["height"])
                page.add_style_tag(content=f"""
                    @page {{ size: {CSS_WIDTH}px {height}px; margin: 0; }}
                    {BOARD} {{ min-height: {height}px; break-after: auto; }}
                """)
                page.pdf(path=str(pdf), print_background=True, prefer_css_page_size=True)
            finally:
                browser.close()
        finally:
            server.shutdown()
            thread.join()
    return height, artwork


def matches_image(document: fitz.Document, image: tuple, source: Path) -> bool:
    xref, mask, width, height, _, _, _, _, compression, *_ = image
    if source.suffix.lower() in {".jpg", ".jpeg"}:
        return compression == "DCTDecode" and document.xref_stream_raw(xref) == source.read_bytes()
    if source.suffix.lower() != ".png" or compression != "FlateDecode":
        return False

    with Image.open(source) as original:
        rgba = original.convert("RGBA")
    if rgba.size != (width, height):
        return False
    alpha = rgba.getchannel("A")
    if mask:
        mask_pixels = fitz.Pixmap(document, mask)
        pdf_alpha = Image.frombytes("L", rgba.size, mask_pixels.samples)
        if ImageChops.difference(alpha, pdf_alpha).getbbox() is not None:
            return False
    elif alpha.getextrema() != (255, 255):
        return False

    # Chromium rounds RGB under partial alpha during premultiplication.
    pdf_pixels = fitz.Pixmap(document, xref)
    if pdf_pixels.n != 3:
        return False
    rgb = Image.frombytes("RGB", rgba.size, pdf_pixels.samples)
    difference = ImageChops.difference(rgba.convert("RGB"), rgb)
    if mask:
        non_opaque = alpha.point(lambda pixel: 255 if pixel < 255 else 0)
        difference.paste((0, 0, 0), (0, 0, width, height), non_opaque)
    return difference.getbbox() is None


def verify_artwork(document: fitz.Document, artwork: dict[Path, tuple[int, int]]) -> None:
    by_size = defaultdict(list)
    for image in document[0].get_images(full=True):
        by_size[image[2:4]].append(image)
    for source, size in artwork.items():
        if not any(matches_image(document, image, source) for image in by_size[size]):
            raise RuntimeError(f"Could not verify original-size PDF artwork: {source.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, help="Save an optional 720 px review PNG.")
    args = parser.parse_args()
    output = ROOT / "output"
    output.mkdir(exist_ok=True)

    with TemporaryDirectory(prefix="skyroku-export-", dir=output) as temporary:
        scratch = Path(temporary)
        printed = scratch / "browser.pdf"
        height, artwork = print_board(printed)
        pdf = scratch / f"{STEM}.pdf"
        png = scratch / f"{STEM}.png"
        with fitz.open(printed) as source, fitz.open() as final:
            if len(source) != 1:
                raise RuntimeError(f"Expected one long page, got {len(source)}.")
            actual = source[0].rect
            if not (
                isclose(actual.width, CSS_WIDTH * 0.75, abs_tol=0.75)
                and isclose(actual.height, height * 0.75, abs_tol=0.75)
            ):
                raise RuntimeError(f"Unexpected printing size: {actual.width} × {actual.height} pt.")
            long_page = final.new_page(width=PDF_WIDTH, height=height * 1.5)
            long_page.show_pdf_page(long_page.rect, source, 0)
            final.set_metadata({
                "title": "SKYROKU 品牌升级 · 陈勇运",
                "author": "陈勇运",
                "subject": "品牌标志、辅助图形与包装设计",
            })
            final.save(pdf, garbage=4, deflate=True)

        with fitz.open(pdf) as final:
            page = final[0]
            content = "".join(page.get_text().split())
            if not all(text in content for text in ("SKYROKU", "品牌视觉升级")):
                raise RuntimeError("The PDF is missing searchable title text.")
            scale = PNG_WIDTH / page.rect.width
            raster = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            if (raster.width, raster.height) != (PNG_WIDTH, height * 2):
                raise RuntimeError("Unexpected PNG dimensions.")
            raster.save(png)
            if args.preview is not None:
                args.preview.parent.mkdir(parents=True, exist_ok=True)
                scale = 720 / page.rect.width
                page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).save(args.preview)
            # Extracting image masks populates MuPDF's cache. Verify them after rasterizing.
            verify_artwork(final, artwork)

        for artifact in (pdf, png):
            if artifact.stat().st_size >= 100_000_000:
                raise RuntimeError(f"The artifact exceeds GitHub's normal file limit: {artifact.name}")
        for artifact in (pdf, png):
            destination = output / artifact.name
            artifact.replace(destination)
            print(f"{destination.relative_to(ROOT)} — {destination.stat().st_size / 1_000_000:.1f} MB")
        print(f"PDF: 1 page, {PDF_WIDTH} × {height * 1.5:g} pt")
        print(f"PNG: {PNG_WIDTH} × {height * 2} px")
        print(f"Verified {len(artwork)} embedded files at original resolution.")


if __name__ == "__main__":
    main()
