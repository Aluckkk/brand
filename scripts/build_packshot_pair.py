#!/usr/bin/env python3
"""Render a matched before/after packshot pair from the original dielines.

    blender -b -t 2 --python scripts/build_packshot_pair.py
    blender -b -t 2 --python scripts/build_packshot_pair.py -- --draft --output /tmp/skyroku-pair
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_studio_packaging import ASSETS, BOXES, camera, frame_info, light, studio
from packshot_paper import paper_stage, paperboard
from soft_fold_carton import soft_fold_carton

SIZE = (1440, 1080)
STAGE = "#f8f4ef"


def set_lighting(scene) -> None:
    for fixture in list(scene.objects):
        if fixture.type == "LIGHT":
            bpy.data.objects.remove(fixture, do_unlink=True)

    ambient = scene.world.node_tree.nodes.get("Background")
    ambient.inputs["Strength"].default_value = 0.48

    sun = bpy.data.lights.new("Diffused daylight key", "SUN")
    sun.energy = 2.05
    sun.angle = math.radians(19)
    sun.color = (1.0, 0.992, 0.982)
    lamp = bpy.data.objects.new("Diffused daylight key", sun)
    bpy.context.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((3.7, 4.5, -7.9)).to_track_quat("-Z", "Y").to_euler()
    light("White bounce", (2.0, -4.4, 3.4), (0, 0, 1.12), 75, 4.0, 4.5)


def render_packshot(which: str, scratch: Path, output: Path, draft: bool, threads: int) -> None:
    scene = studio(draft, SIZE, threads, STAGE)
    set_lighting(scene)
    paper_stage(scene, STAGE)
    stage = bpy.data.materials["Matte sweep"].node_tree.nodes.get("Principled BSDF")
    stage.inputs["Emission Strength"].default_value = 0.19
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.03
    scene.render.resolution_percentage = 42 if draft else 100
    scene.cycles.samples = 19 if draft else 75
    scene.cycles.adaptive_threshold = 0.075 if draft else 0.025
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2

    box = BOXES[0 if which == "old" else 1]
    width = (box.front[2] - box.front[0]) / 827
    carton = soft_fold_carton(box, scratch, width)
    paperboard(carton)
    camera(scene, (-2.47, -8.5, 3.95), (0.15, 0, 1.01), 80)
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 3.57
    frame_info(scene, carton)

    scene.render.filepath = str(output / f"{which}.png")
    bpy.ops.render.render(write_still=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--output", type=Path, default=ASSETS / "packshots")
    parser.add_argument("--shot", nargs="+", choices=("old", "new"), default=("old", "new"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-packshot-") as scratch:
        for which in args.shot:
            render_packshot(which, Path(scratch), output, args.draft, args.threads)


if __name__ == "__main__":
    main()
