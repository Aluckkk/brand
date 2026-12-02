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
from soft_fold_carton import soft_fold_carton

SIZE = (1440, 1080)
STAGE = "#e9e4d8"


def set_lighting(scene) -> None:
    for fixture in list(scene.objects):
        if fixture.type == "LIGHT":
            bpy.data.objects.remove(fixture, do_unlink=True)

    ambient = scene.world.node_tree.nodes.get("Background")
    ambient.inputs["Color"].default_value = (0.95, 0.97, 1.0, 1.0)
    ambient.inputs["Strength"].default_value = 0.35
    floor = bpy.data.materials["Matte sweep"].node_tree.nodes.get("Principled BSDF")
    floor.inputs["Emission Strength"].default_value = 0.07
    floor.inputs["Specular IOR Level"].default_value = 0.17

    sun = bpy.data.lights.new("Directional studio key", "SUN")
    sun.energy = 2.42
    sun.angle = math.radians(5.5)
    sun.color = (1.0, 0.978, 0.936)
    lamp = bpy.data.objects.new("Directional studio key", sun)
    bpy.context.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((3.4, -4.2, -4.9)).to_track_quat("-Z", "Y").to_euler()
    light("Print fill", (-1.1, -4.3, 3.8), (0, 0, 1.12), 118, 4.3, 3.4, (1.0, 0.988, 0.965))


def render_packshot(which: str, scratch: Path, output: Path, draft: bool, threads: int) -> None:
    scene = studio(draft, SIZE, threads, STAGE)
    set_lighting(scene)
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.23
    scene.render.resolution_percentage = 42 if draft else 100
    scene.cycles.samples = 19 if draft else 65
    scene.cycles.adaptive_threshold = 0.075 if draft else 0.032
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2

    box = BOXES[0 if which == "old" else 1]
    width = (box.front[2] - box.front[0]) / 827
    carton = soft_fold_carton(box, scratch, width)
    camera(scene, (-3.1, -9.0, 4.95), (0.36, 0, 0.99), 80)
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
