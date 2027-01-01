"""Build normalized keypoints for the supported two-person poses."""
from typing import Any

def _base_figure(
    cx: float,
    head_y: float,
    scale_px: float,
    W: int,
    H: int,
    *,
    facing: str = "front",
    seated: bool = False,
    head_yaw_deg: float = 0.0,
    z_base: float = 0.0,
) -> dict[str, tuple[float, float, float]]:
    """Build standard anatomically valid front-facing COCO-18 3D skeleton."""
    sx = scale_px / float(W)
    sy = scale_px / float(H)
    sh_w = 0.62 * sx
    hip_w = 0.44 * sx
    neck_y = head_y + 0.56 * sy
    sh_y = neck_y + 0.22 * sy
    hip_y = sh_y + 1.48 * sy
    knee_y = hip_y + (0.72 if seated else 1.25) * sy
    ankle_y = knee_y + (0.85 if seated else 1.25) * sy

    # Front facing: own right (r_*) on viewer's LEFT (-x); own left (l_*) on viewer's RIGHT (+x)
    sgn = -1.0 if facing == "front" else 1.0
    kps: dict[str, tuple[float, float, float]] = {
        "nose": (cx, head_y, z_base + 12.0),
        "neck": (cx, neck_y, z_base),
        "r_shoulder": (cx + sgn * sh_w, sh_y, z_base),
        "l_shoulder": (cx - sgn * sh_w, sh_y, z_base),
        "r_hip": (cx + sgn * hip_w, hip_y, z_base),
        "l_hip": (cx - sgn * hip_w, hip_y, z_base),
        "r_knee": (cx + sgn * hip_w * 0.96, knee_y, z_base + (38.0 if seated else 4.0)),
        "l_knee": (cx - sgn * hip_w * 0.96, knee_y, z_base + (38.0 if seated else 4.0)),
        "r_ankle": (cx + sgn * hip_w * 0.92, ankle_y, z_base + (32.0 if seated else 0.0)),
        "l_ankle": (cx - sgn * hip_w * 0.92, ankle_y, z_base + (32.0 if seated else 0.0)),
        # Default relaxed arms
        "r_elbow": (cx + sgn * sh_w * 1.16, sh_y + 0.88 * sy, z_base + 2.0),
        "r_wrist": (cx + sgn * sh_w * 1.12, sh_y + 1.62 * sy, z_base + 12.0),
        "l_elbow": (cx - sgn * sh_w * 1.16, sh_y + 0.88 * sy, z_base + 2.0),
        "l_wrist": (cx - sgn * sh_w * 1.12, sh_y + 1.62 * sy, z_base + 12.0),
    }
    return kps


