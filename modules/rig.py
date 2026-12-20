"""Complete Articulated Skeletal Rig and Deterministic Skin Weighting for Tori-Bot.

Uses rigid 100% single-bone skinning for mechanical parts (zero warping/shearing)
and smooth normalized distance-based weights for soft clothing (lab coat, tie, trousers).
"""

from __future__ import annotations

import math
import bpy
from mathutils import Vector


def _add_bone(
    edit_bones: bpy.types.ArmatureEditBones,
    name: str,
    head: tuple[float, float, float],
    tail: tuple[float, float, float],
    parent_name: str | None = None,
    connected: bool = False,
) -> bpy.types.EditBone:
    bone = edit_bones.new(name)
    bone.head = Vector(head)
    bone.tail = Vector(tail)
    if parent_name is not None:
        bone.parent = edit_bones[parent_name]
        bone.use_connect = connected
    return bone


def _assign_rigid_weight(obj: bpy.types.Object, arm_obj: bpy.types.Object, bone_name: str) -> None:
    """Bind mesh object rigidly (weight 1.0) to a single bone."""
    if obj.type != "MESH":
        return
    obj.parent = arm_obj
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    all_indices = [v.index for v in obj.data.vertices]
    if all_indices:
        vg.add(all_indices, 1.0, "REPLACE")


def _assign_smooth_weights_by_zones(
    obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    bone_zones: list[tuple[str, Vector, float]],
    power: float = 2.6,
) -> None:
    """Assign smooth normalized vertex-group weights using inverse-distance falloff."""
    if obj.type != "MESH":
        return
    obj.parent = arm_obj
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj

    vgs = {bname: (obj.vertex_groups.get(bname) or obj.vertex_groups.new(name=bname)) for bname, _, _ in bone_zones}
    mw = obj.matrix_world

    for v in obj.data.vertices:
        wpos = mw @ v.co
        raw_weights: list[tuple[str, float]] = []
        for bname, center, radius in bone_zones:
            dist = (wpos - center).length
            w = 1.0 / ((dist / max(radius, 0.05)) ** power + 0.06)
            raw_weights.append((bname, w))

        # Keep top 4 influences for clean glTF 2.0 export compatibility
        raw_weights.sort(key=lambda item: item[1], reverse=True)
        top = raw_weights[:4]
        total = sum(w for _, w in top) + 1e-8
        for bname, w in top:
            vgs[bname].add([v.index], w / total, "REPLACE")


