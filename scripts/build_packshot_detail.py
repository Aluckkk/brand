#!/usr/bin/env python3
"""Render the SKYROKU top-tuck closure under directional studio light."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_studio_packaging import ASSETS, BOXES, camera, light, studio
from soft_fold_carton import soft_fold_carton


def render_detail(scratch: Path, output: Path, draft: bool, threads: int) -> None:
    scene = studio(draft, (1680, 1130), threads, "#dde7dc")
    scene.render.resolution_percentage = 42 if draft else 100
    scene.cycles.samples = 15 if draft else 52
    scene.cycles.adaptive_threshold = 0.075 if draft else 0.035
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.18
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (1, 0.99, 0.96, 1)
    background.inputs["Strength"].default_value = 0.33

    for lamp in [obj for obj in scene.objects if obj.type == "LIGHT"]:
        bpy.data.objects.remove(lamp, do_unlink=True)
    light("Directional window key", (5.4, 2.6, 6.4), (0, 0, 1.9), 980, 0.85, 0.98,
          (1, 0.974, 0.925))
    sweep = bpy.data.materials["Matte sweep"].node_tree.nodes.get("Principled BSDF")
    sweep.inputs["Emission Strength"].default_value = 0.025

    soft_fold_carton(BOXES[1], scratch, 1.0, angle=9, opening=102)
    camera(scene, (-3.55, 2.65, 5.12), (-0.15, -0.19, 1.52), 34)
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--threads", type=int, default=3)
    parser.add_argument("--output", type=Path, default=ASSETS / "packshots" / "open-detail.png")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-packshot-detail-") as directory:
        render_detail(Path(directory), output, args.draft, args.threads)


if __name__ == "__main__":
    main()
