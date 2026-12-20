"""Master Build Script for Tori-Bot 3D Tribute Model (Blender 4.2+ LTS).

Usage (headless):
    blender --background --python build.py
"""

from __future__ import annotations

import os
import sys
import bpy

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from modules.materials import create_all_materials
from modules.head import build_head
from modules.body import build_body
from modules.clothing import build_clothing
from modules.rig import build_rig
from modules.animations import build_all_animations
from modules.rendering import setup_studio, render_all_views


def _clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _new_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def _export_glb(filepath: str, studio_col: bpy.types.Collection) -> None:
    """Export rigged Tori-Bot character (excluding studio floor/lights/camera) with embedded textures & animations."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.name in {o.name for o in studio_col.objects}:
            continue
        if obj.type in {"MESH", "ARMATURE"}:
            obj.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_skins=True,
        export_all_influences=False,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_nla_strips=True,
        export_bake_animation=True,
        export_force_sampling=True,
    )
    print(f"[Export] Saved GLB -> {filepath}")


def main() -> None:
    out_dir = os.environ.get("TORIBOT_OUT_DIR", os.path.join(ROOT_DIR, "output"))
    tex_dir = os.path.join(out_dir, "Textures")
    renders_dir = os.path.join(out_dir, "Renders")
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(tex_dir, exist_ok=True)
    os.makedirs(renders_dir, exist_ok=True)

    tex_res = int(os.environ.get("TORIBOT_TEXTURE_RES", "2048"))
    render_res = int(os.environ.get("TORIBOT_RENDER_RES", "2048"))
    render_samples = int(os.environ.get("TORIBOT_RENDER_SAMPLES", "64"))
    skip_renders = os.environ.get("TORIBOT_SKIP_RENDERS", "0") == "1"

    print(f"[ToriBot] Starting build (tex_res={tex_res}, render_res={render_res}, samples={render_samples})")
    _clear_scene()

    col_head = _new_collection("01_Head_And_Cap")
    col_body = _new_collection("02_Robotic_Body")
    col_cloth = _new_collection("03_Clothing")
    col_rig = _new_collection("04_Armature_Rig")
    col_studio = _new_collection("05_Studio_Lighting")

    print("[ToriBot] Generating procedural PBR textures & materials...")
    mats = create_all_materials(textures_dir=tex_dir, texture_res=tex_res)

    print("[ToriBot] Building head, eyes, respirator, filters, and magenta TORI cap...")
    head_groups = build_head(mats, col_head)

    print("[ToriBot] Building mechanical body, arms, C-claws, legs, and polished shoes...")
    body_groups = build_body(mats, col_body)

    print("[ToriBot] Building oversized white lab coat, shirt, striped tie, and trousers...")
    cloth_groups = build_clothing(mats, col_cloth)

    print("[ToriBot] Building articulated armature rig and assigning skin weights...")
    arm_obj = build_rig(head_groups, body_groups, cloth_groups, col_rig)

    print("[ToriBot] Building 8 named animation clips...")
    actions = build_all_animations(arm_obj)

    print("[ToriBot] Configuring Cycles studio lighting and camera...")
    cam_obj = setup_studio(col_studio, render_res=render_res, samples=render_samples)

    # Save master editable Blender project
    blend_path = os.path.join(out_dir, "ToriBot_Master.blend")
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Save] Saved Blender master project -> {blend_path}")

    # Export GLB with embedded textures & animations
    glb_path = os.path.join(out_dir, "ToriBot_Rigged.glb")
    _export_glb(glb_path, col_studio)

    # Render studio presentation shots
    if not skip_renders:
        render_all_views(cam_obj, arm_obj, actions, renders_dir)

    print("[ToriBot] Build complete!")


if __name__ == "__main__":
    main()
