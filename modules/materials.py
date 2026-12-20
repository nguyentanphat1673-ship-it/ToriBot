"""PBR Material & Procedural 4K Texture Generator for Tori-Bot (Blender 4.2+ LTS).

Generates high-resolution seamless PBR image textures purely with NumPy and packs
them directly into Blender images so they export cleanly inside standalone GLB files
without requiring external libraries (like Pillow) on the headless Blender runner.
"""

from __future__ import annotations

import os
import math
import numpy as np
import bpy


def _height_to_normal_rgba(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Convert a 2D float heightmap [0, 1] into a tangent-space normal map RGBA [0, 1]."""
    dy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    dx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(height)
    length = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    nx = (nx / length) * 0.5 + 0.5
    ny = (ny / length) * 0.5 + 0.5
    nz = (nz / length) * 0.5 + 0.5
    alpha = np.ones_like(height)
    return np.stack([nx, ny, nz, alpha], axis=-1).astype(np.float32)


def _create_packed_image(
    name: str,
    rgba: np.ndarray,
    textures_dir: str,
    is_data: bool = False,
) -> bpy.types.Image:
    """Create a Blender image from a (H, W, 4) float32 array [0, 1], save PNG, and pack."""
    height, width, _ = rgba.shape
    existing = bpy.data.images.get(name)
    if existing is not None:
        bpy.data.images.remove(existing)

    img = bpy.data.images.new(name=name, width=width, height=height, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).ravel())

    os.makedirs(textures_dir, exist_ok=True)
    filepath = os.path.join(textures_dir, f"{name}.png")
    img.filepath_raw = filepath
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def _make_pbr_material(
    name: str,
    base_color: tuple[float, float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.5,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.05,
    sheen_weight: float = 0.0,
    sheen_roughness: float = 0.5,
    specular_ior: float = 0.5,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    base_img: bpy.types.Image | None = None,
    normal_img: bpy.types.Image | None = None,
    normal_strength: float = 0.5,
    rough_img: bpy.types.Image | None = None,
    uv_scale: float = 1.0,
) -> bpy.types.Material:
    """Build a glTF 2.0 compatible Principled BSDF material (Blender 4.0+ socket names)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        bpy.data.materials.remove(existing)

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular_ior
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen_weight
        bsdf.inputs["Sheen Roughness"].default_value = sheen_roughness
    if emission_color is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission_color
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    need_uv = base_img is not None or normal_img is not None or rough_img is not None
    mapping = None
    if need_uv:
        tex_coord = nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-800, 0)
        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-600, 0)
        mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    if base_img is not None:
        tex_base = nodes.new("ShaderNodeTexImage")
        tex_base.location = (-320, 260)
        tex_base.image = base_img
        links.new(mapping.outputs["Vector"], tex_base.inputs["Vector"])
        links.new(tex_base.outputs["Color"], bsdf.inputs["Base Color"])

    if rough_img is not None:
        tex_rough = nodes.new("ShaderNodeTexImage")
        tex_rough.location = (-320, -20)
        tex_rough.image = rough_img
        links.new(mapping.outputs["Vector"], tex_rough.inputs["Vector"])
        links.new(tex_rough.outputs["Color"], bsdf.inputs["Roughness"])

    if normal_img is not None:
        tex_norm = nodes.new("ShaderNodeTexImage")
        tex_norm.location = (-320, -320)
        tex_norm.image = normal_img
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.location = (-40, -320)
        nmap.inputs["Strength"].default_value = normal_strength
        links.new(mapping.outputs["Vector"], tex_norm.inputs["Vector"])
        links.new(tex_norm.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _generate_twill_textures(
    prefix: str,
    color_rgb: tuple[float, float, float],
    res: int,
    textures_dir: str,
    diag_freq: int = 96,
    grain_amp: float = 0.035,
    base_rough: float = 0.72,
) -> tuple[bpy.types.Image, bpy.types.Image, bpy.types.Image]:
    """Generate seamless diagonal twill woven fabric BaseColor, Normal, and Roughness maps."""
    rng = np.random.default_rng(abs(hash(prefix)) % (2**32))
    coords = np.linspace(0.0, 2.0 * math.pi, res, endpoint=False, dtype=np.float32)
    u, v = np.meshgrid(coords, coords)

    twill = 0.5 + 0.5 * np.sin((u + v) * diag_freq)
    weft = 0.5 + 0.5 * np.sin(u * diag_freq * 2.0)
    warp = 0.5 + 0.5 * np.sin(v * diag_freq * 2.0)
    micro = rng.normal(0.0, 0.03, (res, res)).astype(np.float32)

    height = np.clip(0.55 * twill + 0.25 * weft + 0.20 * warp + micro, 0.0, 1.0)
    shade = 1.0 + (height - 0.5) * grain_amp * 2.0

    r = np.clip(color_rgb[0] * shade, 0.0, 1.0)
    g = np.clip(color_rgb[1] * shade, 0.0, 1.0)
    b = np.clip(color_rgb[2] * shade, 0.0, 1.0)
    base_rgba = np.stack([r, g, b, np.ones_like(r)], axis=-1).astype(np.float32)

    rough = np.clip(base_rough + (0.5 - height) * 0.14, 0.25, 0.96)
    rough_rgba = np.stack([rough, rough, rough, np.ones_like(rough)], axis=-1).astype(np.float32)
    norm_rgba = _height_to_normal_rgba(height, strength=3.0)

    base_img = _create_packed_image(f"{prefix}_BaseColor", base_rgba, textures_dir, is_data=False)
    norm_img = _create_packed_image(f"{prefix}_Normal", norm_rgba, textures_dir, is_data=True)
    rough_img = _create_packed_image(f"{prefix}_Roughness", rough_rgba, textures_dir, is_data=True)
    return base_img, norm_img, rough_img


def _generate_brushed_metal_textures(
    prefix: str,
    color_rgb: tuple[float, float, float],
    res: int,
    textures_dir: str,
    base_rough: float = 0.28,
) -> tuple[bpy.types.Image, bpy.types.Image, bpy.types.Image]:
    """Generate clean, subtly brushed anodized/machined metal PBR maps."""
    rng = np.random.default_rng(abs(hash(prefix)) % (2**32))
    streak = rng.normal(0.0, 0.06, (res, 1)).astype(np.float32)
    fine = rng.normal(0.0, 0.02, (res, res)).astype(np.float32)
    row_phase = np.linspace(0.0, 2.0 * math.pi, res, endpoint=False, dtype=np.float32)
    wave = (0.04 * np.sin(row_phase * 24.0))[:, None]
    height = np.clip(0.5 + streak + fine + wave, 0.0, 1.0)

    # Very subtle radial/horizontal tint modulation to stay crisp & manga-clean
    tint = 1.0 + (height - 0.5) * 0.07
    r = np.clip(color_rgb[0] * tint, 0.0, 1.0)
    g = np.clip(color_rgb[1] * tint, 0.0, 1.0)
    b = np.clip(color_rgb[2] * tint, 0.0, 1.0)
    base_rgba = np.stack([r, g, b, np.ones_like(r)], axis=-1).astype(np.float32)

    rough = np.clip(base_rough + (0.5 - height) * 0.14, 0.12, 0.65)
    rough_rgba = np.stack([rough, rough, rough, np.ones_like(rough)], axis=-1).astype(np.float32)
    norm_rgba = _height_to_normal_rgba(height, strength=1.4)

    base_img = _create_packed_image(f"{prefix}_BaseColor", base_rgba, textures_dir, is_data=False)
    norm_img = _create_packed_image(f"{prefix}_Normal", norm_rgba, textures_dir, is_data=True)
    rough_img = _create_packed_image(f"{prefix}_Roughness", rough_rgba, textures_dir, is_data=True)
    return base_img, norm_img, rough_img


def _generate_striped_tie_textures(
    res: int,
    textures_dir: str,
) -> tuple[bpy.types.Image, bpy.types.Image, bpy.types.Image]:
    """Generate vibrant diagonal red & yellow silk striped necktie PBR maps."""
    coords = np.linspace(0.0, 1.0, res, endpoint=False, dtype=np.float32)
    u, v = np.meshgrid(coords, coords)

    # 45-degree diagonal stripes matching the classic Tori-Bot reference
    stripe_phase = ((u * 5.0 + v * 5.0) % 1.0)
    is_red = (stripe_phase < 0.5).astype(np.float32)
    # Thin darker border seam between red and yellow stripes for crisp silk look
    edge_dist = np.minimum(np.abs(stripe_phase - 0.5), np.minimum(stripe_phase, 1.0 - stripe_phase))
    seam = np.clip(edge_dist / 0.018, 0.0, 1.0)

    # Fine diagonal silk twill texture
    silk = 0.5 + 0.5 * np.sin((u * 2.0 * math.pi + v * 2.0 * math.pi) * 140.0)
    silk_mod = 0.96 + 0.08 * silk

    red = np.array([0.84, 0.06, 0.05], dtype=np.float32)
    yellow = np.array([0.99, 0.84, 0.04], dtype=np.float32)

    r = (red[0] * is_red + yellow[0] * (1.0 - is_red)) * silk_mod * (0.85 + 0.15 * seam)
    g = (red[1] * is_red + yellow[1] * (1.0 - is_red)) * silk_mod * (0.85 + 0.15 * seam)
    b = (red[2] * is_red + yellow[2] * (1.0 - is_red)) * silk_mod * (0.85 + 0.15 * seam)
    base_rgba = np.stack([r, g, b, np.ones_like(r)], axis=-1).astype(np.float32)

    height = np.clip(0.35 + 0.50 * silk * seam, 0.0, 1.0)
    rough = np.clip(0.38 + (0.5 - silk) * 0.10, 0.24, 0.56)
    rough_rgba = np.stack([rough, rough, rough, np.ones_like(rough)], axis=-1).astype(np.float32)
    norm_rgba = _height_to_normal_rgba(height, strength=1.8)

    base_img = _create_packed_image("Mat_Tie_BaseColor", base_rgba, textures_dir, is_data=False)
    norm_img = _create_packed_image("Mat_Tie_Normal", norm_rgba, textures_dir, is_data=True)
    rough_img = _create_packed_image("Mat_Tie_Roughness", rough_rgba, textures_dir, is_data=True)
    return base_img, norm_img, rough_img


def create_all_materials(textures_dir: str, texture_res: int = 2048) -> dict[str, bpy.types.Material]:
    """Generate all packed PBR materials and return them keyed by logical name."""
    os.makedirs(textures_dir, exist_ok=True)
    mats: dict[str, bpy.types.Material] = {}

    # 1. Baseball Cap — Vibrant Magenta-Purple woven twill
    cap_b, cap_n, cap_r = _generate_twill_textures(
        "Mat_Cap_Magenta", (0.76, 0.04, 0.72), texture_res, textures_dir, diag_freq=110, grain_amp=0.04, base_rough=0.72
    )
    mats["cap"] = _make_pbr_material(
        "Mat_Cap_Magenta",
        base_color=(0.76, 0.04, 0.72, 1.0),
        metallic=0.0,
        roughness=0.72,
        sheen_weight=0.35,
        sheen_roughness=0.55,
        base_img=cap_b,
        normal_img=cap_n,
        normal_strength=0.45,
        rough_img=cap_r,
        uv_scale=2.0,
    )

    # 2. Cap "TORI" Lettering — Bright Yellow embroidered/vinyl raised badge
    mats["tori_text"] = _make_pbr_material(
        "Mat_Cap_TORI_Yellow",
        base_color=(0.98, 0.88, 0.03, 1.0),
        metallic=0.0,
        roughness=0.36,
        coat_weight=0.25,
        coat_roughness=0.2,
    )

    mats["tori_outline"] = _make_pbr_material(
        "Mat_Cap_TORI_Outline",
        base_color=(0.14, 0.03, 0.16, 1.0),
        metallic=0.0,
        roughness=0.55,
    )

    # 3. Light Gray Mechanical Faceplate & Respirator Body
    face_b, face_n, face_r = _generate_brushed_metal_textures(
        "Mat_Faceplate_Gray", (0.64, 0.66, 0.70), texture_res, textures_dir, base_rough=0.32
    )
    mats["metal_light"] = _make_pbr_material(
        "Mat_Metal_LightGray",
        base_color=(0.64, 0.66, 0.70, 1.0),
        metallic=0.58,
        roughness=0.32,
        coat_weight=0.2,
        coat_roughness=0.18,
        base_img=face_b,
        normal_img=face_n,
        normal_strength=0.22,
        rough_img=face_r,
        uv_scale=2.0,
    )

    # 4. Medium Gray Mechanical Filters, Claws, Ankles, Heels
    med_b, med_n, med_r = _generate_brushed_metal_textures(
        "Mat_Metal_MidGray", (0.44, 0.46, 0.49), texture_res, textures_dir, base_rough=0.34
    )
    mats["metal_mid"] = _make_pbr_material(
        "Mat_Metal_MidGray",
        base_color=(0.44, 0.46, 0.49, 1.0),
        metallic=0.72,
        roughness=0.34,
        coat_weight=0.15,
        coat_roughness=0.22,
        base_img=med_b,
        normal_img=med_n,
        normal_strength=0.26,
        rough_img=med_r,
        uv_scale=2.0,
    )

    # 5. Dark Gunmetal Outer Helmet Shell, Eye Bezels, Bolts, Inner Joints
    dark_b, dark_n, dark_r = _generate_brushed_metal_textures(
        "Mat_Metal_Dark", (0.14, 0.15, 0.17), texture_res, textures_dir, base_rough=0.36
    )
    mats["metal_dark"] = _make_pbr_material(
        "Mat_Metal_Dark",
        base_color=(0.14, 0.15, 0.17, 1.0),
        metallic=0.78,
        roughness=0.36,
        coat_weight=0.15,
        coat_roughness=0.2,
        base_img=dark_b,
        normal_img=dark_n,
        normal_strength=0.25,
        rough_img=dark_r,
        uv_scale=2.0,
    )

    # 6. Glossy Black Eye Lenses — Deep optical black glass with mirror-like reflections
    mats["eye_lens"] = _make_pbr_material(
        "Mat_Eye_Lens_Gloss",
        base_color=(0.012, 0.012, 0.016, 1.0),
        metallic=0.05,
        roughness=0.035,
        specular_ior=0.95,
        coat_weight=1.0,
        coat_roughness=0.015,
    )

    # 7. Crisp White Eye Specular Accent Ring (subtle optical inner rim depth)
    mats["eye_highlight"] = _make_pbr_material(
        "Mat_Eye_Lens_Highlight",
        base_color=(0.95, 0.97, 1.0, 1.0),
        metallic=0.0,
        roughness=0.1,
        emission_color=(0.95, 0.97, 1.0, 1.0),
        emission_strength=0.45,
    )

    # 8. Respirator Deep Void Interior
    mats["respirator_inner"] = _make_pbr_material(
        "Mat_Respirator_Inner",
        base_color=(0.025, 0.026, 0.030, 1.0),
        metallic=0.35,
        roughness=0.78,
    )

    # 9. White Laboratory Coat — Fine heavy cotton twill
    coat_b, coat_n, coat_r = _generate_twill_textures(
        "Mat_LabCoat_White", (0.91, 0.92, 0.935), texture_res, textures_dir, diag_freq=130, grain_amp=0.022, base_rough=0.78
    )
    mats["coat"] = _make_pbr_material(
        "Mat_LabCoat_White",
        base_color=(0.91, 0.92, 0.935, 1.0),
        metallic=0.0,
        roughness=0.78,
        sheen_weight=0.28,
        sheen_roughness=0.6,
        base_img=coat_b,
        normal_img=coat_n,
        normal_strength=0.32,
        rough_img=coat_r,
        uv_scale=3.0,
    )

    # 10. Coat Button — Satin pearl white
    mats["button"] = _make_pbr_material(
        "Mat_Coat_Button",
        base_color=(0.86, 0.87, 0.89, 1.0),
        metallic=0.05,
        roughness=0.28,
        coat_weight=0.4,
        coat_roughness=0.15,
    )

    # 11. Inner Shirt — Soft cool off-white / pale blue-gray
    shirt_b, shirt_n, shirt_r = _generate_twill_textures(
        "Mat_Shirt_Light", (0.80, 0.83, 0.87), texture_res, textures_dir, diag_freq=140, grain_amp=0.018, base_rough=0.75
    )
    mats["shirt"] = _make_pbr_material(
        "Mat_Shirt_Light",
        base_color=(0.80, 0.83, 0.87, 1.0),
        metallic=0.0,
        roughness=0.75,
        base_img=shirt_b,
        normal_img=shirt_n,
        normal_strength=0.25,
        rough_img=shirt_r,
        uv_scale=2.5,
    )

    # 12. Red & Yellow Diagonally Striped Necktie
    tie_b, tie_n, tie_r = _generate_striped_tie_textures(texture_res, textures_dir)
    mats["tie"] = _make_pbr_material(
        "Mat_Necktie_Striped",
        base_color=(0.9, 0.2, 0.1, 1.0),
        metallic=0.0,
        roughness=0.38,
        sheen_weight=0.45,
        sheen_roughness=0.32,
        coat_weight=0.15,
        coat_roughness=0.25,
        base_img=tie_b,
        normal_img=tie_n,
        normal_strength=0.25,
        rough_img=tie_r,
        uv_scale=1.0,
    )

    # 13. Deep Blue-Purple Trousers
    pants_b, pants_n, pants_r = _generate_twill_textures(
        "Mat_Trousers_Indigo", (0.075, 0.045, 0.42), texture_res, textures_dir, diag_freq=115, grain_amp=0.032, base_rough=0.80
    )
    mats["trousers"] = _make_pbr_material(
        "Mat_Trousers_Indigo",
        base_color=(0.075, 0.045, 0.42, 1.0),
        metallic=0.0,
        roughness=0.80,
        sheen_weight=0.25,
        sheen_roughness=0.65,
        base_img=pants_b,
        normal_img=pants_n,
        normal_strength=0.36,
        rough_img=pants_r,
        uv_scale=2.5,
    )

    # 14. Polished Black Shoe Toe Cap
    mats["shoe_black"] = _make_pbr_material(
        "Mat_Shoe_PolishedBlack",
        base_color=(0.02, 0.02, 0.025, 1.0),
        metallic=0.08,
        roughness=0.12,
        specular_ior=0.75,
        coat_weight=0.95,
        coat_roughness=0.06,
    )

    return mats
