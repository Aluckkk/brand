#!/usr/bin/env python3
"""Rounded standing folds for SKYROKU's printed top-opening cartons.

Import soft_fold_carton for a studio or photo composite. To render the
two-box structure detail, run blender -b --python scripts/soft_fold_carton.py.
"""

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

from top_tuck_carton import (
    ASSETS,
    BOXES,
    Box,
    camera,
    light,
    linear_rgb,
    mesh_object,
    panel,
    studio,
    top_tuck_carton,
)

FOLD_RADIUS = 0.016
ARC_STEPS = 6


def perimeter(width, depth, radius, inset=0):
    """Unwrap each panel across its flat face and half of each rounded fold."""
    axes = ((((1, 0), (0, -1)), width, depth),
            (((0, 1), (1, 0)), depth, width),
            (((-1, 0), (0, 1)), width, depth),
            (((0, -1), (-1, 0)), depth, width))
    rounded = radius - inset
    points, directions, segments = [], [], []
    for side, ((along, normal), breadth, across) in enumerate(axes):
        straight = breadth - 2 * radius
        arc = rounded * math.pi / 4
        panel_length = straight + 2 * arc
        bends = ((-1, -math.pi / 4), (1, 0))
        face_points = []
        for sign, start in bends:
            for step in range(ARC_STEPS + 1):
                theta = start + math.pi * step / (4 * ARC_STEPS)
                sin, cos = math.sin(theta), math.cos(theta)
                u = sign * straight / 2 + rounded * sin
                v = across / 2 - radius + rounded * cos
                dist = rounded * (theta - start) + (straight + arc if sign > 0 else 0)
                face_points.append((
                    (along[0] * u + normal[0] * v, along[1] * u + normal[1] * v),
                    (along[0] * sin + normal[0] * cos, along[1] * sin + normal[1] * cos),
                    dist / panel_length,
                ))
        first = len(points)
        points.extend(row[0] for row in face_points[:-1])
        directions.extend(row[1] for row in face_points[:-1])
        for offset, (p0, p1) in enumerate(zip(face_points, face_points[1:])):
            segments.append((first + offset, first + offset + 1, side, p0[2], p1[2]))

    count = len(points)
    return points, directions, [
        (left, right % count, side, u0, u1) for left, right, side, u0, u1 in segments
    ]


def curved_shell(width, depth, height, thickness, materials):
    """Make one hollow sleeve with continuous printed quarter-circle corners."""
    radius = width * FOLD_RADIUS
    lip = thickness * 0.26
    rings = []
    for center, angles in ((lip, (-90, -60, -30, 0)), (height - lip, (0, 30, 60, 90))):
        for degrees in angles:
            theta = math.radians(degrees)
            inset = lip * (1 - math.cos(theta))
            rings.append((center + lip * math.sin(theta), inset, theta))
    rings += [(height, thickness, 0), (thickness, thickness, 0)]

    outline, _, _ = perimeter(width, depth, radius)
    count = len(outline)
    vertices, arc_normals, sweeps = [], [], []
    for z, inset, angle in rings:
        outline, direction, segments = perimeter(width, depth, radius, inset)
        vertices.extend((x, y, z) for x, y in outline)
        arc_normals.append([(x * math.cos(angle), y * math.cos(angle), math.sin(angle))
                            for x, y in direction])
        sweeps.append(segments)

    faces, uvs, normals, material_indexes = [], [], [], []
    for ring in range(len(rings) - 1):
        for first, next_, side, u0, u1 in sweeps[ring]:
            face = (ring * count + first, ring * count + next_,
                    (ring + 1) * count + next_, (ring + 1) * count + first)
            if ring < 7:
                v0, v1 = rings[ring][0] / height, rings[ring + 1][0] / height
                next_u0, next_u1 = sweeps[ring + 1][first][3:]
                face_uv = ((u0, v0), (u1, v0), (next_u1, v1), (next_u0, v1))
                face_normals = (arc_normals[ring][first], arc_normals[ring][next_],
                                arc_normals[ring + 1][next_], arc_normals[ring + 1][first])
                material_index = side
            elif ring == 7:
                face_uv, face_normals, material_index = ((0, 0),) * 4, ((0, 0, 1),) * 4, 5
            else:
                # The inner wall winds down and points toward the hollow.
                a, b = arc_normals[ring][first], arc_normals[ring][next_]
                normal_a, normal_b = (-a[0], -a[1], 0), (-b[0], -b[1], 0)
                face_uv, face_normals, material_index = ((0, 0),) * 4, (normal_a, normal_b, normal_b, normal_a), 4
            faces.append(face)
            uvs.extend(face_uv)
            normals.extend(face_normals)
            material_indexes.append(material_index)

    for ring, reverse in ((0, True), (len(rings) - 1, False)):
        indexes = tuple(range(ring * count, (ring + 1) * count))
        faces.append(indexes[::-1] if reverse else indexes)
        uvs.extend(((0, 0),) * count)
        normals.extend(((0, 0, -1 if reverse else 1),) * count)
        material_indexes.append(4)

    sleeve = mesh_object("Printed sleeve with curved standing folds", vertices, faces, materials)
    uv = sleeve.data.uv_layers.new(name="Continuous dieline UV")
    for loop, point in zip(uv.data, uvs, strict=True):
        loop.uv = point
    for face, index in zip(sleeve.data.polygons, material_indexes, strict=True):
        face.material_index = index
        face.use_smooth = True
    sleeve.data.normals_split_custom_set(normals)
    return sleeve


