#!/usr/bin/env python3
"""Project the original printed dieline panels onto folded box mockups."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets/skyroku"
OUTPUT = ASSETS / "folded"
CANVAS = (1440, 1360)
SUPERSAMPLING = 2
FLOOR_Y = 1246
EDGE_INSET = 4
RECENTER_Z = 7.5

# The viewpoint shows the front, left side, and top of each carton.
RIGHT = np.array([0.906308, 0.0, 0.422618])
TOWARD_CAMERA = np.array([-0.3996, 0.3260, 0.8567])
UP = np.cross(TOWARD_CAMERA, RIGHT)

Panel = tuple[int, int, int, int]
Point = tuple[float, float]


@dataclass(frozen=True)
class Box:
    source: str
    output: str
    front: Panel
    left: Panel
    lid: Panel
    lid_on_back: bool = False

    @property
    def proportions(self) -> tuple[float, float, float]:
        width = self.front[2] - self.front[0]
        height = (self.front[3] - self.front[1]) / width
        depth = (self.left[2] - self.left[0]) / width
        return 1.0, height, depth


# (left, top, right, bottom) measured at the fold lines of each source canvas.
BOXES = (
    Box("pack-before.png", "faucet-before.png", (1302, 1184, 2132, 2801),
        (534, 1184, 1302, 2801), (2900, 415, 3726, 1184), True),
    Box("pack-after.png", "faucet-after.png", (968, 769, 1795, 2386),
        (141, 769, 968, 2386), (968, 0, 1795, 769)),
    Box("pack-cup.png", "cooler.png", (3366, 1703, 4854, 5778),
        (1878, 1703, 3366, 5778), (392, 216, 1878, 1703), True),
    Box("pack-rattle.png", "rattle.png", (738, 825, 1385, 2394),
        (85, 825, 738, 2394), (738, 174, 1385, 825)),
)


def project(box: Box) -> dict[str, Point]:
    width, height, depth = box.proportions
    center = np.array([width / 2, height / 2, -depth / 2])
    corners = {
        "front_upper_left": (0, height, 0),
        "front_upper_right": (width, height, 0),
        "front_lower_right": (width, 0, 0),
        "front_lower_left": (0, 0, 0),
        "back_upper_left": (0, height, -depth),
        "back_upper_right": (width, height, -depth),
        "back_lower_left": (0, 0, -depth),
        "back_lower_right": (width, 0, -depth),
    }
    result = {}
    for name, corner in corners.items():
        offset = np.array(corner) - center
        distance = RECENTER_Z - np.dot(offset, TOWARD_CAMERA)
        result[name] = np.dot(offset, RIGHT) / distance, -np.dot(offset, UP) / distance
    return result


def scale_to_height(points: dict[str, Point], height: float) -> float:
    ys = [y for _, y in points.values()]
    return height / (max(ys) - min(ys))


def place(points: dict[str, Point], scale: float) -> dict[str, Point]:
    mid_x = (min(x for x, _ in points.values()) + max(x for x, _ in points.values())) / 2
    bottom = max(y for _, y in points.values())
    return {
        name: ((CANVAS[0] / 2 + (x - mid_x) * scale) * SUPERSAMPLING,
               (FLOOR_Y + (y - bottom) * scale) * SUPERSAMPLING)
        for name, (x, y) in points.items()
    }


def panel_texture(source: Image.Image, crop: Panel, lighting: float) -> Image.Image:
    x0, y0, x1, y1 = crop
    print_area = source.crop((x0 + EDGE_INSET, y0 + EDGE_INSET, x1 - EDGE_INSET, y1 - EDGE_INSET))
    paper = Image.new("RGB", print_area.size, "#f8f9f6")
    paper.paste(print_area, mask=print_area.getchannel("A"))
    if lighting != 1:
        paper = paper.point([round(channel * lighting) for channel in range(256)] * 3)
    return paper


def warp(texture: Image.Image, quad: tuple[Point, ...], canvas: Image.Image) -> None:
    """Inverse homography from the projected quadrilateral to source pixels."""
    width, height = texture.size
    # Extend the source very slightly past its quad, then clip to subpixel-rounded corners.
    # A clamped border avoids sampling transparent or black pixels near a carton edge.
    padding = 4
    texture_with_border = Image.new("RGB", (width + 2 * padding, height + 2 * padding))
    texture_with_border.paste(texture, (padding, padding))
    border_strips = (
        (texture.crop((0, 0, width, 1)).resize((width, padding)), (padding, 0)),
        (texture.crop((0, height - 1, width, height)).resize((width, padding)), (padding, height + padding)),
        (texture.crop((0, 0, 1, height)).resize((padding, height)), (0, padding)),
        (texture.crop((width - 1, 0, width, height)).resize((padding, height)), (width + padding, padding)),
    )
    for strip, location in border_strips:
        texture_with_border.paste(strip, location)
    for x, y, u, v in ((0, 0, 0, 0), (width + padding, 0, width - 1, 0),
                       (0, height + padding, 0, height - 1),
                       (width + padding, height + padding, width - 1, height - 1)):
        texture_with_border.paste(texture.getpixel((u, v)), (x, y, x + padding, y + padding))

    targets = ((padding, padding), (width + padding - 1, padding),
               (width + padding - 1, height + padding - 1), (padding, height + padding - 1))
    equations = []
    values = []
    for (x, y), (u, v) in zip(quad, targets, strict=True):
        equations.extend(((x, y, 1, 0, 0, 0, -u * x, -u * y),
                          (0, 0, 0, x, y, 1, -v * x, -v * y)))
        values.extend((u, v))
    coefficients = np.linalg.solve(equations, values)
    face = texture_with_border.transform(
        canvas.size, Image.Transform.PERSPECTIVE, coefficients, Image.Resampling.BICUBIC
    )
    mask = Image.new("L", canvas.size)
    ImageDraw.Draw(mask).polygon(quad, fill=255)
    canvas.paste(face, mask=mask)


def ground_shadow(canvas: Image.Image, points: dict[str, Point]) -> None:
    soft = Image.new("L", canvas.size)
    draw = ImageDraw.Draw(soft)
    ground = [points[name] for name in (
        "front_lower_left", "front_lower_right", "back_lower_right", "back_lower_left",
    )]
    draw.polygon([(x + 22, y + 12) for x, y in ground], fill=37)
    cloud = Image.new("RGBA", canvas.size, "#1c342b")
    cloud.putalpha(soft.filter(ImageFilter.GaussianBlur(24 * SUPERSAMPLING)))
    canvas.alpha_composite(cloud)
    contact = Image.new("L", canvas.size)
    ImageDraw.Draw(contact).line(
        [points["back_lower_left"], points["front_lower_left"], points["front_lower_right"]],
        fill=34, width=4 * SUPERSAMPLING, joint="curve",
    )
    cloud.putalpha(contact.filter(ImageFilter.GaussianBlur(5 * SUPERSAMPLING)))
    canvas.alpha_composite(cloud)


def render(box: Box, points: dict[str, Point], scale: float) -> Image.Image:
    projected = place(points, scale)
    front = tuple(projected[key] for key in (
        "front_upper_left", "front_upper_right", "front_lower_right", "front_lower_left",
    ))
    side = tuple(projected[key] for key in (
        "back_upper_left", "front_upper_left", "front_lower_left", "back_lower_left",
    ))
    lid = tuple(projected[key] for key in (
        "back_upper_left", "back_upper_right", "front_upper_right", "front_upper_left",
    ))
    canvas = Image.new("RGBA", tuple(axis * SUPERSAMPLING for axis in CANVAS))
    ground_shadow(canvas, projected)
    with Image.open(ASSETS / box.source) as source:
        artwork = source.convert("RGBA")
    if box.source == "pack-cup.png":
        # The hang tab and lid tuck slot share the blue cutter stroke.
        # Those lines sit on uniform, unprinted mint areas without any type or graphics.
        mint = artwork.getpixel((3700, 1720))
        artwork.paste(mint, (3865, 1707, 4365, 1959))
        artwork.paste(mint, (396, 220, 1874, 317))
    left_texture = panel_texture(artwork, box.left, 0.949)
    front_texture = panel_texture(artwork, box.front, 1)
    lid_texture = panel_texture(artwork, box.lid, 0.989)
    if box.lid_on_back:
        lid_texture = lid_texture.transpose(Image.Transpose.ROTATE_180)

    for texture, polygon in ((left_texture, side), (lid_texture, lid), (front_texture, front)):
        warp(texture, polygon, canvas)
    seam = Image.new("RGBA", canvas.size)
    seam_draw = ImageDraw.Draw(seam)
    seam_draw.line((front[0], front[3]), fill=(250, 255, 250, 110), width=2)
    seam_draw.line((front[0], front[1]), fill=(254, 255, 250, 97), width=2)
    seam_draw.line((lid[0], lid[3]), fill=(251, 255, 249, 72), width=2)
    canvas.alpha_composite(seam)
    return canvas.resize(CANVAS, Image.Resampling.LANCZOS)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    projection = [project(box) for box in BOXES]
    # Compare the same product at a common scale tied to the larger carton.
    comparison_scale = min(scale_to_height(points, 1140) for points in projection[:2])
    for index, (box, points) in enumerate(zip(BOXES, projection, strict=True)):
        scale = comparison_scale if index < 2 else scale_to_height(points, 1140)
        model = render(box, points, scale)
        model.save(OUTPUT / box.output, optimize=True)
        print(f"{box.output}: {model.width} × {model.height} px")


if __name__ == "__main__":
    main()
