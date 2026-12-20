"""Mechanical Body, Articulated Arms, C-Claw Hands, Legs, Ankles, and Polished Shoes for Tori-Bot."""

from __future__ import annotations

import math
import bpy
import bmesh
from mathutils import Vector, Euler


def _ensure_smooth_and_uv(obj: bpy.types.Object) -> None:
    mesh = obj.data
    if isinstance(mesh, bpy.types.Mesh):
        for poly in mesh.polygons:
            poly.use_smooth = True
        if not mesh.uv_layers:
            mesh.uv_layers.new(name="UVMap")
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        try:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.cube_project(cube_size=1.0)
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            if bpy.context.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")


def _link_obj(obj: bpy.types.Object, col: bpy.types.Collection, mat: bpy.types.Material | None = None) -> bpy.types.Object:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if mat is not None:
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
    _ensure_smooth_and_uv(obj)
    return obj


def _add_subsurf(obj: bpy.types.Object, levels: int = 1, render_levels: int = 2) -> None:
    mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod.levels = levels
    mod.render_levels = render_levels


def _build_claw_jaw(
    name: str,
    pivot: Vector,
    side_sign: float,
    jaw_sign: float,
    mat: bpy.types.Material,
    col: bpy.types.Collection,
) -> bpy.types.Object:
    """Build one sculpted curved C-claw jaw matching the reference mechanical pincers."""
    bm = bmesh.new()
    steps = 22
    radius = 0.068
    half_thick_y = 0.020
    half_width_r = 0.015

    # Arc runs from pivot side around toward tip pointing back toward center
    rings: list[list[bmesh.types.BMVert]] = []
    for i in range(steps + 1):
        t = i / steps
        # Start near inner base (angle 0), sweep outward then curl back inward
        ang = jaw_sign * (0.18 + t * 2.28)
        # Slightly thicker near wrist hub, tapered near jaw tip
        w = half_width_r * (1.12 - 0.25 * t)
        ht = half_thick_y * (1.05 - 0.15 * t)
        cx = pivot.x + radius * math.sin(ang)
        cy = pivot.y
        cz = pivot.z - radius * (1.0 - math.cos(ang)) * 0.92 - 0.018

        nx = math.sin(ang)
        nz = math.cos(ang) * 0.92
        ring = [
            bm.verts.new((cx - nx * w, cy - ht, cz - nz * w)),
            bm.verts.new((cx + nx * w, cy - ht, cz + nz * w)),
            bm.verts.new((cx + nx * w, cy + ht, cz + nz * w)),
            bm.verts.new((cx - nx * w, cy + ht, cz - nz * w)),
        ]
        rings.append(ring)

    for i in range(steps):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))

    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.004, segments=3, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    _add_subsurf(obj, 1, 2)
    return _link_obj(obj, col, mat)


