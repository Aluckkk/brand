#!/usr/bin/env python3
"""Render the SKYROKU packaging banner and overhead assortment.

    blender -b -t 4 --python scripts/build_packshot_hero.py
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_studio_packaging import camera, frame_info, studio
from packshot_paper import paperboard, paper_stage
from soft_fold_carton import ASSETS, BOXES, soft_fold_carton

# The original dielines share the same print resolution.
EXTENDER_WIDTH = BOXES[1].front[2] - BOXES[1].front[0]
SIZES = {"collection": (2400, 1320), "series-layout": (2400, 1440)}


def lay_flat(box, scratch: Path, center: tuple, angle: float, opening: float = 0):
    """Rest a carton on its back, keeping its printed face above the table."""
    width = (box.front[2] - box.front[0]) / EXTENDER_WIDTH
    parts = soft_fold_carton(box, scratch, width, opening=opening)
    _, height_ratio, depth_ratio = box.proportions
    rotation = Matrix.Rotation(math.radians(angle), 3, "Z") @ Matrix.Rotation(-math.pi / 2, 3, "X")
    pivot = Vector((*center, width * depth_ratio / 2))
    pivot -= rotation @ Vector((0.0, 0.0, width * height_ratio / 2))
    for piece, _ in parts:
        piece.rotation_euler = rotation.to_euler()
        piece.location = pivot
    bpy.context.view_layer.update()
    return parts


def daylight(scene) -> None:
    """Light the paper and cartons from one directional source."""
    for fixture in tuple(bpy.data.lights):
        bpy.data.lights.remove(fixture, do_unlink=True)
    sun = bpy.data.lights.new("Directional daylight", "SUN")
    sun.energy = 1.63
    sun.angle = math.radians(2.15)
    sun.color = (1, 0.989, 0.976)
    lamp = bpy.data.objects.new(sun.name, sun)
    bpy.context.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((0.55, -0.69, -1.17)).to_track_quat("-Z", "Y").to_euler()
    ambient = scene.world.node_tree.nodes["Background"]
    ambient.inputs["Strength"].default_value = 0.62


def packshot(shot: str, scratch: Path, output: Path, draft: bool, threads: int) -> None:
    backdrop = "#f9f7f2"
    scene = studio(draft, SIZES[shot], threads, backdrop)
    scene.render.resolution_percentage = 33 if draft else 100
    scene.cycles.samples = 11 if draft else 48
    scene.cycles.adaptive_threshold = 0.075 if draft else 0.041
    scene.cycles.diffuse_bounces = 1
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.035
    paper_stage(scene, backdrop)
    daylight(scene)

    models = []
    if shot == "collection":
        for box, center, angle in (
            (BOXES[2], (-1.31, -0.24), -46),
            (BOXES[1], (2.03, -1.01), -40),
            (BOXES[3], (3.16, 1.52), -43),
        ):
            models.extend(lay_flat(box, scratch, center, angle))
        camera(scene, (2.9, -6.2, 16.2), (0.08, -0.07, 0.65), 64)
        scale = 8.10
    else:
        for box, center in (
            (BOXES[2], (-2.64, 0.07)),
            (BOXES[1], (-0.38, 1.25)),
            (BOXES[3], (-0.38, -1.20)),
        ):
            models.extend(lay_flat(box, scratch, center, 0))
        models.extend(soft_fold_carton(BOXES[1], scratch, 1.0, (2.06, 0.07, 0), -15, opening=123))
        camera(scene, (2.9, -3.5, 18.8), (0.03, 0.09, 0.45), 64)
        back = (scene.camera.location - Vector((0.03, 0.09, 0.45))).normalized()
        right = Vector((1.0, 0.0, 0.0))
        right = (right - back * right.dot(back)).normalized()
        up = back.cross(right)
        scene.camera.rotation_euler = Matrix((right, up, back)).transposed().to_euler()
        scale = 9.44
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = scale
    paperboard(models)
    frame_info(scene, models)
    scene.render.filepath = str(output / f"{shot}.png")
    bpy.ops.render.render(write_still=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output", type=Path, default=ASSETS / "packshots")
    parser.add_argument("--shot", nargs="+", choices=tuple(SIZES), default=tuple(SIZES))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-packshot-") as work:
        for shot in args.shot:
            packshot(shot, Path(work), output, args.draft, args.threads)


if __name__ == "__main__":
    main()
