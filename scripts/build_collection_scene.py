#!/usr/bin/env python3
"""Render an editorial composition of three SKYROKU folding cartons.

Run from the repository with:
    blender -b -t 4 --python scripts/build_collection_scene.py
Use -- --draft to write a lighting proof to the chosen --output path.
"""

from __future__ import annotations

import argparse
from math import cos, pi, sin
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_studio_packaging import (
    ASSETS, BOXES, block, camera, carton, frame_info, light, paper_material, studio,
)

SIZE = (2400, 1440)


def riser(name, dimensions, location, color, radius):
    material = paper_material(name, color, grain=0.14)
    obj = block(name, dimensions, [material], radius)
    obj.location = location
    return obj


def arch():
    """Create an upright thin platform backdrop with a semicircular crown."""
    radius = 1.5
    springline = 2.05
    profile = [(-radius, 0), (radius, 0)]
    profile += [(radius * cos(i * pi / 44), springline + radius * sin(i * pi / 44))
                for i in range(45)]
    contours = [(x - 1.35, y, z) for y in (1.64, 1.82) for x, z in profile]
    count = len(profile)
    faces = [tuple(range(count)), tuple(reversed(range(count, 2 * count)))]
    faces += [(i, i + count, (i + 1) % count + count, (i + 1) % count) for i in range(count)]
    mesh = bpy.data.meshes.new("Backdrop arch")
    mesh.from_pydata(contours, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("Backdrop arch", mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(paper_material("Backdrop ivory", "#fff6e7", grain=0.12))
    rounding = obj.modifiers.new("Soft edge", "BEVEL")
    rounding.width, rounding.segments = 0.038, 4
    obj.modifiers.new("Even surface normals", "WEIGHTED_NORMAL")


def sweep():
    """Continue the floor color into a curved wall behind the set."""
    profile = [(-20, 0.002)]
    profile += [(3.0 + 2.0 * sin(i * pi / 48), 0.002 + 2.0 * (1 - cos(i * pi / 48)))
                for i in range(25)]
    profile.append((5.0, 10))
    points = [(x, y, z) for y, z in profile for x in (-30, 30)]
    faces = [(i, i + 1, i + 3, i + 2) for i in range(0, len(points) - 2, 2)]
    mesh = bpy.data.meshes.new("Seamless backdrop")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    ramp = bpy.data.objects.new("Seamless backdrop", mesh)
    bpy.context.collection.objects.link(ramp)
    mesh.materials.append(bpy.data.materials["Matte sweep"])
    for face in mesh.polygons:
        face.use_smooth = True
    bpy.data.objects.remove(bpy.data.objects["Seamless studio sweep"], do_unlink=True)


def compose(draft, threads, texture_dir, output):
    scene = studio(draft, SIZE, threads, "#dcefe6")
    scene.render.resolution_percentage = 32 if draft else 100
    scene.cycles.samples = 22 if draft else 80
    scene.cycles.adaptive_threshold = 0.044 if draft else 0.023
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.29
    floor = bpy.data.materials["Matte sweep"].node_tree.nodes.get("Principled BSDF")
    floor.inputs["Emission Strength"].default_value = 0.22
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.49
    sweep()

    for name, energy in (("Right daylight softbox", 185), ("Camera bounce", 40), ("Top edge bounce", 51)):
        bpy.data.lights[name].energy = energy
    bpy.data.objects["Right daylight softbox"].location.x = 4.1
    light("Arch bounce", (-3.8, 0.45, 4.5), (-1.35, 1.75, 2.1), 29, 3.0, 3.0, (1.0, 0.96, 0.88))
    arch()

    riser("Raised cream display", (1.57, 1.44, 0.47), (-1.76, 0.43, 0), "#fff5e4", 0.065)
    riser("Low mint display", (1.72, 1.66, 0.16), (0.08, -0.65, 0), "#c4e8d8", 0.066)
    riser("Raised pastel display", (1.46, 1.40, 0.70), (1.84, 0.41, 0), "#e9f5ea", 0.072)

    models = carton(BOXES[2], texture_dir, 1.02, (-1.72, 0.48, 0.47), -5)
    models += carton(BOXES[1], texture_dir, 1.10, (0.06, -0.61, 0.16), 8)
    models += carton(BOXES[3], texture_dir, 0.89, (1.81, 0.46, 0.70), -8)
    camera(scene, (-1.45, -10.9, 4.45), (0.02, 0.0, 1.63), 49)
    frame_info(scene, models)
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output", type=Path, default=ASSETS / "studio" / "collection.png")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-collection-") as work:
        compose(args.draft, args.threads, Path(work), output)


if __name__ == "__main__":
    main()
