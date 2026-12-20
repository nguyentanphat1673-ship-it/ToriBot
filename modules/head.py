"""High-fidelity Head, Mask, Eyes, Respirator, Side Filters, and Magenta Baseball Cap for Tori-Bot."""

from __future__ import annotations

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


def _ensure_smooth_and_uv(obj: bpy.types.Object) -> None:
    """Apply smooth shading to polygons and generate clean box/smart UVs."""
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


def _add_subsurf(obj: bpy.types.Object, levels: int = 2, render_levels: int = 2) -> None:
    mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod.levels = levels
    mod.render_levels = render_levels


def _build_curved_letter_mesh(
    letter: str,
    angle_rad: float,
    cap_center: Vector,
    cap_rx: float,
    cap_ry: float,
    cap_rz: float,
    letter_z_ratio: float,
    mat_fill: bpy.types.Material,
    mat_outline: bpy.types.Material,
    col: bpy.types.Collection,
    size: float = 0.088,
) -> list[bpy.types.Object]:
    """Create a 3D beveled yellow letter wrapped flush onto the front magenta cap dome."""
    created: list[bpy.types.Object] = []

    for suffix, mat, extrude, scale_mult, radial_offset in [
        ("Fill", mat_fill, 0.008, 1.0, 0.0055),
        ("Outline", mat_outline, 0.005, 1.13, 0.0022),
    ]:
        curve = bpy.data.curves.new(name=f"Cap_Letter_{letter}_{suffix}_Curve", type="FONT")
        curve.body = letter
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = size * scale_mult
        curve.extrude = extrude
        curve.bevel_depth = 0.0025 if suffix == "Fill" else 0.0015
        curve.bevel_resolution = 4
        curve.resolution_u = 16

        font_obj = bpy.data.objects.new(f"Cap_Letter_{letter}_{suffix}", curve)
        bpy.context.scene.collection.objects.link(font_obj)

        bpy.ops.object.select_all(action="DESELECT")
        font_obj.select_set(True)
        bpy.context.view_layer.objects.active = font_obj
        bpy.ops.object.convert(target="MESH")
        obj = bpy.context.active_object

        # Rotate font so it stands vertically facing -Y before wrapping onto ellipsoid
        z_local = letter_z_ratio * cap_rz
        rho = math.sqrt(max(0.0, 1.0 - (letter_z_ratio ** 2)))
        theta_base = -math.pi / 2.0 + angle_rad

        # Local normal tilt on ellipsoid surface
        tilt_up = math.atan2(z_local / (cap_rz ** 2), rho / ((cap_rx + cap_ry) * 0.5) ** 2)

        rot_mat = Euler((math.pi / 2.0 - tilt_up, 0.0, angle_rad), "XYZ").to_matrix()
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        for v in bm.verts:
            # Wrap each vertex horizontally onto the cap surface curvature
            lx, ly, lz = v.co.x, v.co.y, v.co.z
            d_theta = lx / max(cap_rx * rho, 0.08)
            th = theta_base + d_theta
            z_ratio_v = max(-0.92, min(0.92, letter_z_ratio + (ly / max(cap_rz, 0.08))))
            rho_v = math.sqrt(max(0.0, 1.0 - z_ratio_v * z_ratio_v))

            r_x = cap_rx * rho_v + radial_offset + lz
            r_y = cap_ry * rho_v + radial_offset + lz
            v.co.x = cap_center.x + r_x * math.cos(th)
            v.co.y = cap_center.y + r_y * math.sin(th)
            v.co.z = cap_center.z + z_ratio_v * cap_rz

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(obj.data)
        bm.free()

        obj.data.update()
        _link_obj(obj, col, mat)
        created.append(obj)

    return created