def _apply_pose_actions(
    kps: dict[str, tuple[float, float, float]],
    gestures: dict[str, str],
    props: list[dict[str, Any]],
    char_id: str,
    act: dict[str, Any],
    cx: float,
    scale_px: float,
    W: int,
    H: int,
    *,
    is_duet: bool = False,
    slot: str = "whole",
    z_base: float = 0.0,
) -> float:
    """Mutate keypoints/gestures/props for actions and return head_yaw_deg."""
    sx = scale_px / float(W)
    sy = scale_px / float(H)
    sh_y = kps["r_shoulder"][1]
    sh_w = abs(kps["l_shoulder"][0] - kps["r_shoulder"][0]) * 0.5
    head_yaw = 0.0
    # Guitar playing (compact inside owner's side so it never crosses into partner!)
    if act["guitar"]:
        # Right hand strums across torso, left hand frets neck slightly raised on viewer's right
        kps["r_elbow"] = (cx - sh_w * 1.24, sh_y + 0.68 * sy, z_base + 22.0)
        kps["r_wrist"] = (cx - sh_w * 0.14, sh_y + 1.02 * sy, z_base + 44.0)
        kps["l_elbow"] = (cx + sh_w * 1.05, sh_y + 0.88 * sy, z_base + 18.0)
        kps["l_wrist"] = (cx + sh_w * 0.96, sh_y + 0.52 * sy, z_base + 46.0)
        gestures["right"] = "strum"
        gestures["left"] = "fret"
        gx = cx - 0.92 * sx
        gy = sh_y + 0.64 * sy
        props.append({"kind": "guitar", "owner": char_id, "bbox": [gx, gy, 1.92 * sx, 0.96 * sy], "tilt_deg": -10.0})

    # Violin playing (left hand high supporting neck, right hand drawing bow across chest)
    if act["violin"]:
        kps["l_elbow"] = (cx + sh_w * 1.08, sh_y + 0.55 * sy, z_base + 24.0)
        kps["l_wrist"] = (cx + sh_w * 1.02, sh_y - 0.06 * sy, z_base + 48.0)
        kps["r_elbow"] = (cx - sh_w * 1.48, sh_y + 0.28 * sy, z_base + 26.0)
        kps["r_wrist"] = (cx - sh_w * 0.16, sh_y + 0.44 * sy, z_base + 50.0)
        gestures["left"] = "fret"
        gestures["right"] = "grip"
        props.append({"kind": "violin", "owner": char_id, "bbox": [cx - 0.30 * sx, sh_y - 0.22 * sy, 1.48 * sx, 0.62 * sy], "tilt_deg": -16.0})

    # Raised two-hand prop poses (clearly above table/lap level for seated & standing duets)
    if act.get("cup") and not (act.get("guitar") or act.get("violin")):
        kps["r_elbow"] = (cx - sh_w * 0.98, sh_y + 0.62 * sy, z_base + 28.0)
        kps["r_wrist"] = (cx - sh_w * 0.22, sh_y + 0.26 * sy, z_base + 54.0)
        kps["l_elbow"] = (cx + sh_w * 0.98, sh_y + 0.62 * sy, z_base + 28.0)
        kps["l_wrist"] = (cx + sh_w * 0.22, sh_y + 0.26 * sy, z_base + 54.0)
        gestures["right"] = "grip"
        gestures["left"] = "grip"
        props.append({"kind": "cup", "owner": char_id, "bbox": [cx - 0.22 * sx, sh_y + 0.08 * sy, 0.44 * sx, 0.34 * sy]})
    elif (act.get("bouquet") or act.get("teddy")) and not (act.get("guitar") or act.get("violin")):
        kps["r_elbow"] = (cx - sh_w * 1.02, sh_y + 0.66 * sy, z_base + 26.0)
        kps["r_wrist"] = (cx - sh_w * 0.24, sh_y + 0.42 * sy, z_base + 52.0)
        kps["l_elbow"] = (cx + sh_w * 1.02, sh_y + 0.66 * sy, z_base + 26.0)
        kps["l_wrist"] = (cx + sh_w * 0.24, sh_y + 0.42 * sy, z_base + 52.0)
        gestures["right"] = "grip"
        gestures["left"] = "grip"
        kind = "cat" if act.get("teddy") else "book"
        props.append({"kind": kind, "owner": char_id, "bbox": [cx - 0.34 * sx, sh_y + 0.16 * sy, 0.68 * sx, 0.56 * sy]})
    elif act.get("book") and not (act.get("guitar") or act.get("violin")):
        kps["r_elbow"] = (cx - sh_w * 1.02, sh_y + 0.66 * sy, z_base + 26.0)
        kps["r_wrist"] = (cx - sh_w * 0.40, sh_y + 0.42 * sy, z_base + 52.0)
        kps["l_elbow"] = (cx + sh_w * 1.02, sh_y + 0.66 * sy, z_base + 26.0)
        kps["l_wrist"] = (cx + sh_w * 0.40, sh_y + 0.42 * sy, z_base + 52.0)
        gestures["right"] = "grip"
        gestures["left"] = "grip"
        props.append({"kind": "book", "owner": char_id, "bbox": [cx - 0.42 * sx, sh_y + 0.16 * sy, 0.84 * sx, 0.56 * sy]})
    elif act.get("cat") and not (act.get("guitar") or act.get("violin")):
        kps["r_elbow"] = (cx - sh_w * 1.02, sh_y + 0.66 * sy, z_base + 24.0)
        kps["r_wrist"] = (cx - sh_w * 0.28, sh_y + 0.44 * sy, z_base + 50.0)
        kps["l_elbow"] = (cx + sh_w * 1.02, sh_y + 0.66 * sy, z_base + 24.0)
        kps["l_wrist"] = (cx + sh_w * 0.28, sh_y + 0.44 * sy, z_base + 50.0)
        gestures["right"] = "grip"
        gestures["left"] = "grip"
        props.append({"kind": "cat", "owner": char_id, "bbox": [cx - 0.36 * sx, sh_y + 0.18 * sy, 0.72 * sx, 0.58 * sy]})
    elif act.get("camera") and not (act.get("guitar") or act.get("violin")):
        kps["r_elbow"] = (cx - sh_w * 1.25, sh_y + 0.45 * sy, z_base + 26.0)
        kps["r_wrist"] = (cx - sh_w * 0.36, sh_y - 0.12 * sy, z_base + 56.0)
        kps["l_elbow"] = (cx + sh_w * 1.25, sh_y + 0.45 * sy, z_base + 26.0)
        kps["l_wrist"] = (cx + sh_w * 0.36, sh_y - 0.12 * sy, z_base + 56.0)
        gestures["right"] = "grip"
        gestures["left"] = "grip"
    elif (act.get("lantern") or act.get("fan") or act.get("letter")) and not (act.get("guitar") or act.get("violin")):
        kps["r_elbow"] = (cx - sh_w * 1.06, sh_y + 0.70 * sy, z_base + 24.0)
        kps["r_wrist"] = (cx - sh_w * 0.28, sh_y + 0.56 * sy, z_base + 50.0)
        kps["l_elbow"] = (cx + sh_w * 1.06, sh_y + 0.70 * sy, z_base + 24.0)
        kps["l_wrist"] = (cx + sh_w * 0.28, sh_y + 0.56 * sy, z_base + 50.0)
        gestures["right"] = "grip"
        gestures["left"] = "grip"

    # Waving (HIGH PRIORITY — overrides non-instrument waving arm clearly!)
    if act.get("wave") in ("right", "left") and not (act["guitar"] or act["violin"]):
        wside = act["wave"]
        if wside == "right":
            # Anatomical RIGHT hand = viewer's LEFT (-x)
            kps["r_elbow"] = (cx - sh_w * 1.62, sh_y + 0.32 * sy, z_base + 14.0)
            kps["r_wrist"] = (cx - sh_w * 1.88, sh_y - 0.62 * sy, z_base + 28.0)
            gestures["right"] = "wave_open"
            # Keep opposite arm relaxed down (or holding bag)
            if not act.get("bag"):
                kps["l_elbow"] = (cx + sh_w * 1.24, sh_y + 0.85 * sy, z_base + 0.0)
                kps["l_wrist"] = (cx + sh_w * 1.18, sh_y + 1.62 * sy, z_base + 8.0)
                gestures["left"] = "relaxed"
        else:
            # Anatomical LEFT hand = viewer's RIGHT (+x)
            kps["l_elbow"] = (cx + sh_w * 1.62, sh_y + 0.32 * sy, z_base + 14.0)
            kps["l_wrist"] = (cx + sh_w * 1.88, sh_y - 0.62 * sy, z_base + 28.0)
            gestures["left"] = "wave_open"
            if not act.get("bag"):
                kps["r_elbow"] = (cx - sh_w * 1.24, sh_y + 0.85 * sy, z_base + 0.0)
                kps["r_wrist"] = (cx - sh_w * 1.18, sh_y + 1.62 * sy, z_base + 8.0)
                gestures["right"] = "relaxed"

    return head_yaw


