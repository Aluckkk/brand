#!/usr/bin/env python3
"""Render the original SKYROKU print panels on matte folding cartons in Blender.

Run from the repository with:
    blender -b -t 4 --python scripts/build_studio_packaging.py
Use -- --draft --output /tmp/skyroku-draft for smaller lighting proofs.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from PIL import Image

SCRIPTS = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
from build_folded_packaging import ASSETS, BOXES, EDGE_INSET, Box

PAPER = "#faf8f1"
MINT = "#a3d0c8"
LID_THICKNESS = 0.012
LID_GAP = 0.0035


def linear_rgb(hex_code: str) -> tuple[float, float, float, float]:
    values = [int(hex_code[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    channels = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in values]
    return (*channels, 1.0)


def paper_material(name: str, color: str, texture: Path | None = None, *, grain: float = 1) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = linear_rgb(color)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    surface = nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = linear_rgb(color)
    surface.inputs["Roughness"].default_value = 0.69
    surface.inputs["Specular IOR Level"].default_value = 0.26
    surface.inputs["Coat Weight"].default_value = 0.035
    surface.inputs["Coat Roughness"].default_value = 0.79
    if texture is not None:
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(texture), check_existing=True)
        image.extension = "EXTEND"
        image.interpolation = "Linear"
        links.new(image.outputs["Color"], surface.inputs["Base Color"])
    if grain:
        coordinates = nodes.new("ShaderNodeTexCoord")
        fiber = nodes.new("ShaderNodeTexNoise")
        fiber.inputs["Scale"].default_value = 142
        fiber.inputs["Detail"].default_value = 2.4
        fiber.inputs["Roughness"].default_value = 0.69
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.17 * grain
        bump.inputs["Distance"].default_value = 0.012
        links.new(coordinates.outputs["Object"], fiber.inputs["Vector"])
        links.new(fiber.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], surface.inputs["Normal"])
        roughness = nodes.new("ShaderNodeMapRange")
        roughness.inputs["To Min"].default_value = 0.58
        roughness.inputs["To Max"].default_value = 0.81
        links.new(fiber.outputs["Fac"], roughness.inputs["Value"])
        links.new(roughness.outputs["Result"], surface.inputs["Roughness"])
    return material


def artwork_panels(box: Box, scratch: Path) -> dict[str, Path]:
    front_x, top, front_end, bottom = box.front
    opposite = (front_end, top, front_end + box.left[2] - box.left[0], bottom)
    panels = {"front": box.front, "left": box.left, "right": opposite, "top": box.lid}
    result = {}
    with Image.open(ASSETS / box.source) as source:
        artwork = source.convert("RGBA")
    if box.source == "pack-cup.png":
        # The cutter strokes are on uniform mint, outside the printed design.
        mint = artwork.getpixel((3700, 1720))
        artwork.paste(mint, (3865, 1707, 4365, 1959))
        artwork.paste(mint, (396, 220, 1874, 317))
    for face, panel in panels.items():
        x1, y1, x2, y2 = panel
        print_area = artwork.crop((x1 + EDGE_INSET, y1 + EDGE_INSET, x2 - EDGE_INSET, y2 - EDGE_INSET))
        if face == "top" and box.lid_on_back:
            print_area = print_area.transpose(Image.Transpose.ROTATE_180)
        matte = Image.new("RGB", print_area.size, PAPER)
        matte.paste(print_area, mask=print_area.getchannel("A"))
        result[face] = scratch / f"{Path(box.source).stem}-{face}.png"
        matte.save(result[face])
    return result


def block(name: str, dimensions: tuple[float, float, float], materials: list,
          radius: float, *, z_min: float = 0, printed_height: float | None = None) -> bpy.types.Object:
    width, depth, height = dimensions
    x, y = width / 2, depth / 2
    z_bottom, z_top = z_min, z_min + height
    vertices = [(-x, -y, z_bottom), (x, -y, z_bottom), (x, y, z_bottom), (-x, y, z_bottom),
                (-x, -y, z_top), (x, -y, z_top), (x, y, z_top), (-x, y, z_top)]
    faces = [(0, 1, 5, 4), (3, 0, 4, 7), (1, 2, 6, 5), (4, 5, 6, 7), (2, 3, 7, 6), (3, 2, 1, 0)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    model = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(model)
    for material in materials:
        mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="Print panels")
    for polygon in mesh.polygons:
        polygon.use_smooth = True
        polygon.material_index = polygon.index if polygon.index < len(materials) else 0
        for loop in polygon.loop_indices:
            px, py, pz = vertices[mesh.loops[loop].vertex_index]
            if polygon.index == 0:
                u, v = 0.5 + px / width, pz / (printed_height or height)
            elif polygon.index == 1:
                u, v = 0.5 - py / depth, pz / (printed_height or height)
            elif polygon.index == 2:
                u, v = 0.5 + py / depth, pz / (printed_height or height)
            elif polygon.index == 3:
                u, v = 0.5 + px / width, 0.5 + py / depth
            else:
                u, v = 0.5 - px / width, pz / (printed_height or height)
            uv.data[loop].uv = (u, v)
    fold = model.modifiers.new("Rounded paper folds", "BEVEL")
    fold.width = radius
    fold.segments = 4
    fold.limit_method = "ANGLE"
    if len(materials) > 6:
        fold.material = 6
    weights = model.modifiers.new("Face-weighted fold normals", "WEIGHTED_NORMAL")
    weights.keep_sharp = True
    weights.weight = 30
    return model


def carton(box: Box, scratch: Path, width: float, position=(0, 0, 0), angle=0) -> list:
    _, height_ratio, depth_ratio = box.proportions
    height, depth = height_ratio * width, depth_ratio * width
    print_paths = artwork_panels(box, scratch)
    front, left, right, top = [
        paper_material(f"{box.output} {face}", PAPER, print_paths[face])
        for face in ("front", "left", "right", "top")
    ]
    raw_edge = paper_material(f"{box.output} folded edge", PAPER if box.source == "pack-before.png" else MINT)
    unprinted = paper_material(f"{box.output} board", PAPER)
    seam = paper_material(f"{box.output} flap shadow", "#49655b" if box.source != "pack-before.png" else "#615d4f", grain=0)
    thickness = LID_THICKNESS * width
    gap = LID_GAP * width
    body = block(f"{box.output} carton", (width, depth, height - thickness - gap),
                 [front, left, right, raw_edge, unprinted, unprinted, raw_edge],
                 0.014 * width, printed_height=height)
    lid = block(f"{box.output} lid", (width, depth, thickness),
                [front, left, right, top, raw_edge, unprinted, raw_edge], 0.0048 * width,
                z_min=height - thickness, printed_height=height)
    inner = block(f"{box.output} tuck flap", (width * 0.974, depth * 0.974, gap * 2),
                  [seam], gap / 2, z_min=height - thickness - gap * 1.5)
    for obj in (body, lid, inner):
        obj.location = position
        obj.rotation_euler.z = math.radians(angle)
    bpy.context.view_layer.update()
    return [(body, height), (lid, height)]


def light(name: str, location: tuple, target: tuple, energy: float, width: float,
          length: float, color: tuple = (1.0, 1.0, 1.0)) -> None:
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "RECTANGLE"
    data.size, data.size_y = width, length
    data.color = color
    lamp = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(lamp)
    lamp.location = location
    lamp.rotation_euler = (Vector(target) - lamp.location).to_track_quat("-Z", "Y").to_euler()


def studio(draft: bool, size: tuple[int, int], threads: int, backdrop: str):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24 if draft else 112
    scene.cycles.adaptive_threshold = 0.048 if draft else 0.021
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 42 if draft else 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 30
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.32

    world = bpy.data.worlds.new("Soft neutral ambient")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.9, 0.92, 0.88, 1)
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.52
    scene.world = world

    backdrop_material = paper_material("Matte sweep", backdrop, grain=0.25)
    floor_surface = backdrop_material.node_tree.nodes.get("Principled BSDF")
    floor_surface.inputs["Emission Color"].default_value = linear_rgb(backdrop)
    floor_surface.inputs["Emission Strength"].default_value = 0.11
    bpy.ops.mesh.primitive_plane_add(size=200)
    ground = bpy.context.object
    ground.name = "Seamless studio sweep"
    ground.data.materials.append(backdrop_material)

    light("Right daylight softbox", (3.0, -3.5, 4.4), (0, 0, 1.45), 245, 2.5, 3.4, (1.0, 0.974, 0.932))
    light("Camera bounce", (-3.4, -3.7, 2.8), (0, 0, 1.2), 42, 3.4, 4.0, (0.95, 0.981, 1.0))
    light("Top edge bounce", (-0.8, 2.6, 4.6), (0, 0, 1.6), 88, 3.2, 2.1, (0.984, 1.0, 0.967))
    return scene


def camera(scene, location: tuple, target: tuple, zoom: float) -> None:
    data = bpy.data.cameras.new("Studio camera")
    data.lens = zoom
    data.clip_end = 120
    camera_obj = bpy.data.objects.new("Studio camera", data)
    bpy.context.collection.objects.link(camera_obj)
    camera_obj.location = location
    camera_obj.rotation_euler = (Vector(target) - camera_obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera_obj
    bpy.context.view_layer.update()


def frame_info(scene, models):
    points = [world_to_camera_view(scene, scene.camera, obj.matrix_world @ Vector(corner))
              for obj, _ in models for corner in obj.bound_box]
    print("Frame bounds:", [round(bound, 3) for bound in (
        min(p.x for p in points), min(p.y for p in points), max(p.x for p in points), max(p.y for p in points))],
        flush=True)


def shot(which: str, draft: bool, threads: int, scratch: Path, output: Path) -> None:
    pair = which in {"faucet-before", "faucet-after"}
    if pair:
        scene = studio(draft, (1400, 1220), threads, "#f2f0e9")
        index = 0 if which == "faucet-before" else 1
        specification = BOXES[index]
        width = (specification.front[2] - specification.front[0]) / 827
        models = carton(specification, scratch, width)
        camera(scene, (-2.9, -5.9, 3.05), (-0.06, 0, 0.99), 77)
    elif which == "family":
        scene = studio(draft, (2200, 1320), threads, "#d9e9df")
        podium_ink = paper_material("Ivory display riser", "#f4efe3", grain=0.35)
        podium = block("Display riser", (4.15, 2.40, 0.22), [podium_ink], 0.046)
        podium.location.y = 0.13
        models = carton(BOXES[2], scratch, 1.15, (-0.79, 0.22, 0.22), -4)
        models += carton(BOXES[3], scratch, 0.91, (0.83, -0.38, 0.22), 7)
        camera(scene, (-2.9, -7.7, 4.3), (0, 0, 1.60), 42)
    else:
        scene = studio(draft, (1600, 800), threads, "#eaf1e9")
        models = carton(BOXES[1], scratch, 1.0)
        camera(scene, (-1.88, -3.5, 3.07), (-0.04, 0, 1.85), 85)
    frame_info(scene, models)
    scene.render.filepath = str(output / f"{which}.png")
    bpy.ops.render.render(write_still=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--output", type=Path, default=ASSETS / "studio")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--shot", nargs="+", choices=["faucet-before", "faucet-after", "family", "fold-detail"],
                        default=["faucet-before", "faucet-after", "family", "fold-detail"])
    tail = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parser.parse_args(tail)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-studio-") as work:
        for which in args.shot:
            shot(which, args.draft, args.threads, Path(work), output)


if __name__ == "__main__":
    main()