def lid_with_soft_corners(box, width, depth, height, thickness, opening, materials):
    direction = -1 if box.lid_on_back else 1
    theta = math.radians(opening)
    heading = Vector((0, direction * math.cos(theta), math.sin(theta)))
    outward = Vector((0, -direction * math.sin(theta), math.cos(theta)))
    # Slightly above the standing paper lip, sharing the same hinge and tab as the source carton.
    hinge = Vector((0, -direction * depth / 2, height + width * 0.0004))
    lid_span = depth - thickness * 0.8
    lid_width = width - thickness * 0.56
    profile, _, _ = perimeter(lid_width, lid_span, width * FOLD_RADIUS)
    points = [tuple(hinge + Vector((x, 0, 0)) + heading * (y + lid_span / 2))
              for x, y in profile]
    uv = [(x / lid_width + .5, direction * y / lid_span + .5) for x, y in profile]
    return panel("Hinged printed lid with soft cut corners", points, uv, outward,
                 *materials, thickness)


def soft_fold_carton(
    box: Box, scratch: Path, width: float, position=(0, 0, 0), angle=0, *, opening: float = 0,
) -> list[tuple[bpy.types.Object, float]]:
    """Place a softly creased top-tuck carton using the original panel artwork."""
    objects = top_tuck_carton(box, scratch, width, position, angle, opening=opening)
    body, height = objects[0]
    lid, _ = objects[1]
    _, _, depth_ratio = box.proportions
    depth, thickness = width * depth_ratio, width * 0.0057
    rim_material = body.data.materials[5]
    rim_surface = rim_material.node_tree.nodes.get("Principled BSDF")
    rim_surface.inputs["Base Color"].default_value = linear_rgb("#dad6c8")
    rim_surface.inputs["Specular IOR Level"].default_value = 0.2
    rounded_body = curved_shell(width, depth, height, thickness, list(body.data.materials))
    rounded_lid = lid_with_soft_corners(box, width, depth, height, thickness, opening, list(lid.data.materials))
    for target, source in ((rounded_body, body), (rounded_lid, lid)):
        target.location = source.location
        target.rotation_euler = source.rotation_euler
        bpy.data.objects.remove(source, do_unlink=True)
    bpy.context.view_layer.update()
    return [(rounded_body, height), (rounded_lid, height), *objects[2:]]


def study(scratch, output, draft, threads):
    scene = studio(draft, (1740, 1010), threads, "#eeebe1")
    scene.render.resolution_percentage = 47 if draft else 100
    scene.cycles.samples = 17 if draft else 67
    scene.cycles.adaptive_threshold = 0.065 if draft else 0.027
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.33

    sweep = bpy.data.materials["Matte sweep"].node_tree.nodes.get("Principled BSDF")
    sweep.inputs["Emission Color"].default_value = linear_rgb("#ece6df")
    sweep.inputs["Emission Strength"].default_value = 0.13
    for name, energy in (("Right daylight softbox", 145), ("Camera bounce", 31), ("Top edge bounce", 58)):
        bpy.data.lights[name].energy = energy
    light("Window strip", (-3.3, -0.7, 4.2), (0, 0, 1.6), 67, 2.8, 3.8, (1, .976, .936))
    box = BOXES[1]
    right = Vector((6.2, 2.23, 0)).normalized()
    top_tuck_carton(box, scratch, 1, -0.66 * right)
    soft_fold_carton(box, scratch, 1, 0.66 * right)
    camera(scene, (2.23, -6.2, 4.0), (0, 0, 1.6), 89)
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 2.79
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--threads", type=int, default=3)
    parser.add_argument("--output", type=Path, default=ASSETS / "soft-folds" / "edge-study.png")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="skyroku-fold-study-") as scratch:
        study(Path(scratch), args.output.resolve(), args.draft, args.threads)


if __name__ == "__main__":
    main()