def control_plan(spec):
    W, H = 1152, 768
    full_body = spec.get("full", False)
    characters, props = [], []
    if spec["kind"] == "solo":
        W, H = 768, 1152
        scale = 178.0 if full_body else 210.0
        kps = _base_figure(.5, .21 if full_body else .23, scale, W, H)
        gestures = {}
        _apply_pose_actions(kps, gestures, props, "char_0",
                            dict(wave=spec["hand"], guitar=False, violin=False),.5,scale,W,H)
        # Restore the opposite arm across the torso after applying the wave.
        side, prefix, sign = ("left","l",1) if spec["hand"]=="right" else ("right","r",-1)
        y = kps["r_shoulder"][1]
        dx = abs(kps["l_shoulder"][0]-kps["r_shoulder"][0])*.5*sign
        kps[prefix+"_elbow"] = (.5+1.18*dx,y+.78*scale/H,18.)
        kps[prefix+"_wrist"] = (.5+.22*dx,y+.66*scale/H,48.)
        gestures[side]="grip"
        person=dict(id="char_0",slot="whole",facing="front",body_scale_px=scale,
                    head_r_px=scale*.36,head_yaw_deg=0.,keypoints_3d=kps,hand_gestures=gestures)
        return dict(width=W,height=H,characters=[person],props=[])
    if spec["kind"] == "hug":

        scale = 114.0 if full_body else 156.0
        head_y = 0.25 if full_body else 0.26
        cxs = (0.42, 0.58)
        k0 = _base_figure(cxs[0], head_y, scale, W, H, facing="front", seated=False, z_base=8.0)
        k1 = _base_figure(cxs[1], head_y + 0.015, scale, W, H, facing="front", seated=False, z_base=0.0)
        sx, sy = scale / float(W), scale / float(H)
        sh0, sh1 = k0["r_shoulder"][1], k1["r_shoulder"][1]
        # Natural hugging arms wrapping around partner's waist/shoulders
        k0["r_elbow"] = (cxs[0] - 0.58 * sx, sh0 + 0.72 * sy, 22.0)
        k0["r_wrist"] = (cxs[1] - 0.10 * sx, sh0 + 0.62 * sy, 34.0)
        k0["l_elbow"] = (cxs[0] + 0.62 * sx, sh0 + 0.58 * sy, -10.0)
        k0["l_wrist"] = (cxs[1] + 0.18 * sx, sh0 + 0.50 * sy, -8.0)
        k1["r_elbow"] = (cxs[1] - 0.62 * sx, sh1 + 0.60 * sy, -12.0)
        k1["r_wrist"] = (cxs[0] - 0.06 * sx, sh1 + 0.56 * sy, -6.0)
        k1["l_elbow"] = (cxs[1] + 0.74 * sx, sh1 + 0.70 * sy, 18.0)
        k1["l_wrist"] = (0.50, sh1 + 0.22 * sy, 38.0)  # holding umbrella shaft near center
        g0 = {"right": "grip", "left": "grip"}
        g1 = {"right": "grip", "left": "grip"}
        characters.append({
            "id": "char_0", "slot": "left", "facing": "front", "body_scale_px": scale,
            "head_r_px": scale * 0.36, "head_yaw_deg": 24.0, "keypoints_3d": k0, "hand_gestures": g0,
        })
        characters.append({
            "id": "char_1", "slot": "right", "facing": "front", "body_scale_px": scale,
            "head_r_px": scale * 0.36, "head_yaw_deg": -24.0, "keypoints_3d": k1, "hand_gestures": g1,
        })

    elif spec["kind"] == "props":
        seated = bool(spec.get("seated", False))
        scale = 178.0 if seated else (150.0 if full_body else 174.0)
        head_y = 0.27 if seated else (0.24 if full_body else 0.26)
        side_lists = (set(spec.get("left_props") or ()), set(spec.get("right_props") or ()))
        for idx, (slot, cx) in enumerate((("left", .30), ("right", .70))):
            own = side_lists[idx]
            act = {
                "guitar": "guitar" in own,
                "violin": "violin" in own,
                "cup": "cup" in own,
                "bouquet": "bouquet" in own,
                "book": "book" in own,
                "cat": "cat" in own,
                "camera": "camera" in own,
                "lantern": "lantern" in own,
                "fan": "fan" in own,
                "letter": "letter" in own,
                "teddy": "teddy" in own,
                "wave": None,
            }
            kps = _base_figure(cx, head_y, scale, W, H, facing="front", seated=seated)
            gestures = {"right": "relaxed", "left": "relaxed"}
            yaw = _apply_pose_actions(kps, gestures, props, f"char_{idx}", act, cx, scale, W, H, is_duet=True, slot=slot)
            characters.append({
                "id": f"char_{idx}", "slot": slot, "facing": "front", "body_scale_px": scale,
                "head_r_px": scale * 0.36, "head_yaw_deg": yaw, "keypoints_3d": kps, "hand_gestures": gestures,
            })

    else:
        scale = 150.0 if full_body else 174.0
        head_y = 0.24 if full_body else 0.26
        for idx, (slot, cx) in enumerate((("left", .30), ("right", .70))):
            player = spec["player"] == idx
            act = dict(guitar=player and spec["kind"] == "guitar",
                       violin=player and spec["kind"] == "violin",
                       wave=None if player else spec["hand"])
            kps = _base_figure(cx, head_y, scale, W, H, facing="front", seated=False)
            gestures = {"right": "relaxed", "left": "relaxed"}
            yaw = _apply_pose_actions(kps, gestures, props, f"char_{idx}", act, cx, scale, W, H, is_duet=True, slot=slot)
            characters.append({
                "id": f"char_{idx}", "slot": slot, "facing": "front", "body_scale_px": scale,
                "head_r_px": scale * 0.36, "head_yaw_deg": yaw, "keypoints_3d": kps, "hand_gestures": gestures,
            })


    return dict(width=W, height=H, characters=characters, props=props)
