#!/usr/bin/env python3
"""Render a near-overhead tabletop photograph study of SKYROKU's retail cartons."""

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


def lay_flat(box, scratch, width, center, angle):
    """Rest the assembled carton on its back to show the main printed face."""
    parts = soft_fold_carton(box, scratch, width)
    _, height_ratio, depth_ratio = box.proportions
    rotation = Matrix.Rotation(math.radians(angle), 3, "Z") @ Matrix.Rotation(-math.pi / 2, 3, "X")
    pivot = Vector((center[0], center[1], width * depth_ratio / 2))
    pivot -= rotation @ Vector((0.0, 0.0, width * height_ratio / 2))
    for piece, _ in parts:
        piece.rotation_euler = rotation.to_euler()
        piece.location = pivot
    bpy.context.view_layer.update()
    return parts


def packshot(scratch: Path, output: Path, draft: bool, threads: int) -> None:
    backdrop = "#f8f4ef"
    scene = studio(draft, (2400, 1500), threads, backdrop)
    scene.render.resolution_percentage = 31 if draft else 100
    scene.cycles.samples = 10 if draft else 48
    scene.cycles.adaptive_threshold = 0.09 if draft else 0.045
    scene.cycles.diffuse_bounces = 1
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.06
    paper_stage(scene, backdrop)

    # One compact, distant key produces the directional shadow. The world only
    # lifts the shaded board and keeps the printed side panels legible.
    for fixture in tuple(bpy.data.lights):
        bpy.data.lights.remove(fixture, do_unlink=True)
    key = bpy.data.lights.new("High-left daylight", "SUN")
    key.energy = 1.55
    key.angle = math.radians(2.25)
    key.color = (1.0, 0.988, 0.973)
    lamp = bpy.data.objects.new(key.name, key)
    bpy.context.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((0.55, -0.19, -1.08)).to_track_quat("-Z", "Y").to_euler()
    ambient = scene.world.node_tree.nodes["Background"]
    ambient.inputs["Strength"].default_value = 0.8

    extender = BOXES[1]
    unit_width = extender.front[2] - extender.front[0]
    models = []
    # The original dielines share the same print resolution.
    for box, position, angle in (
        (BOXES[2], (-1.65, 0.04), 4),
        (extender, (0.58, 0.32), -1),
        (BOXES[3], (2.13, -0.47), -5),
    ):
        width = (box.front[2] - box.front[0]) / unit_width
        models.extend(lay_flat(box, scratch, width, position, angle))
    paperboard(models)
    camera(scene, (0.12, -3.51, 16.8), (0.12, 0.02, 0.37), 64)
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 9.95
    frame_info(scene, models)
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output", type=Path, default=ASSETS / "packshots" / "collection.png")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-packshot-") as work:
        packshot(Path(work), output, args.draft, args.threads)


if __name__ == "__main__":
    main()
