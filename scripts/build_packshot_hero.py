#!/usr/bin/env python3
"""Render SKYROKU's retail cartons on a single-light sweep with Cycles."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_studio_packaging import camera, frame_info, linear_rgb, studio
from soft_fold_carton import ASSETS, BOXES, soft_fold_carton


def packshot(scratch: Path, output: Path, draft: bool, threads: int) -> None:
    backdrop = "#e7eae1"
    scene = studio(draft, (2400, 1350), threads, backdrop)
    scene.render.resolution_percentage = 29 if draft else 100
    scene.cycles.samples = 13 if draft else 56
    scene.cycles.adaptive_threshold = 0.075 if draft else 0.037
    scene.cycles.diffuse_bounces = 1
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.14

    # One compact, distant key produces the long shadow. The world only
    # lifts the shaded board and keeps the printed side panels legible.
    for fixture in tuple(bpy.data.lights):
        bpy.data.lights.remove(fixture, do_unlink=True)
    key = bpy.data.lights.new("High-left daylight", "SUN")
    key.energy = 2.45
    key.angle = math.radians(2.7)
    key.color = (1.0, 0.98, 0.94)
    lamp = bpy.data.objects.new(key.name, key)
    bpy.context.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((0.82, 0.85, -0.83)).to_track_quat("-Z", "Y").to_euler()
    ambient = scene.world.node_tree.nodes["Background"]
    ambient.inputs["Color"].default_value = (0.94, 0.95, 0.93, 1)
    ambient.inputs["Strength"].default_value = 0.53

    sweep = bpy.data.materials["Matte sweep"].node_tree.nodes.get("Principled BSDF")
    sweep.inputs["Base Color"].default_value = linear_rgb(backdrop)
    sweep.inputs["Emission Strength"].default_value = 0.02
    sweep.inputs["Specular IOR Level"].default_value = 0.16

    models = soft_fold_carton(BOXES[2], scratch, 1.06, (-1.35, 0.22, 0.0), 12)
    models += soft_fold_carton(BOXES[1], scratch, 1.12, (-0.08, -0.43, 0.0), -5)
    models += soft_fold_carton(BOXES[3], scratch, 0.72, (1.15, -0.74, 0.0), 11)
    camera(scene, (-0.95, -11.0, 5.35), (0.50, 0.0, 1.34), 58)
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
