"""High-Fidelity Clothing for Tori-Bot: Oversized White Lab Coat, Shirt, Striped Tie, and Trousers."""

from __future__ import annotations

import math
import bpy
import bmesh
from mathutils import Vector, Euler


def _ensure_smooth_and_uv(obj: bpy.types.Object, use_front_planar: bool = False) -> None:
    mesh = obj.data
    if isinstance(mesh, bpy.types.Mesh):
        for poly in mesh.polygons:
            poly.use_smooth = True
        if not mesh.uv_layers:
            mesh.uv_layers.new(name="UVMap")
        if use_front_planar:
            uv_layer = mesh.uv_layers.active.data
            xs = [v.co.x for v in mesh.vertices]
            zs = [v.co.z for v in mesh.vertices]
            xmin, xmax = min(xs), max(xs)
            zmin, zmax = min(zs), max(zs)
            xr = max(xmax - xmin, 1e-4)
            zr = max(zmax - zmin, 1e-4)
            for poly in mesh.polygons:
                for loop_idx in poly.loop_indices:
                    v = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
                    u = (v.x - xmin) / xr
                    w = (v.z - zmin) / zr
                    uv_layer[loop_idx].uv = (u * 0.65, w * 1.1)
            return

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


def _link_obj(
    obj: bpy.types.Object,
    col: bpy.types.Collection,
    mat: bpy.types.Material | None = None,
    planar_uv: bool = False,
) -> bpy.types.Object:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if mat is not None:
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
    _ensure_smooth_and_uv(obj, use_front_planar=planar_uv)
    return obj


def _add_solid_subsurf(obj: bpy.types.Object, thickness: float = 0.015, levels: int = 1, render_levels: int = 2) -> None:
    if thickness > 0.0:
        sol = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
        sol.thickness = thickness
        sol.offset = 1.0
    sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    sub.levels = levels
    sub.render_levels = render_levels


