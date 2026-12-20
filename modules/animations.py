"""Named Animation Clips for Tori-Bot (exported as NLA tracks inside GLB)."""

from __future__ import annotations

import math
import bpy


def _reset_pose(arm_obj: bpy.types.Object) -> None:
    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def _kf_rot(arm_obj: bpy.types.Object, bone_name: str, frame: int, rx: float, ry: float, rz: float) -> None:
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def _kf_loc(arm_obj: bpy.types.Object, bone_name: str, frame: int, lx: float, ly: float, lz: float) -> None:
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return
    pb.location = (lx, ly, lz)
    pb.keyframe_insert(data_path="location", frame=frame)


def _kf_scale(arm_obj: bpy.types.Object, bone_name: str, frame: int, sx: float, sy: float, sz: float) -> None:
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return
    pb.scale = (sx, sy, sz)
    pb.keyframe_insert(data_path="scale", frame=frame)


def _push_to_nla(arm_obj: bpy.types.Object, action: bpy.types.Action, start_frame: int) -> None:
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    track = arm_obj.animation_data.nla_tracks.new()
    track.name = action.name
    strip = track.strips.new(action.name, start_frame, action)
    strip.name = action.name
    track.mute = False


def _new_action(arm_obj: bpy.types.Object, name: str) -> bpy.types.Action:
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name=name)
    act.use_fake_user = True
    arm_obj.animation_data.action = act
    _reset_pose(arm_obj)
    return act