def build_rig(
    head_groups: dict[str, list[bpy.types.Object]],
    body_groups: dict[str, list[bpy.types.Object]],
    cloth_groups: dict[str, list[bpy.types.Object]],
    col: bpy.types.Collection,
) -> bpy.types.Object:
    """Create the full Tori-Bot armature hierarchy and bind every mesh cleanly."""
    arm_data = bpy.data.armatures.new("ToriBot_Armature_Data")
    arm_obj = bpy.data.objects.new("ToriBot_Rig", arm_data)
    col.objects.link(arm_obj)
    arm_obj.show_in_front = True

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    # Root & Spine
    _add_bone(eb, "Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.12))
    _add_bone(eb, "Pelvis", (0.0, 0.01, 0.44), (0.0, 0.01, 0.56), "Root")
    _add_bone(eb, "Spine", (0.0, 0.01, 0.56), (0.0, 0.01, 0.70), "Pelvis", True)
    _add_bone(eb, "Chest", (0.0, 0.01, 0.70), (0.0, 0.01, 0.84), "Spine", True)
    _add_bone(eb, "Neck", (0.0, 0.01, 0.84), (0.0, 0.01, 0.92), "Chest", True)
    _add_bone(eb, "Head", (0.0, 0.01, 0.92), (0.0, 0.01, 1.24), "Neck", True)

    # Head secondary controls
    _add_bone(eb, "Respirator", (0.0, -0.23, 0.942), (0.0, -0.40, 0.86), "Head")
    _add_bone(eb, "Cap", (0.0, -0.005, 1.195), (0.0, -0.005, 1.46), "Head")
    _add_bone(eb, "Eye_L", (0.091, -0.254, 1.088), (0.091, -0.32, 1.088), "Head")
    _add_bone(eb, "Eye_R", (-0.091, -0.254, 1.088), (-0.091, -0.32, 1.088), "Head")

    # Necktie chain
    _add_bone(eb, "Tie_01", (0.0, -0.18, 0.79), (0.0, -0.20, 0.69), "Chest")
    _add_bone(eb, "Tie_02", (0.0, -0.20, 0.69), (0.0, -0.21, 0.59), "Tie_01", True)
    _add_bone(eb, "Tie_03", (0.0, -0.21, 0.59), (0.0, -0.20, 0.50), "Tie_02", True)

    # Lab coat secondary swing bones
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        _add_bone(
            eb, f"Coat_Front_{side_label}_01",
            (sign * 0.24, -0.16, 0.58), (sign * 0.26, -0.18, 0.42), "Pelvis"
        )
        _add_bone(
            eb, f"Coat_Front_{side_label}_02",
            (sign * 0.26, -0.18, 0.42), (sign * 0.28, -0.20, 0.27), f"Coat_Front_{side_label}_01", True
        )
    _add_bone(eb, "Coat_Back_01", (0.0, 0.22, 0.58), (0.0, 0.24, 0.42), "Pelvis")
    _add_bone(eb, "Coat_Back_02", (0.0, 0.24, 0.42), (0.0, 0.26, 0.27), "Coat_Back_01", True)

    # Arms & Claws
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        _add_bone(eb, f"Clavicle_{side_label}", (sign * 0.08, 0.01, 0.80), (sign * 0.305, 0.01, 0.795), "Chest")
        _add_bone(eb, f"UpperArm_{side_label}", (sign * 0.305, 0.01, 0.795), (sign * 0.385, 0.01, 0.615), f"Clavicle_{side_label}", True)
        _add_bone(eb, f"Forearm_{side_label}", (sign * 0.385, 0.01, 0.615), (sign * 0.425, 0.005, 0.445), f"UpperArm_{side_label}", True)
        _add_bone(eb, f"Wrist_{side_label}", (sign * 0.425, 0.005, 0.445), (sign * 0.425, 0.005, 0.399), f"Forearm_{side_label}", True)
        _add_bone(eb, f"Claw_{side_label}_A", (sign * 0.425, 0.005, 0.399), (sign * 0.425 - 0.065, 0.005, 0.30), f"Wrist_{side_label}")
        _add_bone(eb, f"Claw_{side_label}_B", (sign * 0.425, 0.005, 0.399), (sign * 0.425 + 0.065, 0.005, 0.30), f"Wrist_{side_label}")

    # Legs & Feet
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        leg_x = sign * 0.175
        yaw = sign * math.radians(24.0)
        _add_bone(eb, f"Thigh_{side_label}", (leg_x, 0.015, 0.44), (leg_x, 0.015, 0.27), "Pelvis")
        _add_bone(eb, f"Shin_{side_label}", (leg_x, 0.015, 0.27), (leg_x, 0.015, 0.10), f"Thigh_{side_label}", True)
        _add_bone(eb, f"Foot_{side_label}", (leg_x, 0.015, 0.10), (leg_x + math.sin(yaw) * 0.09, -0.075, 0.04), f"Shin_{side_label}", True)
        _add_bone(
            eb, f"Toe_{side_label}",
            (leg_x + math.sin(yaw) * 0.09, -0.075, 0.04),
            (leg_x + math.sin(yaw) * 0.16, -0.145, 0.02),
            f"Foot_{side_label}", True
        )

    bpy.ops.object.mode_set(mode="POSE")
    for pbone in arm_obj.pose.bones:
        pbone.rotation_mode = "XYZ"
    bpy.ops.object.mode_set(mode="OBJECT")

    # --- Rigid Skinning for Mechanical Head, Body, Claws, and Shoes ---
    for bone_name, objs in head_groups.items():
        for obj in objs:
            _assign_rigid_weight(obj, arm_obj, bone_name)

    for bone_name, objs in body_groups.items():
        for obj in objs:
            _assign_rigid_weight(obj, arm_obj, bone_name)

    # --- Smooth Skinning for Clothing ---
    for obj in cloth_groups["Shirt"]:
        _assign_smooth_weights_by_zones(obj, arm_obj, [
            ("Chest", Vector((0.0, 0.0, 0.74)), 0.25),
            ("Spine", Vector((0.0, 0.0, 0.62)), 0.22),
        ])

    for obj in cloth_groups["Tie"]:
        _assign_smooth_weights_by_zones(obj, arm_obj, [
            ("Chest", Vector((0.0, -0.17, 0.81)), 0.12),
            ("Tie_01", Vector((0.0, -0.19, 0.74)), 0.14),
            ("Tie_02", Vector((0.0, -0.20, 0.64)), 0.14),
            ("Tie_03", Vector((0.0, -0.20, 0.54)), 0.14),
        ])

    for obj in cloth_groups["Trousers"]:
        _assign_smooth_weights_by_zones(obj, arm_obj, [
            ("Pelvis", Vector((0.0, 0.015, 0.48)), 0.24),
            ("Thigh_L", Vector((0.165, 0.015, 0.36)), 0.20),
            ("Shin_L", Vector((0.165, 0.015, 0.24)), 0.16),
            ("Thigh_R", Vector((-0.165, 0.015, 0.36)), 0.20),
            ("Shin_R", Vector((-0.165, 0.015, 0.24)), 0.16),
        ])

    coat_zones = [
        ("Chest", Vector((0.0, 0.02, 0.78)), 0.30),
        ("Spine", Vector((0.0, 0.02, 0.62)), 0.28),
        ("Coat_Front_L_01", Vector((0.24, -0.16, 0.50)), 0.22),
        ("Coat_Front_L_02", Vector((0.26, -0.18, 0.32)), 0.20),
        ("Coat_Front_R_01", Vector((-0.24, -0.16, 0.50)), 0.22),
        ("Coat_Front_R_02", Vector((-0.26, -0.18, 0.32)), 0.20),
        ("Coat_Back_01", Vector((0.0, 0.22, 0.50)), 0.28),
        ("Coat_Back_02", Vector((0.0, 0.24, 0.32)), 0.26),
    ]
    for obj in cloth_groups["CoatBody"]:
        _assign_smooth_weights_by_zones(obj, arm_obj, coat_zones, power=2.4)

    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        sleeve_zones = [
            ("Chest", Vector((sign * 0.22, 0.01, 0.80)), 0.20),
            (f"UpperArm_{side_label}", Vector((sign * 0.34, 0.01, 0.70)), 0.20),
            (f"Forearm_{side_label}", Vector((sign * 0.40, 0.005, 0.55)), 0.18),
        ]
        for obj in cloth_groups[f"Sleeve_{side_label}"]:
            _assign_smooth_weights_by_zones(obj, arm_obj, sleeve_zones, power=2.8)

    return arm_obj
