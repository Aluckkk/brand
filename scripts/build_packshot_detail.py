#!/usr/bin/env python3
"""Render the SKYROKU top-tuck closure under directional studio light."""

import argparse
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_studio_packaging import ASSETS, BOXES, camera, light, studio
from packshot_paper import paper_stage, paperboard
from soft_fold_carton import soft_fold_carton


def render_detail(scratch: Path, output: Path, draft: bool, threads: int) -> None:
    scene = studio(draft, (1680, 1130), threads, "#f8f4ef")
    scene.render.resolution_percentage = 42 if draft else 100
    scene.cycles.samples = 14 if draft else 56
    scene.cycles.adaptive_threshold = 0.075 if draft else 0.029
    scene.cycles.diffuse_bounces = 2
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = 0.10
    paper_stage(scene)
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Strength"].default_value = 0.69

    for lamp in [obj for obj in scene.objects if obj.type == "LIGHT"]:
        bpy.data.objects.remove(lamp, do_unlink=True)
    key_data = bpy.data.lights.new("Soft directional key", "SUN")
    key_data.energy = 1.65
    key_data.angle = math.radians(9)
    key = bpy.data.objects.new(key_data.name, key_data)
    bpy.context.collection.objects.link(key)
    key.rotation_euler = Vector((0.68, -0.40, -1)).to_track_quat("-Z", "Y").to_euler()
    light("White fill card", (0.7, 5.2, 2.2), (0, 1.63, 0.45), 85, 3.2, 3.6)

    carton = BOXES[1]
    opened = soft_fold_carton(carton, scratch, 1.0, opening=126)
    paperboard(opened)
    depth = carton.proportions[2]
    on_back = Matrix.Translation((0, 0, depth / 2)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    for panel, _ in opened:
        panel.matrix_world = on_back @ panel.matrix_world
    camera(scene, (1.46, 5.45, 3.87), (0.08, 1.23, 0.58), 47)
    view = scene.camera
    view.rotation_euler = (view.rotation_euler.to_quaternion() @ Quaternion((0, 0, 1), math.pi)).to_euler()
    view.data.type = "ORTHO"
    view.data.ortho_scale = 3.74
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
