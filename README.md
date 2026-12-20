# Tori-Bot — High-Fidelity 3D Tribute Model (Blender 4.2+ CI Pipeline)

A complete procedural Blender Python (`bpy`) project that builds, rigs, animates, exports (`.glb` + `.blend`), and renders a collectible-quality 3D **Tori-Bot** tribute model inspired by Akira Toriyama's iconic avatar — automatically inside **GitHub Actions** so you never need to install Blender locally (works great from Android!).

## Project Structure

```text
ToriBot/
├── build.py                      # Master build, export, and render script
├── modules/
│   ├── __init__.py
│   ├── head.py                   # Helmet shell, mask, oval glossy eyes, respirator, side filters, magenta TORI cap
│   ├── body.py                   # Torso core, articulated arms, C-claws, legs, ankle joints, gray/black shoes
│   ├── clothing.py               # Oversized white lab coat, lapels, pockets, cuffs, buttons, shirt, striped tie, trousers
│   ├── materials.py              # Pure-NumPy PBR texture generator (BaseColor, Normal, Roughness) & Principled BSDF materials
│   ├── rig.py                    # Full skeleton hierarchy + rigid mechanical & smooth fabric skin weights
│   ├── animations.py             # 8 named clips pushed to NLA tracks for glTF export
│   └── rendering.py              # Cycles CPU studio lighting & 8-angle showcase renderer
├── .github/workflows/build.yml   # Automated Ubuntu runner workflow (installs Blender 4.2.3 LTS)
└── README.md
```

## How to Build & Download on Android (No Local Blender Needed)

1. Create a new GitHub repository (via the GitHub app or mobile browser).
2. Upload the contents of this `ToriBot/` folder to the root of the repository (so `build.py`, `modules/`, and `.github/workflows/build.yml` sit at the repo root).
3. Open the **Actions** tab on GitHub → select **Build Tori-Bot 3D Model** → tap **Run workflow**.
4. Choose your preferred settings:
   - `texture_resolution`: `2048` (fast default) or `4096` (4K PBR maps)
   - `render_resolution`: `1024`, `2048`, or `4096` (4K showcase renders)
   - `render_samples`: `32`, `64`, or `128`
5. Wait for the workflow to complete, then open the completed run and download **`ToriBot_Deliverable.zip`** from **Artifacts**.

## Output Contents (`ToriBot_Deliverable.zip`)

- **`ToriBot_Master.blend`** — Editable Blender 4.2+ source project with organized collections, packed textures, rig, and animations.
- **`ToriBot_Rigged.glb`** — Standalone glTF 2.0 binary with embedded PBR textures, full armature, and all 8 named animation clips (`Idle`, `Walk`, `Run`, `Wave`, `Head_Scratch`, `Look_Around`, `Claw_Open_Close`, `Signature_Pose`).
- **`Textures/`** — Generated seamless PNG BaseColor, Normal, and Roughness maps.
- **`Renders/`** — 8 Cycles studio renders:
  - `01_front.png`, `02_back.png`, `03_left_side.png`, `04_right_side.png`
  - `05_three_quarter.png`, `06_closeup_face.png`, `07_closeup_mechanical.png`, `08_signature_pose.png`
- **`Source/`** — Copy of all Python source scripts and this README.
# ToriBot