def build_clothing(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> dict[str, list[bpy.types.Object]]:
    """Build trousers, inner shirt, striped necktie, and oversized white lab coat."""
    groups: dict[str, list[bpy.types.Object]] = {
        "Trousers": [],
        "Shirt": [],
        "Tie": [],
        "CoatBody": [],
        "Sleeve_L": [],
        "Sleeve_R": [],
    }

    # --- 1. Deep Blue-Purple Trousers (Pelvis + Wide Legs ending cleanly above ankle pins) ---
    # Pelvis block
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=1.0, location=(0.0, 0.01, 0.46))
    pelvis_pants = bpy.context.active_object
    pelvis_pants.name = "Trousers_Pelvis"
    pelvis_pants.scale = (0.245, 0.175, 0.175)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _add_solid_subsurf(pelvis_pants, thickness=0.0, levels=1, render_levels=2)
    _link_obj(pelvis_pants, col, mats["trousers"])
    groups["Trousers"].append(pelvis_pants)

    # Trouser legs
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        leg_x = sign * 0.165
        bm = bmesh.new()
        rings = 20
        segs = 44
        grid: list[list[bmesh.types.BMVert]] = []
        for ri in range(rings + 1):
            t = ri / rings  # 0 bottom cuff -> 1 hip
            z = 0.215 + t * 0.285
            # Slight flare & subtle fabric wrinkle wave
            rad_x = 0.088 + 0.022 * t + 0.004 * math.sin(t * math.pi * 4.0)
            rad_y = 0.092 + 0.026 * t + 0.004 * math.sin(t * math.pi * 4.0 + 1.0)
            cx = leg_x * (1.0 - 0.18 * t)
            row = []
            for si in range(segs):
                th = (si / segs) * 2.0 * math.pi
                wrinkle = 1.0 + 0.022 * math.sin(th * 4.0 + t * 6.0) * (1.0 - t * 0.5)
                row.append(bm.verts.new((cx + rad_x * wrinkle * math.cos(th), 0.015 + rad_y * wrinkle * math.sin(th), z)))
            grid.append(row)
        for ri in range(rings):
            for si in range(segs):
                sn = (si + 1) % segs
                bm.faces.new((grid[ri][si], grid[ri][sn], grid[ri + 1][sn], grid[ri + 1][si]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        mesh = bpy.data.meshes.new(f"Trousers_Leg_{side_label}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        leg_obj = bpy.data.objects.new(f"Trousers_Leg_{side_label}", mesh)
        bpy.context.scene.collection.objects.link(leg_obj)
        _add_solid_subsurf(leg_obj, thickness=0.012, levels=1, render_levels=2)
        _link_obj(leg_obj, col, mats["trousers"])
        groups["Trousers"].append(leg_obj)

        # Hem cuff ring
        bpy.ops.mesh.primitive_torus_add(
            major_segments=48, minor_segments=16, major_radius=0.088, minor_radius=0.012, location=(leg_x, 0.015, 0.218)
        )
        cuff = bpy.context.active_object
        cuff.name = f"Trousers_Cuff_{side_label}"
        _link_obj(cuff, col, mats["trousers"])
        groups["Trousers"].append(cuff)

    # --- 2. Inner Off-White / Pale Gray Shirt (Visible inside coat V-opening) ---
    bpy.ops.mesh.primitive_cylinder_add(vertices=56, radius=0.195, depth=0.33, location=(0.0, 0.00, 0.71))
    shirt = bpy.context.active_object
    shirt.name = "Shirt_Body"
    shirt.scale = (1.16, 0.88, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _add_solid_subsurf(shirt, thickness=0.0, levels=1, render_levels=2)
    _link_obj(shirt, col, mats["shirt"])
    groups["Shirt"].append(shirt)

    # --- 3. Red & Yellow Diagonally Striped Necktie ---
    # Tie Knot tucked cleanly beneath respirator
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.175, 0.798))
    knot = bpy.context.active_object
    knot.name = "Necktie_Knot"
    knot.scale = (0.068, 0.036, 0.056)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bm = bmesh.new()
    bm.from_mesh(knot.data)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.012, segments=4, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(knot.data)
    bm.free()
    _link_obj(knot, col, mats["tie"], planar_uv=True)
    groups["Tie"].append(knot)

    # Tapered Tie Blade ending in crisp classic point over top of blue-purple trousers
    bm = bmesh.new()
    levels_z = [
        (0.780, 0.025, -0.184),
        (0.720, 0.038, -0.196),
        (0.655, 0.050, -0.205),
        (0.585, 0.056, -0.210),
        (0.515, 0.004, -0.202),  # Pointed tip
    ]
    rows: list[list[bmesh.types.BMVert]] = []
    for lz, hw, ly in levels_z:
        rows.append([
            bm.verts.new((-hw, ly, lz)),
            bm.verts.new((0.0, ly - 0.010, lz)),
            bm.verts.new((hw, ly, lz)),
        ])
    for i in range(len(rows) - 1):
        r0, r1 = rows[i], rows[i + 1]
        bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
        bm.faces.new((r0[1], r0[2], r1[2], r1[1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    tie_mesh = bpy.data.meshes.new("Necktie_Blade_Mesh")
    bm.to_mesh(tie_mesh)
    bm.free()
    tie_blade = bpy.data.objects.new("Necktie_Blade", tie_mesh)
    bpy.context.scene.collection.objects.link(tie_blade)
    _add_solid_subsurf(tie_blade, thickness=0.010, levels=1, render_levels=2)
    _link_obj(tie_blade, col, mats["tie"], planar_uv=True)
    groups["Tie"].append(tie_blade)

    # --- 4. Oversized White Laboratory Coat (Open Front, Full 360° Bell Silhouette) ---
    bm = bmesh.new()
    u_steps = 64  # wraps around back & both sides, leaving open gap at front (-Y)
    v_steps = 28  # hem (z=0.27) up to shoulder/neck (z=0.885)
    grid = []
    for vi in range(v_steps + 1):
        vf = vi / v_steps  # 0 hem, 1 shoulder
        z = 0.270 + vf * 0.615
        # Wide A-line flare at bottom, broad rounded shoulders at top
        rx = 0.345 * (1.0 - 0.14 * vf) + 0.042 * math.sin(vf * math.pi)
        ry = 0.242 * (1.0 - 0.10 * vf) + 0.025 * math.sin(vf * math.pi)
        # Front opening gap wider at upper chest (V-neck for tie) and open straight below
        gap_half = math.radians(24.0 + 18.0 * (vf ** 1.8))
        # Wrap from +front_right (-pi/2 + gap) around back (+pi/2) to -front_left (-pi/2 - gap + 2pi)
        start_ang = -math.pi / 2.0 + gap_half
        end_ang = 3.0 * math.pi / 2.0 - gap_half
        row = []
        for ui in range(u_steps + 1):
            uf = ui / u_steps
            ang = start_ang + (end_ang - start_ang) * uf
            # Natural subtle vertical cloth drape folds stronger near the hem
            fold = 1.0 + 0.024 * math.sin(ang * 7.0) * (1.0 - vf * 0.85) + 0.012 * math.cos(ang * 11.0) * (1.0 - vf)
            px = rx * fold * math.cos(ang)
            py = 0.020 + ry * fold * math.sin(ang)
            # Slight front shoulder slope near top
            pz = z - 0.025 * (vf ** 2.5) * (abs(math.cos(ang)) ** 1.8)
            row.append(bm.verts.new((px, py, pz)))
        grid.append(row)

    for vi in range(v_steps):
        for ui in range(u_steps):
            bm.faces.new((grid[vi][ui], grid[vi][ui + 1], grid[vi + 1][ui + 1], grid[vi + 1][ui]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    coat_mesh = bpy.data.meshes.new("LabCoat_Body_Mesh")
    bm.to_mesh(coat_mesh)
    bm.free()
    coat_body = bpy.data.objects.new("LabCoat_Body", coat_mesh)
    bpy.context.scene.collection.objects.link(coat_body)
    _add_solid_subsurf(coat_body, thickness=0.018, levels=1, render_levels=2)
    _link_obj(coat_body, col, mats["coat"])
    groups["CoatBody"].append(coat_body)

    # Folded stand collar wrapping back of neck
    bm = bmesh.new()
    c_u = 36
    c_v = 8
    c_grid = []
    for vi in range(c_v + 1):
        vf = vi / c_v
        ang_span_start = -math.radians(32.0)
        ang_span_end = math.radians(212.0)
        row = []
        for ui in range(c_u + 1):
            uf = ui / c_u
            ang = ang_span_start + (ang_span_end - ang_span_start) * uf
            rad_x = 0.198 + 0.022 * vf
            rad_y = 0.180 + 0.020 * vf
            px = rad_x * math.cos(ang)
            py = 0.032 + rad_y * math.sin(ang)
            pz = 0.855 + 0.068 * vf
            row.append(bm.verts.new((px, py, pz)))
        c_grid.append(row)
    for vi in range(c_v):
        for ui in range(c_u):
            bm.faces.new((c_grid[vi][ui], c_grid[vi][ui + 1], c_grid[vi + 1][ui + 1], c_grid[vi + 1][ui]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    collar_mesh = bpy.data.meshes.new("LabCoat_Collar_Mesh")
    bm.to_mesh(collar_mesh)
    bm.free()
    collar = bpy.data.objects.new("LabCoat_Collar", collar_mesh)
    bpy.context.scene.collection.objects.link(collar)
    _add_solid_subsurf(collar, thickness=0.014, levels=1, render_levels=2)
    _link_obj(collar, col, mats["coat"])
    groups["CoatBody"].append(collar)

    # Notched Front Lapels (Left & Right)
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        bm = bmesh.new()
        pts = [
            Vector((sign * 0.135, -0.215, 0.880)),  # top shoulder corner
            Vector((sign * 0.250, -0.175, 0.805)),  # outer lapel point
            Vector((sign * 0.200, -0.212, 0.770)),  # notch inner
            Vector((sign * 0.228, -0.200, 0.720)),  # lower lapel tip
            Vector((sign * 0.118, -0.228, 0.655)),  # chest button line
        ]
        verts = [bm.verts.new(p) for p in pts]
        bm.faces.new(verts if sign > 0 else list(reversed(verts)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        lap_mesh = bpy.data.meshes.new(f"LabCoat_Lapel_{side_label}_Mesh")
        bm.to_mesh(lap_mesh)
        bm.free()
        lapel = bpy.data.objects.new(f"LabCoat_Lapel_{side_label}", lap_mesh)
        bpy.context.scene.collection.objects.link(lapel)
        _add_solid_subsurf(lapel, thickness=0.014, levels=1, render_levels=2)
        _link_obj(lapel, col, mats["coat"])
        groups["CoatBody"].append(lapel)

    # Lower Front Patch Pockets (both sides) + Breast Welt Pocket (Character's LEFT / viewer's right)
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        px = sign * 0.238
        py = -0.200
        pz = 0.435
        yaw = sign * math.radians(26.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, pz), rotation=(0.0, 0.0, yaw))
        pocket = bpy.context.active_object
        pocket.name = f"LabCoat_PatchPocket_{side_label}"
        pocket.scale = (0.145, 0.022, 0.115)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bm = bmesh.new()
        bm.from_mesh(pocket.data)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.008, segments=3, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(pocket.data)
        bm.free()
        _link_obj(pocket, col, mats["coat"])
        groups["CoatBody"].append(pocket)

        # Folded pocket lip flap
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py - 0.008, pz + 0.052), rotation=(0.0, 0.0, yaw))
        lip = bpy.context.active_object
        lip.name = f"LabCoat_PocketFlap_{side_label}"
        lip.scale = (0.152, 0.026, 0.026)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bm = bmesh.new()
        bm.from_mesh(lip.data)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.005, segments=2, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(lip.data)
        bm.free()
        _link_obj(lip, col, mats["coat"])
        groups["CoatBody"].append(lip)

    # Chest welt pocket on Character's LEFT (+X, viewer's right matching reference!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.205, -0.195, 0.715), rotation=(0.0, 0.0, math.radians(24.0)))
    welt = bpy.context.active_object
    welt.name = "LabCoat_BreastPocket_L"
    welt.scale = (0.115, 0.018, 0.024)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bm = bmesh.new()
    bm.from_mesh(welt.data)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.005, segments=2, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(welt.data)
    bm.free()
    _link_obj(welt, col, mats["coat"])
    groups["CoatBody"].append(welt)

    # 3 Round White Buttons on Character's RIGHT front edge (-X, viewer's left matching reference!)
    for idx, bz in enumerate([0.595, 0.485, 0.375]):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=32,
            radius=0.018,
            depth=0.012,
            location=(-0.155, -0.228, bz),
            rotation=(math.pi / 2.0, 0.0, math.radians(-18.0)),
        )
        btn = bpy.context.active_object
        btn.name = f"LabCoat_Button_{idx + 1}"
        bm = bmesh.new()
        bm.from_mesh(btn.data)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.003, segments=2, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(btn.data)
        bm.free()
        _link_obj(btn, col, mats["button"])
        groups["CoatBody"].append(btn)

    # --- 5. Roomy Oversized Coat Sleeves + Wrist Cuff Tabs & Rivet Buttons ---
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        shoulder_pos = Vector((sign * 0.285, 0.01, 0.800))
        elbow_pos = Vector((sign * 0.382, 0.01, 0.615))
        cuff_pos = Vector((sign * 0.422, 0.005, 0.485))

        # Smoothlofted curved sleeve following arm path
        bm = bmesh.new()
        path_pts = [shoulder_pos, elbow_pos, cuff_pos]
        rings = 24
        segs = 44
        grid = []
        for ri in range(rings + 1):
            t = ri / rings
            # Quadratic Bezier along shoulder -> elbow -> cuff
            p = ((1 - t) ** 2) * path_pts[0] + 2 * (1 - t) * t * path_pts[1] + (t ** 2) * path_pts[2]
            dp = 2 * (1 - t) * (path_pts[1] - path_pts[0]) + 2 * t * (path_pts[2] - path_pts[1])
            tangent = dp.normalized()
            ref_up = Vector((0.0, 1.0, 0.0))
            axis_a = tangent.cross(ref_up).normalized()
            axis_b = axis_a.cross(tangent).normalized()

            # Roomy rounded cartoon coat sleeve profile
            rad = 0.118 * (1.0 - 0.18 * t) + 0.015 * math.sin(t * math.pi)
            row = []
            for si in range(segs):
                th = (si / segs) * 2.0 * math.pi
                wrinkle = 1.0 + 0.028 * math.sin(th * 3.0 + t * 8.0) * math.sin(t * math.pi)
                pt = p + (axis_a * math.cos(th) + axis_b * math.sin(th)) * (rad * wrinkle)
                row.append(bm.verts.new(pt))
            grid.append(row)

        for ri in range(rings):
            for si in range(segs):
                sn = (si + 1) % segs
                bm.faces.new((grid[ri][si], grid[ri][sn], grid[ri + 1][sn], grid[ri + 1][si]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        sl_mesh = bpy.data.meshes.new(f"LabCoat_Sleeve_{side_label}_Mesh")
        bm.to_mesh(sl_mesh)
        bm.free()
        sleeve = bpy.data.objects.new(f"LabCoat_Sleeve_{side_label}", sl_mesh)
        bpy.context.scene.collection.objects.link(sleeve)
        _add_solid_subsurf(sleeve, thickness=0.014, levels=1, render_levels=2)
        _link_obj(sleeve, col, mats["coat"])
        groups[f"Sleeve_{side_label}"].append(sleeve)

        # Cuff strap tab + circular button on outer side of cuff (matching reference!)
        tab_pos = cuff_pos + Vector((sign * 0.095, -0.022, 0.028))
        bpy.ops.mesh.primitive_cube_add(
            size=1.0, location=tab_pos, rotation=(0.0, math.radians(-14.0 * sign), 0.0)
        )
        tab = bpy.context.active_object
        tab.name = f"LabCoat_CuffTab_{side_label}"
        tab.scale = (0.024, 0.056, 0.058)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bm = bmesh.new()
        bm.from_mesh(tab.data)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.006, segments=3, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(tab.data)
        bm.free()
        _link_obj(tab, col, mats["coat"])
        groups[f"Sleeve_{side_label}"].append(tab)

        bpy.ops.mesh.primitive_cylinder_add(
            vertices=28,
            radius=0.014,
            depth=0.012,
            location=tab_pos + Vector((sign * 0.012, 0.0, 0.0)),
            rotation=(0.0, math.pi / 2.0, 0.0),
        )
        cuff_btn = bpy.context.active_object
        cuff_btn.name = f"LabCoat_CuffButton_{side_label}"
        _link_obj(cuff_btn, col, mats["button"])
        groups[f"Sleeve_{side_label}"].append(cuff_btn)

    return groups
