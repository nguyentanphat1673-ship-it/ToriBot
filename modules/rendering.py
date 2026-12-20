"""Cycles Studio Lighting, Backdrop, and Multi-Angle Presentation Renderer for Tori-Bot."""

from __future__ import annotations

import os
import math
import bpy
from mathutils import Vector


def _aim_object_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()


def _create_area_light(
    name: str,
    location: tuple[float, float, float],
    target: tuple[float, float, float],
    energy: float,
    size: float,
    color: tuple[float, float, float],
    col: bpy.types.Collection,
) -> bpy.types.Object:
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy
    ldata.size = size
    ldata.color = color
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    col.objects.link(lobj)
    lobj.location = Vector(location)
    _aim_object_at(lobj, target)
    return lobj


def setup_studio(col: bpy.types.Collection, render_res: int = 2048, samples: int = 64) -> bpy.types.Object:
    """Configure Cycles CPU, AgX color management, seamless backdrop, and softbox lighting."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transparent_max_bounces = 8

    # Safe denoiser setup (works headless on official Blender 4.2 Linux builds)
    try:
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        scene.cycles.use_denoising = False

    scene.render.resolution_x = render_res
    scene.render.resolution_y = render_res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.15

    # Neutral soft studio world gradient
    world = bpy.data.worlds.get("ToriBot_StudioWorld") or bpy.data.worlds.new("ToriBot_StudioWorld")
    scene.world = world
    world.use_nodes = True
    wnodes = world.node_tree.nodes
    wlinks = world.node_tree.links
    wnodes.clear()
    wout = wnodes.new("ShaderNodeOutputWorld")
    bg = wnodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.86, 0.88, 0.91, 1.0)
    bg.inputs["Strength"].default_value = 0.65
    wlinks.new(bg.outputs["Background"], wout.inputs["Surface"])

    # Clean seamless floor plane catching soft contact shadows
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "Studio_Floor"
    for c in list(floor.users_collection):
        c.objects.unlink(floor)
    col.objects.link(floor)
    floor_mat = bpy.data.materials.new("Mat_Studio_Floor")
    floor_mat.use_nodes = True
    bsdf = floor_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.89, 0.90, 0.93, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.62
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.25
    floor.data.materials.append(floor_mat)

    # 3-Point Studio Softbox Lighting (+ subtle top rim for vibrant magenta cap & glossy eye catchlights)
    target = (0.0, 0.0, 0.78)
    _create_area_light("Key_Softbox", (-2.1, -2.5, 2.35), target, energy=260.0, size=1.8, color=(1.0, 0.98, 0.95), col=col)
    _create_area_light("Fill_Softbox", (2.6, -2.1, 1.65), target, energy=130.0, size=2.4, color=(0.91, 0.95, 1.0), col=col)
    _create_area_light("Rim_Light", (0.8, 2.6, 2.45), (0.0, 0.0, 0.95), energy=220.0, size=1.4, color=(1.0, 1.0, 1.0), col=col)
    _create_area_light("Top_HairLight", (0.0, -0.4, 3.2), (0.0, 0.0, 1.1), energy=95.0, size=1.5, color=(1.0, 0.99, 1.0), col=col)

    # Create primary camera
    cam_data = bpy.data.cameras.new("Studio_Camera")
    cam_data.lens = 58.0
    cam_obj = bpy.data.objects.new("Studio_Camera", cam_data)
    col.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def render_all_views(
    cam_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    actions: dict[str, bpy.types.Action],
    renders_dir: str,
) -> list[str]:
    """Render 8 high-resolution studio showcase views of Tori-Bot."""
    os.makedirs(renders_dir, exist_ok=True)
    scene = bpy.context.scene
    rendered_files: list[str] = []

    views = [
        ("01_front.png", (0.0, -3.15, 0.80), (0.0, 0.0, 0.74), 56.0, "Idle", 1),
        ("02_back.png", (0.0, 3.15, 0.84), (0.0, 0.0, 0.74), 56.0, "Idle", 1),
        ("03_left_side.png", (3.15, 0.0, 0.80), (0.0, 0.0, 0.74), 56.0, "Idle", 1),
        ("04_right_side.png", (-3.15, 0.0, 0.80), (0.0, 0.0, 0.74), 56.0, "Idle", 1),
        ("05_three_quarter.png", (-2.25, -2.55, 0.96), (0.0, 0.0, 0.76), 56.0, "Signature_Pose", 15),
        ("06_closeup_face.png", (-0.38, -1.45, 1.12), (0.0, -0.10, 1.07), 78.0, "Idle", 1),
        ("07_closeup_mechanical.png", (1.28, -1.25, 0.56), (0.28, -0.02, 0.42), 70.0, "Claw_Open_Close", 15),
        ("08_signature_pose.png", (0.0, -3.20, 0.82), (0.0, 0.0, 0.74), 56.0, "Signature_Pose", 15),
    ]

    for filename, cam_loc, target, lens, action_name, frame in views:
        if action_name in actions and arm_obj.animation_data is not None:
            arm_obj.animation_data.action = actions[action_name]
        scene.frame_set(frame)

        cam_obj.location = Vector(cam_loc)
        cam_obj.data.lens = lens
        _aim_object_at(cam_obj, target)

        filepath = os.path.join(renders_dir, filename)
        scene.render.filepath = filepath
        print(f"[Render] Rendering {filename} (action={action_name}, frame={frame}) ...")
        bpy.ops.render.render(write_still=True)
        rendered_files.append(filepath)

    # Reset scene back to Signature_Pose
    if "Signature_Pose" in actions and arm_obj.animation_data is not None:
        arm_obj.animation_data.action = actions["Signature_Pose"]
    scene.frame_set(15)
    return rendered_files
