#!/usr/bin/env python3
"""Model the SKYROKU cartons as openable top-tuck paperboard packaging.

Render the opening detail from the repository with:
    blender -b -t 4 --python scripts/top_tuck_carton.py
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector
from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_studio_packaging import (
    ASSETS,
    BOXES,
    EDGE_INSET,
    MINT,
    PAPER,
    Box,
    artwork_panels,
    camera,
    light,
    linear_rgb,
    paper_material,
    studio,
)


# Additional rear artwork, clockwise from the front and its right side.
BACK_PANELS = {
    "pack-before.png": (2900, 1184, 3726, 2801),
    "pack-after.png": (2622, 769, 3449, 2386),
    "pack-cup.png": (392, 1703, 1878, 5778),
    "pack-rattle.png": (2038, 825, 2688, 2394),
}


def mesh_object(name, vertices, faces, materials):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for material in materials:
        mesh.materials.append(material)
    return obj


def round_folds(obj, radius, edge_material=-1):
    fold = obj.modifiers.new("Paperboard crease radius", "BEVEL")
    fold.width = radius
    fold.segments = 4
    fold.limit_method = "ANGLE"
    fold.material = edge_material
    fold.harden_normals = True
    weighted = obj.modifiers.new("Fold normals", "WEIGHTED_NORMAL")
    weighted.keep_sharp = True
    for face in obj.data.polygons:
        face.use_smooth = True


def panel_materials(box: Box, scratch: Path):
    images = artwork_panels(box, scratch)
    source = BACK_PANELS[box.source]
    coords = (
        source[0] + EDGE_INSET, source[1] + EDGE_INSET,
        source[2] - EDGE_INSET, source[3] - EDGE_INSET,
    )
    with Image.open(ASSETS / box.source) as artwork:
        panel = artwork.convert("RGBA").crop(coords)
    back = Image.new("RGB", panel.size, PAPER)
    back.paste(panel, mask=panel.getchannel("A"))
    images["back"] = scratch / f"{Path(box.source).stem}-back.png"
    back.save(images["back"])

    name = box.output.removesuffix(".png")
    ink = {
        face: paper_material(f"{name} {face} print", PAPER, images[face], grain=0.58)
        for face in ("front", "right", "back", "left", "top")
    }
    paper = paper_material(f"{name} uncoated interior", "#eee9dc", grain=0.6)
    edge = paper_material(f"{name} paper cut edge", "#e8e2d4", grain=0.55)
    tuck = paper_material(f"{name} closure flap", PAPER if box.source == "pack-before.png" else MINT, grain=0.55)
    return ink, paper, edge, tuck


def shell(width, depth, height, thickness, ink, paper, edge, name):
    x, y = width / 2, depth / 2
    outer = [(-x, -y), (x, -y), (x, y), (-x, y)]
    ix, iy = x - thickness, y - thickness
    inner = [(-ix, -iy), (ix, -iy), (ix, iy), (-ix, iy)]
    vertices = [
        (px, py, z)
        for ring, z in ((outer, 0), (outer, height), (inner, height), (inner, thickness))
        for px, py in ring
    ]
    faces = []
    material_indexes = []
    for i in range(4):
        j = (i + 1) % 4
        faces.extend(((i, j, j + 4, i + 4), (i + 4, j + 4, j + 8, i + 8), (i + 12, i + 8, j + 8, j + 12)))
        material_indexes.extend((i, 5, 4))
    faces.extend(((3, 2, 1, 0), (12, 13, 14, 15)))
    material_indexes.extend((4, 4))
    materials = [ink[side] for side in ("front", "right", "back", "left")] + [paper, edge]
    obj = mesh_object(name, vertices, faces, materials)
    uv = obj.data.uv_layers.new(name="Dieline UV")
    for index, (face, material_index) in enumerate(zip(obj.data.polygons, material_indexes, strict=True)):
        face.material_index = material_index
        if index < 12 and index % 3 == 0:
            for loop, coords in zip(face.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1)), strict=True):
                uv.data[loop].uv = coords
    round_folds(obj, thickness * 0.62)
    return obj


def panel(name, points, uv_coords, outward, printed, lining, edge, thickness):
    outline = list(range(len(points)))
    normal = (Vector(points[1]) - Vector(points[0])).cross(Vector(points[2]) - Vector(points[0]))
    if normal.dot(Vector(outward)) < 0:
        outline.reverse()
    obj = mesh_object(name, points, [outline], [printed, lining, edge])
    uv = obj.data.uv_layers.new(name="Dieline UV")
    for loop in obj.data.loops:
        uv.data[loop.index].uv = uv_coords[loop.vertex_index]
    board = obj.modifiers.new("Card thickness and exposed paper edge", "SOLIDIFY")
    board.thickness = thickness
    board.offset = -1
    board.use_even_offset = True
    board.material_offset = 1
    board.material_offset_rim = 2
    round_folds(obj, thickness * 0.3, 2)
    return obj


def top_tuck_carton(
    box: Box, scratch: Path, width: float, position=(0, 0, 0), angle=0, *, opening: float = 0,
) -> list[tuple[bpy.types.Object, float]]:
    """Place a hollow carton. Opening is lid rotation in degrees from closed."""
    if not 0 <= opening <= 160:
        raise ValueError("Opening must be between 0 and 160 degrees.")
    _, height_ratio, depth_ratio = box.proportions
    height, depth = height_ratio * width, depth_ratio * width
    thickness = width * 0.0057
    ink, paper, edge, tuck = panel_materials(box, scratch)
    body = shell(width, depth, height, thickness, ink, paper, edge, "Hollow printed carton")

    # The old extender and cooler close from their rear panels. The new
    # extender and deer panels hinge on the front, as located in the dielines.
    direction = -1 if box.lid_on_back else 1
    theta = math.radians(opening)
    heading = Vector((0, direction * math.cos(theta), math.sin(theta)))
    top_normal = Vector((0, -direction * math.sin(theta), math.cos(theta)))
    lid_span = depth - thickness * 0.8
    hinge = Vector((0, -direction * depth / 2, height + width * 0.0004))
    half_lid = width / 2 - thickness * 0.28
    lid_points = [tuple(hinge + Vector((x, 0, 0)) + heading * y) for x, y in (
        (-half_lid, 0), (half_lid, 0), (half_lid, lid_span), (-half_lid, lid_span),
    )]
    lid_uv = [(0, 0), (1, 0), (1, 1), (0, 1)] if direction > 0 else [(0, 1), (1, 1), (1, 0), (0, 0)]
    lid = panel("Hinged printed lid", lid_points, lid_uv, top_normal, ink["top"], paper, edge, thickness)

    # Rounded tuck tab. The simplified new extender artwork has no printed
    # tab, so this inferred extension carries the adjacent unlettered color.
    tab_fold = math.radians(90 - min(55, opening * 0.48))
    tab_axis = (heading * math.cos(tab_fold) - top_normal * math.sin(tab_fold))
    tab_normal = (top_normal * math.cos(tab_fold) + heading * math.sin(tab_fold))
    tab_hinge = hinge + heading * lid_span
    tab_width, tab_length = width * 0.87, min(width * 0.215, depth * 0.28)
    corner = width * 0.055
    profile = [(-tab_width / 2, 0), (tab_width / 2, 0)]
    for side, start in ((1, 0), (-1, math.pi / 2)):
        for step in range(8):
            a = start + math.pi * step / 14
            profile.append((side * (tab_width / 2 - corner) + corner * math.cos(a),
                            tab_length - corner + corner * math.sin(a)))
    tab_points = [tuple(tab_hinge + Vector((x, 0, 0)) + tab_axis * y) for x, y in profile]
    tab_uv = [(x / tab_width + 0.5, y / tab_length) for x, y in profile]
    tab = panel("Rounded top tuck tab", tab_points, tab_uv, tab_normal, tuck, paper, edge, thickness)

    wings = []
    wing_open = math.radians(min(opening * 0.83, 126))
    wing_reach = min(width * 0.31, depth * 0.36)
    for side in (-1, 1):
        wing_axis = Vector((-side * math.cos(wing_open), 0, math.sin(wing_open)))
        wing_normal = Vector((side * math.sin(wing_open), 0, math.cos(wing_open)))
        wing_hinge = Vector((side * (width / 2 - thickness * 0.4), 0, height - thickness * 1.5))
        wing_points = [tuple(wing_hinge + Vector((0, y, 0)) + wing_axis * x) for x, y in (
            (0, -depth * 0.475), (0, depth * 0.475), (wing_reach * 0.27, depth * 0.448),
            (wing_reach, depth * 0.285), (wing_reach, -depth * 0.285),
            (wing_reach * 0.27, -depth * 0.448),
        )]
        wings.append(panel("Side dust flap", wing_points, [(0, 0)] * len(wing_points),
                           wing_normal, paper, paper, edge, thickness))

    objects = [body, lid, tab, *wings]
    for obj in objects:
        obj.location = position
        obj.rotation_euler.z = math.radians(angle)
    bpy.context.view_layer.update()
    return [(obj, height) for obj in objects]


def detail(scratch: Path, output: Path, draft: bool, threads: int) -> None:
    color = "#e2f0e8"
    scene = studio(draft, (1740, 1000), threads, color)
    scene.render.resolution_percentage = 43 if draft else 100
    scene.cycles.samples = 14 if draft else 66
    scene.cycles.adaptive_threshold = 0.075 if draft else 0.027
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.26
    sweep = bpy.data.materials["Matte sweep"].node_tree.nodes.get("Principled BSDF")
    sweep.inputs["Emission Color"].default_value = linear_rgb(color)
    sweep.inputs["Emission Strength"].default_value = 0.23
    bpy.data.lights["Right daylight softbox"].energy = 170
    bpy.data.lights["Camera bounce"].energy = 48
    bpy.data.lights["Top edge bounce"].energy = 100
    light("Large daylight bounce", (-3.2, 0.5, 5), (0.1, 0.0, 2.15), 125, 3.8, 3.4,
          (1.0, 0.985, 0.965))
    top_tuck_carton(BOXES[1], scratch, 1.0, opening=110)
    camera(scene, (-3.75, 1.55, 4.72), (0.05, -0.23, 2.43), 53)
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output", type=Path, default=ASSETS / "top-open" / "open-detail.png")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-top-tuck-") as work:
        detail(Path(work), output, args.draft, args.threads)


if __name__ == "__main__":
    main()