def build_body(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> dict[str, list[bpy.types.Object]]:
    """Build Tori-Bot's internal robotic torso frame, arms, articulated claws, legs, ankles, and shoes."""
    groups: dict[str, list[bpy.types.Object]] = {
        "Pelvis": [],
        "Spine": [],
        "Chest": [],
        "UpperArm_L": [],
        "Forearm_L": [],
        "Wrist_L": [],
        "Claw_L_A": [],
        "Claw_L_B": [],
        "UpperArm_R": [],
        "Forearm_R": [],
        "Wrist_R": [],
        "Claw_R_A": [],
        "Claw_R_B": [],
        "Thigh_L": [],
        "Shin_L": [],
        "Foot_L": [],
        "Thigh_R": [],
        "Shin_R": [],
        "Foot_R": [],
    }

    # --- Internal Robotic Torso Core (prevents empty gaps from any angle) ---
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.175, depth=0.30, location=(0.0, 0.01, 0.71))
    chest_core = bpy.context.active_object
    chest_core.name = "Body_ChestCore"
    _link_obj(chest_core, col, mats["metal_dark"])
    groups["Chest"].append(chest_core)

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.165, depth=0.16, location=(0.0, 0.01, 0.50))
    pelvis_core = bpy.context.active_object
    pelvis_core.name = "Body_PelvisCore"
    _link_obj(pelvis_core, col, mats["metal_dark"])
    groups["Pelvis"].append(pelvis_core)

    # --- Robotic Arms & C-Claw Hands (Rest / A-T-neutral slightly downward pose) ---
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        shoulder_pos = Vector((sign * 0.305, 0.01, 0.795))
        elbow_pos = Vector((sign * 0.385, 0.01, 0.615))
        wrist_pos = Vector((sign * 0.425, 0.005, 0.445))

        # Shoulder ball joint
        bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=24, radius=0.068, location=shoulder_pos)
        sh_ball = bpy.context.active_object
        sh_ball.name = f"Body_ShoulderJoint_{side_label}"
        _link_obj(sh_ball, col, mats["metal_dark"])
        groups[f"UpperArm_{side_label}"].append(sh_ball)

        # Upper arm cylinder
        mid_ua = (shoulder_pos + elbow_pos) * 0.5
        vec_ua = elbow_pos - shoulder_pos
        bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.044, depth=vec_ua.length, location=mid_ua)
        ua = bpy.context.active_object
        ua.name = f"Body_UpperArm_{side_label}"
        ua.rotation_mode = "QUATERNION"
        ua.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(vec_ua.normalized())
        ua.rotation_mode = "XYZ"
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        _link_obj(ua, col, mats["metal_mid"])
        groups[f"UpperArm_{side_label}"].append(ua)

        # Elbow ball joint
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.052, location=elbow_pos)
        el_ball = bpy.context.active_object
        el_ball.name = f"Body_ElbowJoint_{side_label}"
        _link_obj(el_ball, col, mats["metal_dark"])
        groups[f"Forearm_{side_label}"].append(el_ball)

        # Forearm cylinder
        mid_fa = (elbow_pos + wrist_pos) * 0.5
        vec_fa = wrist_pos - elbow_pos
        bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.042, depth=vec_fa.length, location=mid_fa)
        fa = bpy.context.active_object
        fa.name = f"Body_Forearm_{side_label}"
        fa.rotation_mode = "QUATERNION"
        fa.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(vec_fa.normalized())
        fa.rotation_mode = "XYZ"
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        _link_obj(fa, col, mats["metal_mid"])
        groups[f"Forearm_{side_label}"].append(fa)

        # Wrist articulated drum collar & pivot pin (clearly visible exiting cuff)
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.046, depth=0.068, location=wrist_pos)
        wrist_drum = bpy.context.active_object
        wrist_drum.name = f"Body_WristDrum_{side_label}"
        _link_obj(wrist_drum, col, mats["metal_mid"])
        groups[f"Wrist_{side_label}"].append(wrist_drum)

        bpy.ops.mesh.primitive_cylinder_add(
            vertices=32,
            radius=0.028,
            depth=0.064,
            location=(wrist_pos.x, wrist_pos.y, wrist_pos.z - 0.042),
            rotation=(math.pi / 2.0, 0.0, 0.0),
        )
        wrist_pin = bpy.context.active_object
        wrist_pin.name = f"Body_WristPivot_{side_label}"
        _link_obj(wrist_pin, col, mats["metal_dark"])
        groups[f"Wrist_{side_label}"].append(wrist_pin)

        # Twin C-claw jaws
        claw_hub = Vector((wrist_pos.x, wrist_pos.y, wrist_pos.z - 0.046))
        jaw_a = _build_claw_jaw(f"Body_Claw_{side_label}_A", claw_hub, sign, -1.0, mats["metal_mid"], col)
        jaw_b = _build_claw_jaw(f"Body_Claw_{side_label}_B", claw_hub, sign, 1.0, mats["metal_mid"], col)
        groups[f"Claw_{side_label}_A"].append(jaw_a)
        groups[f"Claw_{side_label}_B"].append(jaw_b)

    # --- Mechanical Legs, Articulated Ankle Joints & Polished Gray/Black Shoes ---
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        leg_x = sign * 0.175
        yaw = sign * math.radians(24.0)  # Cartoon outward toe angle matching reference

        # Internal metallic upper thigh & shin struts
        bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.046, depth=0.18, location=(leg_x, 0.015, 0.36))
        thigh = bpy.context.active_object
        thigh.name = f"Body_ThighStrut_{side_label}"
        _link_obj(thigh, col, mats["metal_mid"])
        groups[f"Thigh_{side_label}"].append(thigh)

        bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.042, depth=0.16, location=(leg_x, 0.015, 0.185))
        shin = bpy.context.active_object
        shin.name = f"Body_ShinStrut_{side_label}"
        _link_obj(shin, col, mats["metal_mid"])
        groups[f"Shin_{side_label}"].append(shin)

        # Ankle cylindrical collar & horizontal hinge bolt
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.056, depth=0.055, location=(leg_x, 0.015, 0.118))
        ankle_collar = bpy.context.active_object
        ankle_collar.name = f"Body_AnkleCollar_{side_label}"
        _link_obj(ankle_collar, col, mats["metal_dark"])
        groups[f"Foot_{side_label}"].append(ankle_collar)

        bpy.ops.mesh.primitive_cylinder_add(
            vertices=32,
            radius=0.022,
            depth=0.118,
            location=(leg_x, 0.015, 0.095),
            rotation=(0.0, math.pi / 2.0, yaw),
        )
        ankle_pin = bpy.context.active_object
        ankle_pin.name = f"Body_AnklePin_{side_label}"
        _link_obj(ankle_pin, col, mats["metal_light"])
        groups[f"Foot_{side_label}"].append(ankle_pin)

        # Wide Rounded Cartoon Shoe (sole flat at Z = 0.000)
        # Constructed cleanly as a high-density sculpted two-tone shell:
        # Rear metallic gray heel + front glossy polished black toe cap.
        def _shoe_part(part_name: str, y_min: float, y_max: float, mat: bpy.types.Material) -> bpy.types.Object:
            bm = bmesh.new()
            u_segs = 40
            v_segs = 20
            grid: list[list[bmesh.types.BMVert]] = []
            for vi in range(v_segs + 1):
                vf = vi / v_segs
                ly = y_min + (y_max - y_min) * vf
                # Normalized length parameter along whole shoe [-0.145 back, +0.165 front]
                s = (ly - (-0.145)) / 0.310
                # Width tapers smoothly at heel and front tip
                half_w = 0.105 * math.sin(max(0.0, min(1.0, s)) * math.pi) ** 0.65 + 0.016
                # Height profile: rounded dome over midfoot, gentle taper at toe tip
                dome_h = 0.098 * math.sin(max(0.0, min(1.0, s)) * math.pi) ** 0.72 + 0.012
                row = []
                for ui in range(u_segs):
                    ang = (ui / u_segs) * 2.0 * math.pi
                    lx = half_w * math.cos(ang)
                    raw_z = dome_h * math.sin(ang)
                    # Flat sole at z = 0.0
                    lz = max(0.0, raw_z) if raw_z >= 0 else 0.0
                    # Rotate outward by yaw around leg ankle X
                    rot = Euler((0.0, 0.0, yaw), "XYZ").to_matrix()
                    p = rot @ Vector((lx, -ly, lz))
                    row.append(bm.verts.new((leg_x + p.x, 0.015 + p.y, p.z)))
                grid.append(row)

            for vi in range(v_segs):
                for ui in range(u_segs):
                    un = (ui + 1) % u_segs
                    bm.faces.new((grid[vi][ui], grid[vi][un], grid[vi + 1][un], grid[vi + 1][ui]))

            # Cap ends cleanly
            bm.faces.new(list(reversed(grid[0])))
            bm.faces.new(grid[-1])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            mesh = bpy.data.meshes.new(f"{part_name}_Mesh")
            bm.to_mesh(mesh)
            bm.free()
            obj = bpy.data.objects.new(part_name, mesh)
            bpy.context.scene.collection.objects.link(obj)
            _add_subsurf(obj, 1, 2)
            return _link_obj(obj, col, mat)

        heel_obj = _shoe_part(f"Shoe_{side_label}_HeelGray", -0.145, 0.032, mats["metal_mid"])
        toe_obj = _shoe_part(f"Shoe_{side_label}_ToeBlack", 0.028, 0.165, mats["shoe_black"])
        groups[f"Foot_{side_label}"].extend([heel_obj, toe_obj])

        # Subtle crisp seam collar between gray heel and black toe cap
        rot = Euler((0.0, 0.0, yaw), "XYZ").to_matrix()
        seam_offset = rot @ Vector((0.0, -0.030, 0.048))
        bpy.ops.mesh.primitive_torus_add(
            major_segments=48,
            minor_segments=16,
            major_radius=0.094,
            minor_radius=0.0055,
            location=(leg_x + seam_offset.x, 0.015 + seam_offset.y, seam_offset.z),
            rotation=(math.pi / 2.0, 0.0, yaw),
        )
        seam = bpy.context.active_object
        seam.name = f"Shoe_{side_label}_Seam"
        seam.scale = (1.14, 0.56, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        _link_obj(seam, col, mats["metal_dark"])
        groups[f"Foot_{side_label}"].append(seam)

    return groups
