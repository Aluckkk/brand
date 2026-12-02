#!/usr/bin/env python3
"""Photograph the SKYROKU carton series and the matched before/after designs.

    blender -b -t 4 --python scripts/build_photo_collection.py
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_studio_packaging import ASSETS, BOXES, block, camera, frame_info, light, paper_material, studio

SERIES_SIZE = (2400, 1360)
COMPARISON_SIZE = (1360, 1130)


def cove(color: str) -> None:
    """Build a light backdrop that curves into the supporting floor."""
    bpy.data.objects.remove(bpy.data.objects["Seamless studio sweep"], do_unlink=True)
    sweep = paper_material("Photo sweep", color, grain=0.09)
    surface = sweep.node_tree.nodes.get("Principled BSDF")
    surface.inputs["Roughness"].default_value = 0.88

    radius = 2.0
    start = 2.2
    profile = [(-18.0, 0.0)]
    profile += [
        (start + radius * math.sin(i * math.pi / 64),
         radius * (1 - math.cos(i * math.pi / 64)))
        for i in range(33)
    ]
    profile.append((start + radius, 12.0))
    points = [(x, y, z) for y, z in profile for x in (-16, 16)]
    faces = [(i, i + 1, i + 3, i + 2) for i in range(0, len(points) - 2, 2)]
    mesh = bpy.data.meshes.new("Curved mint background")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    background = bpy.data.objects.new("Curved mint background", mesh)
    bpy.context.collection.objects.link(background)
    mesh.materials.append(sweep)
    for polygon in mesh.polygons:
        polygon.use_smooth = True


def soft_window(scene, comparison: bool) -> None:
    # Two restrained bounces maintain the soft transitions of window light.
    for obj in [obj for obj in bpy.data.objects if obj.type == "LIGHT"]:
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.29
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.96, 0.98, 1.0, 1)
    light("Tall silk window", (-4.6, -0.95, 5.65), (0, 0, 1.3),
          420 if comparison else 443, 2.0, 4.2, (1.0, 0.957, 0.879))
    light("Neutral white bounce", (2.5, -4.7, 3.0), (0, 0, 1.3),
          135, 4.6, 4.7, (1.0, 0.993, 0.98))
    light("Backdrop wash", (2.5, 0.55, 4.55), (0, 3.15, 1.45),
          86, 5.0, 2.7, (0.968, 0.99, 1.0))


def photo(which: str, draft: bool, threads: int, work: Path, output: Path) -> None:
    comparison = which != "collection"
    size = COMPARISON_SIZE if comparison else SERIES_SIZE
    shade = "#f3f1e9" if comparison else "#dcefe7"
    scene = studio(draft, size, threads, shade)
    cove(shade)
    soft_window(scene, comparison)
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.12
    scene.render.resolution_percentage = (41 if comparison else 32) if draft else 100
    scene.cycles.samples = 18 if draft else (63 if comparison else 64)
    scene.cycles.adaptive_threshold = 0.059 if draft else 0.031
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2

    from top_tuck_carton import top_tuck_carton as build

    if comparison:
        box = BOXES[0 if which == "old" else 1]
        width = (box.front[2] - box.front[0]) / 827
        objects = build(box, work, width, (0, 0, 0), -3)
        camera(scene, (-2.63, -6.9, 3.22), (-0.04, 0.02, 0.98), 83)
    else:
        paper = paper_material("Chalk cream display", "#f5edda", grain=0.12)
        ledge = block("Low continuous studio ledge", (3.12, 1.65, 0.24), [paper], 0.049)
        ledge.location = (0.76, 0.45, 0)
        ledge.rotation_euler.z = math.radians(-7)

        # The open carton sits forward and catches the dominant window light.
        objects = build(BOXES[1], work, 1.12, (-1.41, -0.48, 0), -12, opening=24)
        objects += build(BOXES[2], work, 1.01, (0.25, 0.52, 0.24), 5)
        objects += build(BOXES[3], work, 0.89, (1.63, 0.06, 0.24), 19)
        camera(scene, (-1.95, -10.7, 4.5), (0, 0.03, 1.44), 51.5)
    frame_info(scene, objects)
    scene.render.filepath = str(output / f"{which}.png")
    bpy.ops.render.render(write_still=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output", type=Path, default=ASSETS / "top-open")
    parser.add_argument("--shot", nargs="+", choices=("collection", "old", "new"),
                        default=("collection", "old", "new"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-photo-") as work:
        for shot in args.shot:
            photo(shot, args.draft, args.threads, Path(work), output)


if __name__ == "__main__":
    main()