def build_all_animations(arm_obj: bpy.types.Object) -> dict[str, bpy.types.Action]:
    """Create all 8 named animation clips and stash them onto NLA tracks for glTF export."""
    bpy.context.scene.render.fps = 30
    actions: dict[str, bpy.types.Action] = {}
    cursor = 1

    # 1. Idle (120 frames, subtle breathing loop)
    act = _new_action(arm_obj, "Idle")
    for f, s in [(1, 0.0), (30, 1.0), (60, 0.0), (90, -1.0), (120, 0.0)]:
        _kf_loc(arm_obj, "Pelvis", f, 0.0, 0.0, 0.008 * s)
        _kf_rot(arm_obj, "Chest", f, 1.8 * s, 0.0, 1.5 * s)
        _kf_rot(arm_obj, "Head", f, -1.2 * s, 2.2 * s, 2.5 * s)
        _kf_rot(arm_obj, "Tie_01", f, 2.5 * s, 0.0, 1.8 * s)
        _kf_rot(arm_obj, "Claw_L_A", f, 0.0, 0.0, 4.0 * s)
        _kf_rot(arm_obj, "Claw_L_B", f, 0.0, 0.0, -4.0 * s)
        _kf_rot(arm_obj, "Claw_R_A", f, 0.0, 0.0, -4.0 * s)
        _kf_rot(arm_obj, "Claw_R_B", f, 0.0, 0.0, 4.0 * s)
    # Subtle blink around frame 52
    for f, sz in [(49, 1.0), (52, 0.12), (55, 1.0)]:
        _kf_scale(arm_obj, "Eye_L", f, 1.0, 1.0, sz)
        _kf_scale(arm_obj, "Eye_R", f, 1.0, 1.0, sz)
    _push_to_nla(arm_obj, act, cursor)
    actions["Idle"] = act
    cursor += 130

    # 2. Walk (30 frames, cheerful waddle-walk cycle)
    act = _new_action(arm_obj, "Walk")
    for f, phase in [(1, 0.0), (8, 0.25), (15, 0.5), (23, 0.75), (30, 1.0)]:
        sn = math.sin(phase * 2.0 * math.pi)
        cs = math.cos(phase * 2.0 * math.pi)
        _kf_loc(arm_obj, "Pelvis", f, 0.0, 0.0, 0.020 * abs(sn))
        _kf_rot(arm_obj, "Pelvis", f, 0.0, 5.0 * sn, 6.0 * sn)
        _kf_rot(arm_obj, "Thigh_L", f, 26.0 * sn, 0.0, 0.0)
        _kf_rot(arm_obj, "Thigh_R", f, -26.0 * sn, 0.0, 0.0)
        _kf_rot(arm_obj, "Shin_L", f, max(0.0, -28.0 * cs), 0.0, 0.0)
        _kf_rot(arm_obj, "Shin_R", f, max(0.0, 28.0 * cs), 0.0, 0.0)
        _kf_rot(arm_obj, "UpperArm_L", f, -24.0 * sn, 0.0, 8.0)
        _kf_rot(arm_obj, "UpperArm_R", f, 24.0 * sn, 0.0, -8.0)
        _kf_rot(arm_obj, "Coat_Front_L_01", f, -10.0 * abs(sn) + 5.0 * sn, 0.0, 4.0)
        _kf_rot(arm_obj, "Coat_Front_R_01", f, -10.0 * abs(sn) - 5.0 * sn, 0.0, -4.0)
        _kf_rot(arm_obj, "Coat_Back_01", f, 12.0 * abs(sn), 0.0, 0.0)
        _kf_rot(arm_obj, "Tie_01", f, 6.0 * sn, 0.0, 3.0 * cs)
    _push_to_nla(arm_obj, act, cursor)
    actions["Walk"] = act
    cursor += 40

    # 3. Run (20 frames, energetic cartoon run)
    act = _new_action(arm_obj, "Run")
    for f, phase in [(1, 0.0), (5, 0.25), (10, 0.5), (15, 0.75), (20, 1.0)]:
        sn = math.sin(phase * 2.0 * math.pi)
        cs = math.cos(phase * 2.0 * math.pi)
        _kf_loc(arm_obj, "Pelvis", f, 0.0, 0.0, 0.042 * abs(sn))
        _kf_rot(arm_obj, "Spine", f, 14.0, 0.0, 4.0 * sn)
        _kf_rot(arm_obj, "Thigh_L", f, 44.0 * sn, 0.0, 0.0)
        _kf_rot(arm_obj, "Thigh_R", f, -44.0 * sn, 0.0, 0.0)
        _kf_rot(arm_obj, "Shin_L", f, max(0.0, -48.0 * cs), 0.0, 0.0)
        _kf_rot(arm_obj, "Shin_R", f, max(0.0, 48.0 * cs), 0.0, 0.0)
        _kf_rot(arm_obj, "UpperArm_L", f, -42.0 * sn, 0.0, 14.0)
        _kf_rot(arm_obj, "Forearm_L", f, -38.0, 0.0, 0.0)
        _kf_rot(arm_obj, "UpperArm_R", f, 42.0 * sn, 0.0, -14.0)
        _kf_rot(arm_obj, "Forearm_R", f, -38.0, 0.0, 0.0)
        _kf_rot(arm_obj, "Coat_Back_01", f, 26.0, 0.0, 0.0)
    _push_to_nla(arm_obj, act, cursor)
    actions["Run"] = act
    cursor += 30

    # 4. Wave (90 frames, friendly left-arm wave)
    act = _new_action(arm_obj, "Wave")
    for f, t in [(1, 0.0), (15, 1.0), (75, 1.0), (90, 0.0)]:
        _kf_rot(arm_obj, "UpperArm_L", f, -10.0 * t, 0.0, 125.0 * t)
        _kf_rot(arm_obj, "Chest", f, 0.0, -5.0 * t, -4.0 * t)
        _kf_rot(arm_obj, "Head", f, 0.0, 6.0 * t, -6.0 * t)
    for f, w in [(15, 0.0), (27, 22.0), (39, -18.0), (51, 22.0), (63, -18.0), (75, 0.0)]:
        _kf_rot(arm_obj, "Forearm_L", f, 0.0, 0.0, w)
        _kf_rot(arm_obj, "Claw_L_A", f, 0.0, 0.0, 14.0)
        _kf_rot(arm_obj, "Claw_L_B", f, 0.0, 0.0, -14.0)
    _push_to_nla(arm_obj, act, cursor)
    actions["Wave"] = act
    cursor += 100

    # 5. Head_Scratch (90 frames, iconic right-arm behind cap scratching)
    act = _new_action(arm_obj, "Head_Scratch")
    for f, t in [(1, 0.0), (18, 1.0), (72, 1.0), (90, 0.0)]:
        _kf_rot(arm_obj, "UpperArm_R", f, -14.0 * t, 0.0, -112.0 * t)
        _kf_rot(arm_obj, "Forearm_R", f, 20.0 * t, 0.0, -96.0 * t)
        _kf_rot(arm_obj, "Head", f, 4.0 * t, 8.0 * t, -4.0 * t)
    for f, sc in [(18, 0.0), (28, 12.0), (38, -8.0), (48, 12.0), (58, -8.0), (72, 0.0)]:
        _kf_rot(arm_obj, "Wrist_R", f, 0.0, 0.0, sc)
        _kf_rot(arm_obj, "Claw_R_A", f, 0.0, 0.0, -10.0 - sc * 0.4)
        _kf_rot(arm_obj, "Claw_R_B", f, 0.0, 0.0, 10.0 + sc * 0.4)
    _push_to_nla(arm_obj, act, cursor)
    actions["Head_Scratch"] = act
    cursor += 100

    # 6. Look_Around (120 frames, curious inspection)
    act = _new_action(arm_obj, "Look_Around")
    for f, hy, hx, cy in [
        (1, 0.0, 0.0, 0.0),
        (30, 32.0, -6.0, 10.0),
        (60, 0.0, 8.0, 0.0),
        (90, -32.0, -6.0, -10.0),
        (120, 0.0, 0.0, 0.0),
    ]:
        _kf_rot(arm_obj, "Head", f, hx, hy, 0.0)
        _kf_rot(arm_obj, "Chest", f, 0.0, cy, 0.0)
    for f, sz in [(20, 1.0), (23, 0.1), (26, 1.0), (80, 1.0), (83, 0.1), (86, 1.0)]:
        _kf_scale(arm_obj, "Eye_L", f, 1.0, 1.0, sz)
        _kf_scale(arm_obj, "Eye_R", f, 1.0, 1.0, sz)
    _push_to_nla(arm_obj, act, cursor)
    actions["Look_Around"] = act
    cursor += 130

    # 7. Claw_Open_Close (60 frames, mechanical hand articulation showcase)
    act = _new_action(arm_obj, "Claw_Open_Close")
    for f, open_ang, wrist_r in [(1, 0.0, 0.0), (15, 28.0, 20.0), (30, -8.0, 0.0), (45, 28.0, -20.0), (60, 0.0, 0.0)]:
        _kf_rot(arm_obj, "UpperArm_L", f, -22.0, 0.0, 14.0)
        _kf_rot(arm_obj, "Forearm_L", f, -28.0, 0.0, 0.0)
        _kf_rot(arm_obj, "Wrist_L", f, 0.0, wrist_r, 0.0)
        _kf_rot(arm_obj, "Claw_L_A", f, 0.0, 0.0, -open_ang)
        _kf_rot(arm_obj, "Claw_L_B", f, 0.0, 0.0, open_ang)

        _kf_rot(arm_obj, "UpperArm_R", f, -22.0, 0.0, -14.0)
        _kf_rot(arm_obj, "Forearm_R", f, -28.0, 0.0, 0.0)
        _kf_rot(arm_obj, "Wrist_R", f, 0.0, -wrist_r, 0.0)
        _kf_rot(arm_obj, "Claw_R_A", f, 0.0, 0.0, open_ang)
        _kf_rot(arm_obj, "Claw_R_B", f, 0.0, 0.0, -open_ang)
    _push_to_nla(arm_obj, act, cursor)
    actions["Claw_Open_Close"] = act
    cursor += 70

    # 8. Signature_Pose (30 frames held pose matching 1000172231.jpg!)
    act = _new_action(arm_obj, "Signature_Pose")
    for f in (1, 15, 30):
        # Right arm raised behind the magenta cap, elbow bent out
        _kf_rot(arm_obj, "Clavicle_R", f, 0.0, 0.0, -12.0)
        _kf_rot(arm_obj, "UpperArm_R", f, -8.0, 12.0, -108.0)
        _kf_rot(arm_obj, "Forearm_R", f, 12.0, 0.0, -96.0)
        _kf_rot(arm_obj, "Wrist_R", f, 0.0, -15.0, -8.0)
        _kf_rot(arm_obj, "Claw_R_A", f, 0.0, 0.0, -10.0)
        _kf_rot(arm_obj, "Claw_R_B", f, 0.0, 0.0, 10.0)

        # Left arm resting calmly by side showing open C-claw
        _kf_rot(arm_obj, "UpperArm_L", f, 4.0, 0.0, 10.0)
        _kf_rot(arm_obj, "Forearm_L", f, -6.0, 0.0, 4.0)
        _kf_rot(arm_obj, "Claw_L_A", f, 0.0, 0.0, -8.0)
        _kf_rot(arm_obj, "Claw_L_B", f, 0.0, 0.0, 8.0)

        # Friendly upright posture with subtle tilt
        _kf_rot(arm_obj, "Chest", f, 0.0, 0.0, 1.5)
        _kf_rot(arm_obj, "Head", f, 2.0, -2.0, -1.5)
        _kf_rot(arm_obj, "Tie_01", f, 1.5, 0.0, 0.0)
    _push_to_nla(arm_obj, act, cursor)
    actions["Signature_Pose"] = act

    # Leave armature active on Signature_Pose for initial showcase display
    arm_obj.animation_data.action = actions["Signature_Pose"]
    bpy.context.scene.frame_set(15)
    return actions