def build_head(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> dict[str, list[bpy.types.Object]]:
    """Build Tori-Bot's full 360-degree robotic head, respirator, side filters, glossy eyes, and cap."""
    groups: dict[str, list[bpy.types.Object]] = {
        "Head": [],
        "Respirator": [],
        "Cap": [],
        "Eye_L": [],
        "Eye_R": [],
    }

    head_center = Vector((0.0, 0.0, 1.055))

    # --- 1. Outer Dark Metallic Helmet Shell (360-degree smooth dome) ---
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, radius=1.0, location=head_center)
    helmet = bpy.context.active_object
    helmet.name = "Head_OuterShell"
    helmet.scale = (0.285, 0.258, 0.242)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _add_subsurf(helmet, 1, 2)
    _link_obj(helmet, col, mats["metal_dark"])
    groups["Head"].append(helmet)

    # --- 2. Lower Neck Collar & Mechanical Neck Strut ---
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.115, depth=0.12, location=(0.0, 0.015, 0.855))
    neck_strut = bpy.context.active_object
    neck_strut.name = "Head_NeckStrut"
    _link_obj(neck_strut, col, mats["metal_mid"])
    groups["Head"].append(neck_strut)

    bpy.ops.mesh.primitive_torus_add(
        major_segments=64, minor_segments=24, major_radius=0.128, minor_radius=0.018, location=(0.0, 0.015, 0.895)
    )
    neck_ring = bpy.context.active_object
    neck_ring.name = "Head_NeckRing"
    _link_obj(neck_ring, col, mats["metal_dark"])
    groups["Head"].append(neck_ring)

    # --- 3. Front Rounded Light-Gray Mechanical Faceplate ---
    # Domed plate embedded cleanly into the front of the dark helmet shell
    bpy.ops.mesh.primitive_uv_sphere_add(segments=80, ring_count=56, radius=1.0, location=(0.0, -0.075, 1.045))
    faceplate = bpy.context.active_object
    faceplate.name = "Head_Faceplate"
    faceplate.scale = (0.232, 0.205, 0.212)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _add_subsurf(faceplate, 1, 2)
    _link_obj(faceplate, col, mats["metal_light"])
    groups["Head"].append(faceplate)

    # Perimeter bezel seam around faceplate
    bpy.ops.mesh.primitive_torus_add(
        major_segments=80,
        minor_segments=24,
        major_radius=0.216,
        minor_radius=0.011,
        location=(0.0, -0.175, 1.045),
        rotation=(math.pi / 2.0, 0.0, 0.0),
    )
    face_trim = bpy.context.active_object
    face_trim.name = "Head_Faceplate_Trim"
    face_trim.scale = (1.03, 0.94, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _link_obj(face_trim, col, mats["metal_dark"])
    groups["Head"].append(face_trim)

    # Fine decorative perimeter rivets around faceplate
    for i in range(12):
        ang = (i / 12.0) * 2.0 * math.pi
        if -0.25 < math.sin(ang) < 0.08:
            continue
        rx = 0.205 * math.cos(ang)
        rz = 1.045 + 0.188 * math.sin(ang)
        ry = -0.232 - 0.014 * (1.0 - (abs(rx) / 0.22) ** 2)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.006, location=(rx, ry, rz))
        rivet = bpy.context.active_object
        rivet.name = f"Head_Faceplate_Rivet_{i:02d}"
        _link_obj(rivet, col, mats["metal_mid"])
        groups["Head"].append(rivet)

    # --- 4. Large Vertically Oval Glossy Black Eye Lenses & Layered Bezels ---
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        eye_x = sign * 0.091
        eye_y = -0.254
        eye_z = 1.088
        yaw = sign * math.radians(15.0)
        pitch = math.radians(-8.0)

        # Outer dark bezel frame
        bpy.ops.mesh.primitive_torus_add(
            major_segments=64,
            minor_segments=24,
            major_radius=0.082,
            minor_radius=0.012,
            location=(eye_x, eye_y + 0.008, eye_z),
            rotation=(math.pi / 2.0 + pitch, 0.0, yaw),
        )
        bezel = bpy.context.active_object
        bezel.name = f"Head_EyeBezel_{side_label}"
        bezel.scale = (0.86, 1.30, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        _link_obj(bezel, col, mats["metal_dark"])
        groups["Head"].append(bezel)

        # Inner thin metallic retaining rim
        bpy.ops.mesh.primitive_torus_add(
            major_segments=64,
            minor_segments=20,
            major_radius=0.075,
            minor_radius=0.0055,
            location=(eye_x, eye_y - 0.002, eye_z),
            rotation=(math.pi / 2.0 + pitch, 0.0, yaw),
        )
        inner_rim = bpy.context.active_object
        inner_rim.name = f"Head_EyeInnerRim_{side_label}"
        inner_rim.scale = (0.86, 1.30, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        _link_obj(inner_rim, col, mats["metal_mid"])
        groups["Head"].append(inner_rim)

        # Glossy black convex oval lens
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=64,
            ring_count=48,
            radius=1.0,
            location=(eye_x, eye_y + 0.016, eye_z),
            rotation=(pitch, 0.0, yaw),
        )
        lens = bpy.context.active_object
        lens.name = f"Head_EyeLens_{side_label}"
        lens.scale = (0.068, 0.036, 0.104)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        _add_subsurf(lens, 1, 2)
        _link_obj(lens, col, mats["eye_lens"])
        groups[f"Eye_{side_label}"].append(lens)

        # Signature subtle curved white anime reflection strip embedded on top-left of lens
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=24,
            ring_count=16,
            radius=1.0,
            location=(eye_x - 0.022, eye_y - 0.015, eye_z + 0.042),
            rotation=(pitch - math.radians(14.0), math.radians(24.0), yaw),
        )
        hl = bpy.context.active_object
        hl.name = f"Head_EyeHighlight_{side_label}"
        hl.scale = (0.013, 0.005, 0.030)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        _link_obj(hl, col, mats["eye_highlight"])
        groups[f"Eye_{side_label}"].append(hl)

    # --- 5. Central Multi-Stage Cylindrical Respirator / Snout ---
    resp_base = Vector((0.0, -0.238, 0.942))
    resp_tilt = math.radians(66.0)  # Points forward (-Y) and slightly downward (-Z)
    resp_dir = Vector((0.0, -math.sin(resp_tilt), -math.cos(resp_tilt)))

    stages = [
        ("MountFlange", 0.088, 0.036, 0.00, mats["metal_dark"]),
        ("CollarStep1", 0.082, 0.028, 0.028, mats["metal_light"]),
        ("SeamRing1", 0.072, 0.016, 0.048, mats["metal_dark"]),
        ("MidBarrel", 0.078, 0.070, 0.088, mats["metal_light"]),
        ("SeamRing2", 0.074, 0.014, 0.126, mats["metal_dark"]),
        ("FrontNozzle", 0.082, 0.068, 0.164, mats["metal_light"]),
        ("LipRim", 0.086, 0.016, 0.198, mats["metal_mid"]),
    ]

    for s_name, rad, depth, dist, mat in stages:
        pos = resp_base + resp_dir * dist
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=72,
            radius=rad,
            depth=depth,
            location=pos,
            rotation=(resp_tilt, 0.0, 0.0),
        )
        part = bpy.context.active_object
        part.name = f"Head_Respirator_{s_name}"
        # Bevel crisp manufactured edges
        bm = bmesh.new()
        bm.from_mesh(part.data)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.0035, segments=3, affect="EDGES", clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(part.data)
        bm.free()
        _link_obj(part, col, mat)
        groups["Respirator"].append(part)

    # Dark recessed interior cavity + perforated intake disc inside nozzle
    pos_cavity = resp_base + resp_dir * 0.196
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64, radius=0.064, depth=0.032, location=pos_cavity, rotation=(resp_tilt, 0.0, 0.0)
    )
    cavity = bpy.context.active_object
    cavity.name = "Head_Respirator_InnerCavity"
    _link_obj(cavity, col, mats["respirator_inner"])
    groups["Respirator"].append(cavity)

    # Outer torus bevel rim around front respirator opening
    pos_rim = resp_base + resp_dir * 0.206
    bpy.ops.mesh.primitive_torus_add(
        major_segments=72,
        minor_segments=24,
        major_radius=0.072,
        minor_radius=0.0115,
        location=pos_rim,
        rotation=(resp_tilt, 0.0, 0.0),
    )
    tor_rim = bpy.context.active_object
    tor_rim.name = "Head_Respirator_OpeningRim"
    _link_obj(tor_rim, col, mats["metal_mid"])
    groups["Respirator"].append(tor_rim)

    # --- 6. Side-Mounted Cylindrical Filter Pods (Left & Right) ---
    for side_label, sign in [("R", -1.0), ("L", 1.0)]:
        base_x = sign * 0.268
        pod_z = 1.062
        pod_y = -0.015

        # Mounting flange against helmet
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=64,
            radius=0.106,
            depth=0.042,
            location=(base_x, pod_y, pod_z),
            rotation=(0.0, math.pi / 2.0, 0.0),
        )
        flange = bpy.context.active_object
        flange.name = f"Head_SideFilter_{side_label}_Flange"
        bm = bmesh.new()
        bm.from_mesh(flange.data)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.004, segments=3, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(flange.data)
        bm.free()
        _link_obj(flange, col, mats["metal_dark"])
        groups["Head"].append(flange)

        # Main cylindrical filter housing
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=72,
            radius=0.095,
            depth=0.110,
            location=(base_x + sign * 0.056, pod_y, pod_z),
            rotation=(0.0, math.pi / 2.0, 0.0),
        )
        drum = bpy.context.active_object
        drum.name = f"Head_SideFilter_{side_label}_Drum"
        bm = bmesh.new()
        bm.from_mesh(drum.data)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.008, segments=5, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(drum.data)
        bm.free()
        _link_obj(drum, col, mats["metal_mid"])
        groups["Head"].append(drum)

        # Stepped outer cap ring
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=64,
            radius=0.072,
            depth=0.022,
            location=(base_x + sign * 0.112, pod_y, pod_z),
            rotation=(0.0, math.pi / 2.0, 0.0),
        )
        cap_plate = bpy.context.active_object
        cap_plate.name = f"Head_SideFilter_{side_label}_EndCap"
        bm = bmesh.new()
        bm.from_mesh(cap_plate.data)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.004, segments=3, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(cap_plate.data)
        bm.free()
        _link_obj(cap_plate, col, mats["metal_light"])
        groups["Head"].append(cap_plate)

        # 6 perimeter hex-like bolts on outer cap
        for b_idx in range(6):
            ang = (b_idx / 6.0) * 2.0 * math.pi
            by = pod_y + 0.056 * math.cos(ang)
            bz = pod_z + 0.056 * math.sin(ang)
            bx = base_x + sign * 0.123
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=6, radius=0.006, depth=0.008, location=(bx, by, bz), rotation=(0.0, math.pi / 2.0, 0.0)
            )
            bolt = bpy.context.active_object
            bolt.name = f"Head_SideFilter_{side_label}_Bolt_{b_idx}"
            _link_obj(bolt, col, mats["metal_dark"])
            groups["Head"].append(bolt)

    # --- 7. Back-of-Head Mechanical Service Panel & Cooling Vents (360° Fidelity) ---
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.242, 1.035))
    back_panel = bpy.context.active_object
    back_panel.name = "Head_BackServicePanel"
    back_panel.scale = (0.16, 0.032, 0.14)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bm = bmesh.new()
    bm.from_mesh(back_panel.data)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.012, segments=4, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(back_panel.data)
    bm.free()
    _link_obj(back_panel, col, mats["metal_mid"])
    groups["Head"].append(back_panel)

    # 3 recessed cooling louvres on back service panel
    for i, vz in enumerate([1.07, 1.035, 1.00]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.258, vz))
        vent = bpy.context.active_object
        vent.name = f"Head_BackVent_{i}"
        vent.scale = (0.11, 0.012, 0.014)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        _link_obj(vent, col, mats["metal_dark"])
        groups["Head"].append(vent)

    # 4 corner screws on back service panel
    for sx in (-0.068, 0.068):
        for sz in (0.98, 1.09):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=12, radius=0.006, depth=0.008, location=(sx, 0.259, sz), rotation=(math.pi / 2.0, 0.0, 0.0)
            )
            screw = bpy.context.active_object
            screw.name = f"Head_BackScrew_{'L' if sx > 0 else 'R'}_{int(sz*100)}"
            _link_obj(screw, col, mats["metal_dark"])
            groups["Head"].append(screw)

    # --- 8. Magenta-Purple Baseball Cap (High-Density 6-Panel Dome + Brim + Top Button) ---
    cap_center = Vector((0.0, -0.005, 1.195))
    cap_rx, cap_ry, cap_rz = 0.292, 0.278, 0.252

    bm = bmesh.new()
    segs = 96
    rings = 36
    ring_verts: list[list[bmesh.types.BMVert]] = []
    for r_i in range(rings + 1):
        t = r_i / rings
        # phi goes from bottom edge (-0.06 rad) to top pole (pi/2)
        phi = -0.06 + t * (math.pi / 2.0 + 0.06)
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)
        row: list[bmesh.types.BMVert] = []
        for s_i in range(segs):
            th = (s_i / segs) * 2.0 * math.pi
            # Subtle 6-panel puffed crown contour
            panel_bump = 1.0 + 0.012 * abs(math.sin(th * 3.0)) * (1.0 - t * 0.5)
            # Slightly taller front crown just like a classic trucker/baseball cap
            front_lift = 1.0 + 0.045 * max(0.0, -math.sin(th)) * math.sin(t * math.pi)
            vx = cap_center.x + cap_rx * cos_p * math.cos(th) * panel_bump
            vy = cap_center.y + cap_ry * cos_p * math.sin(th) * panel_bump
            vz = cap_center.z + cap_rz * sin_p * front_lift
            row.append(bm.verts.new((vx, vy, vz)))
        ring_verts.append(row)

    for r_i in range(rings):
        for s_i in range(segs):
            s_next = (s_i + 1) % segs
            v00 = ring_verts[r_i][s_i]
            v01 = ring_verts[r_i][s_next]
            v11 = ring_verts[r_i + 1][s_next]
            v10 = ring_verts[r_i + 1][s_i]
            bm.faces.new((v00, v01, v11, v10))

    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    cap_mesh = bpy.data.meshes.new("Cap_Dome_Mesh")
    bm.to_mesh(cap_mesh)
    bm.free()

    cap_dome = bpy.data.objects.new("Cap_Dome", cap_mesh)
    bpy.context.scene.collection.objects.link(cap_dome)
    solid = cap_dome.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.012
    solid.offset = 1.0
    _add_subsurf(cap_dome, 1, 2)
    _link_obj(cap_dome, col, mats["cap"])
    groups["Cap"].append(cap_dome)

    # Raised cap panel seam piping (6 ribs converging at top button)
    for p_idx in range(6):
        th = (p_idx / 6.0) * 2.0 * math.pi + math.pi / 6.0
        curve_data = bpy.data.curves.new(name=f"Cap_Seam_{p_idx}", type="CURVE")
        curve_data.dimensions = "3D"
        curve_data.bevel_depth = 0.0032
        curve_data.bevel_resolution = 4
        spline = curve_data.splines.new("POLY")
        pts = 20
        spline.points.add(pts - 1)
        for i in range(pts):
            t = i / (pts - 1)
            phi = -0.04 + t * (math.pi / 2.0 + 0.04)
            px = cap_center.x + (cap_rx + 0.006) * math.cos(phi) * math.cos(th)
            py = cap_center.y + (cap_ry + 0.006) * math.cos(phi) * math.sin(th)
            pz = cap_center.z + (cap_rz + 0.006) * math.sin(phi)
            spline.points[i].co = (px, py, pz, 1.0)
        seam_obj = bpy.data.objects.new(f"Cap_Seam_{p_idx}", curve_data)
        bpy.context.scene.collection.objects.link(seam_obj)
        bpy.ops.object.select_all(action="DESELECT")
        seam_obj.select_set(True)
        bpy.context.view_layer.objects.active = seam_obj
        bpy.ops.object.convert(target="MESH")
        _link_obj(bpy.context.active_object, col, mats["cap"])
        groups["Cap"].append(bpy.context.active_object)

    # Cap sweatband bottom trim ring
    bpy.ops.mesh.primitive_torus_add(
        major_segments=96,
        minor_segments=20,
        major_radius=0.285,
        minor_radius=0.011,
        location=(cap_center.x, cap_center.y, cap_center.z - 0.012),
    )
    cap_band = bpy.context.active_object
    cap_band.name = "Cap_RimBand"
    cap_band.scale = (1.03, 0.98, 0.85)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _link_obj(cap_band, col, mats["cap"])
    groups["Cap"].append(cap_band)

    # Top Button
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=32, ring_count=20, radius=0.026, location=(cap_center.x, cap_center.y, cap_center.z + cap_rz + 0.014)
    )
    top_btn = bpy.context.active_object
    top_btn.name = "Cap_TopButton"
    top_btn.scale = (1.0, 1.0, 0.52)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _link_obj(top_btn, col, mats["cap"])
    groups["Cap"].append(top_btn)

    # Curved Baseball Cap Brim / Visor
    bm = bmesh.new()
    u_steps = 48
    v_steps = 20
    brim_grid: list[list[bmesh.types.BMVert]] = []
    for vi in range(v_steps + 1):
        vf = vi / v_steps  # 0 = attached to cap forehead, 1 = front visor tip
        row = []
        for ui in range(u_steps + 1):
            uf = (ui / u_steps) * 2.0 - 1.0  # -1 left edge to +1 right edge
            ang = -math.pi / 2.0 + uf * math.radians(52.0)
            base_x = cap_center.x + (cap_rx + 0.002) * math.cos(ang)
            base_y = cap_center.y + (cap_ry + 0.002) * math.sin(ang)
            # Extend forward with smooth oval tip curve
            ext = 0.165 * (1.0 - 0.34 * (uf * uf))
            px = base_x + uf * 0.028 * vf
            py = base_y - ext * vf
            # Arch downward slightly at sides & slope gently downward at front
            pz = (cap_center.z - 0.008) - 0.036 * vf - 0.026 * (uf * uf) * (0.4 + 0.6 * vf)
            row.append(bm.verts.new((px, py, pz)))
        brim_grid.append(row)

    for vi in range(v_steps):
        for ui in range(u_steps):
            bm.faces.new((
                brim_grid[vi][ui],
                brim_grid[vi][ui + 1],
                brim_grid[vi + 1][ui + 1],
                brim_grid[vi + 1][ui],
            ))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    brim_mesh = bpy.data.meshes.new("Cap_Brim_Mesh")
    bm.to_mesh(brim_mesh)
    bm.free()

    brim = bpy.data.objects.new("Cap_Brim", brim_mesh)
    bpy.context.scene.collection.objects.link(brim)
    solid_b = brim.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid_b.thickness = 0.015
    solid_b.offset = 0.0
    _add_subsurf(brim, 1, 2)
    _link_obj(brim, col, mats["cap"])
    groups["Cap"].append(brim)

    # Rear snapback strap detail on back of cap (360° completion)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, cap_center.y + cap_ry + 0.005, cap_center.z + 0.008))
    strap = bpy.context.active_object
    strap.name = "Cap_BackStrap"
    strap.scale = (0.14, 0.014, 0.026)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bm = bmesh.new()
    bm.from_mesh(strap.data)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.005, segments=3, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(strap.data)
    bm.free()
    _link_obj(strap, col, mats["cap"])
    groups["Cap"].append(strap)

    # 3D Yellow "TORI" Lettering curved tightly across front cap crown
    letter_specs = [
        ("T", math.radians(-22.0), 0.44),
        ("O", math.radians(-6.5), 0.45),
        ("R", math.radians(9.0), 0.45),
        ("I", math.radians(21.5), 0.44),
    ]
    for ch, ang, z_ratio in letter_specs:
        objs = _build_curved_letter_mesh(
            letter=ch,
            angle_rad=ang,
            cap_center=cap_center,
            cap_rx=cap_rx + 0.008,
            cap_ry=cap_ry + 0.008,
            cap_rz=cap_rz + 0.008,
            letter_z_ratio=z_ratio,
            mat_fill=mats["tori_text"],
            mat_outline=mats["tori_outline"],
            col=col,
            size=0.095,
        )
        groups["Cap"].extend(objs)

    return groups
