"""Matte paperboard finish and a clean studio surface for carton packshots."""

import bpy

from build_studio_packaging import linear_rgb


def paperboard(models) -> None:
    materials = {material for obj, _ in models for material in obj.data.materials}
    for material in materials:
        nodes = material.node_tree.nodes
        surface = nodes["Principled BSDF"]
        for link in list(surface.inputs["Roughness"].links):
            material.node_tree.links.remove(link)
        surface.inputs["Roughness"].default_value = 0.86
        surface.inputs["Specular IOR Level"].default_value = 0.14
        surface.inputs["Coat Weight"].default_value = 0.0
        for node in nodes:
            if node.type == "BUMP":
                node.inputs["Strength"].default_value = 0.045
                node.inputs["Distance"].default_value = 0.00065
            elif node.type == "TEX_NOISE":
                node.inputs["Scale"].default_value = 570
                node.inputs["Detail"].default_value = 1.2
        if "paper cut edge" in material.name:
            surface.inputs["Base Color"].default_value = linear_rgb("#eee6d8")
        elif "uncoated interior" in material.name:
            surface.inputs["Base Color"].default_value = linear_rgb("#f2eee6")


def paper_stage(scene, color: str = "#f8f4ef") -> None:
    material = bpy.data.materials["Matte sweep"]
    surface = material.node_tree.nodes["Principled BSDF"]
    for channel in ("Normal", "Roughness"):
        for link in list(surface.inputs[channel].links):
            material.node_tree.links.remove(link)
    base = linear_rgb(color)
    surface.inputs["Base Color"].default_value = base
    surface.inputs["Emission Color"].default_value = base
    surface.inputs["Emission Strength"].default_value = 0.12
    surface.inputs["Roughness"].default_value = 0.96
    surface.inputs["Specular IOR Level"].default_value = 0.0
    surface.inputs["Coat Weight"].default_value = 0.0
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
