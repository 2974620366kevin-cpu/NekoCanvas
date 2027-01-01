"""CPU mannequin renderer for Anima outline guidance. No external assets."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

# Base Blinn-Phong colours (matching toyxyz outline_control_4px.png for person 0)
PERSON_MESH_COLORS = [
    (142, 108, 222),  # Person 0: purple-violet
    (82, 194, 206),   # Person 1: teal-cyan
]
PERSON_OUTLINE_COLORS = [
    (196, 255, 0),    # Person 0 complement: lime-yellow
    (255, 118, 62),   # Person 1 complement: coral-orange
]
PERSON_SHADED_COLORS = [
    (216, 190, 146),  # warm skin-beige (3dpose_6200 style)
    (184, 198, 214),  # cool light tone
]
PERSON_REGIONAL_COLORS = [
    (150, 250, 40),
    (250, 40, 220),
]
PROP_REGIONAL_COLORS = {
    "guitar": (250, 140, 40),
    "violin": (250, 140, 40),
    "umbrella": (40, 175, 255),
    "book": (40, 240, 200),
    "cup": (255, 230, 70),
    "cat": (255, 180, 90),
    "bag": (200, 120, 60),
}

def _norm(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    return v / n if n > 1e-8 else np.array([0.0, 0.0, 1.0], dtype=np.float32)


def _rot_y(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float32)


class ZBuffer3D:
    def __init__(self, width: int, height: int) -> None:
        self.W = int(width)
        self.H = int(height)
        self.z = np.full((self.H, self.W), -1e9, dtype=np.float32)
        self.n = np.zeros((self.H, self.W, 3), dtype=np.float32)
        self.pid = np.zeros((self.H, self.W), dtype=np.int16)  # 0=bg, 1=p0, 2=p1, 10+=prop
        self.part = np.zeros((self.H, self.W), dtype=np.int16)  # depth-jump grouping
        self._part_seq = 1

    def next_part(self) -> int:
        p = self._part_seq
        self._part_seq += 1
        return p

    def ellipsoid(
        self,
        center: tuple[float, float, float],
        radii: tuple[float, float, float],
        pid: int,
        part_id: int | None = None,
        rot_y_deg: float = 0.0,
    ) -> None:
        cx, cy, cz = center
        rx, ry, rz = [max(1.0, float(v)) for v in radii]
        part = part_id if part_id is not None else self.next_part()
        rmax = max(rx, ry, rz)
        x0 = max(0, int(math.floor(cx - rmax - 2)))
        x1 = min(self.W, int(math.ceil(cx + rmax + 2)))
        y0 = max(0, int(math.floor(cy - rmax - 2)))
        y1 = min(self.H, int(math.ceil(cy + rmax + 2)))
        if x1 <= x0 or y1 <= y0:
            return
        xs = np.arange(x0, x1, dtype=np.float32) - cx
        ys = np.arange(y0, y1, dtype=np.float32) - cy
        gx, gy = np.meshgrid(xs, ys)

        # Rotate into local frame if yawed
        if abs(rot_y_deg) > 1e-3:
            a = math.radians(-rot_y_deg)
            ca, sa = math.cos(a), math.sin(a)
            # Local (lx, ly, lz): lx = ca*gx + sa*gz, lz = -sa*gx + ca*gz
            # Solve quadratic in gz for (lx/rx)^2 + (gy/ry)^2 + (lz/rz)^2 = 1
            A = (sa / rx) ** 2 + (ca / rz) ** 2
            B = 2.0 * gx * ca * sa * (1.0 / (rx * rx) - 1.0 / (rz * rz))
            C = (gx * ca / rx) ** 2 + (gy / ry) ** 2 + (gx * sa / rz) ** 2 - 1.0
            disc = B * B - 4.0 * A * C
            hit = disc >= 0.0
            if not np.any(hit):
                return
            gz = np.zeros_like(gx)
            gz[hit] = (-B[hit] + np.sqrt(np.maximum(0.0, disc[hit]))) / (2.0 * A)
            lx = ca * gx + sa * gz
            ly = gy
            lz = -sa * gx + ca * gz
            # Local normal -> rotate back to world
            lnx, lny, lnz = lx / (rx * rx), ly / (ry * ry), lz / (rz * rz)
            nx = ca * lnx - sa * lnz
            ny = lny
            nz = sa * lnx + ca * lnz
            z_world = cz + gz
        else:
            q = 1.0 - (gx / rx) ** 2 - (gy / ry) ** 2
            hit = q >= 0.0
            if not np.any(hit):
                return
            lz = np.sqrt(np.maximum(0.0, q)) * rz
            nx, ny, nz = gx / (rx * rx), gy / (ry * ry), lz / (rz * rz)
            z_world = cz + lz

        inv = 1.0 / np.maximum(1e-6, np.sqrt(nx * nx + ny * ny + nz * nz))
        z_cur = self.z[y0:y1, x0:x1]
        upd = hit & (z_world > z_cur)
        if not np.any(upd):
            return
        z_cur[upd] = z_world[upd]
        self.pid[y0:y1, x0:x1][upd] = pid
        self.part[y0:y1, x0:x1][upd] = part
        nsub = self.n[y0:y1, x0:x1]
        nsub[upd, 0] = nx[upd] * inv[upd]
        nsub[upd, 1] = ny[upd] * inv[upd]
        nsub[upd, 2] = nz[upd] * inv[upd]

    def sphere(self, c: tuple[float, float, float], r: float, pid: int, part_id: int) -> None:
        self.ellipsoid(c, (r, r, r), pid=pid, part_id=part_id)

    def capsule(
        self,
        a: tuple[float, float, float],
        b: tuple[float, float, float],
        ra: float,
        rb: float,
        pid: int,
        part_id: int | None = None,
    ) -> None:
        """Exact analytical tapered cylinder + smooth spherical endcaps (glass-smooth Phong normals)."""
        part = part_id if part_id is not None else self.next_part()
        ax, ay, az = float(a[0]), float(a[1]), float(a[2])
        bx, by, bz = float(b[0]), float(b[1]), float(b[2])
        ra = max(1.0, float(ra))
        rb = max(1.0, float(rb))
        self.sphere((ax, ay, az), ra, pid=pid, part_id=part)
        self.sphere((bx, by, bz), rb, pid=pid, part_id=part)

        abx, aby, abz = bx - ax, by - ay, bz - az
        len2_xy = abx * abx + aby * aby
        if len2_xy < 1e-3:
            return
        rmax = max(ra, rb)
        x0 = max(0, int(math.floor(min(ax, bx) - rmax - 2)))
        x1 = min(self.W, int(math.ceil(max(ax, bx) + rmax + 2)))
        y0 = max(0, int(math.floor(min(ay, by) - rmax - 2)))
        y1 = min(self.H, int(math.ceil(max(ay, by) + rmax + 2)))
        if x1 <= x0 or y1 <= y0:
            return

        xs = np.arange(x0, x1, dtype=np.float32)
        ys = np.arange(y0, y1, dtype=np.float32)
        gx, gy = np.meshgrid(xs, ys)
        pax, pay = gx - ax, gy - ay
        # Exact 2D closest parameter t along segment projection
        t = np.clip((pax * abx + pay * aby) / len2_xy, 0.0, 1.0)
        # 1 refinement step for 3D foreshortened cylinder feel
        cx = ax + t * abx
        cy = ay + t * aby
        cz = az + t * abz
        r = ra + t * (rb - ra)
        dx = gx - cx
        dy = gy - cy
        d2 = dx * dx + dy * dy
        hit = (t > 0.0) & (t < 1.0) & (d2 <= r * r)
        if not np.any(hit):
            return
        dz_surf = np.sqrt(np.maximum(0.0, r * r - d2))
        # Account for 3D tilt of cylinder axis in normal computation
        ab_len = math.sqrt(len2_xy + abz * abz) + 1e-6
        slope_z = abz / ab_len
        z_world = cz + dz_surf * math.sqrt(max(0.15, 1.0 - slope_z * slope_z * 0.4))

        z_cur = self.z[y0:y1, x0:x1]
        upd = hit & (z_world > z_cur)
        if not np.any(upd):
            return
        # Surface normal perpendicular to segment axis (smooth cylindrical shading)
        nx = dx
        ny = dy
        nz = dz_surf
        # Subtract component along axis for true tapered tube normal
        ax_u, ay_u, az_u = abx / ab_len, aby / ab_len, abz / ab_len
        dot_a = nx * ax_u + ny * ay_u + nz * az_u
        nx = nx - dot_a * ax_u
        ny = ny - dot_a * ay_u
        nz = nz - dot_a * az_u
        inv = 1.0 / np.maximum(1e-6, np.sqrt(nx * nx + ny * ny + nz * nz))

        z_cur[upd] = z_world[upd]
        self.pid[y0:y1, x0:x1][upd] = pid
        self.part[y0:y1, x0:x1][upd] = part
        nsub = self.n[y0:y1, x0:x1]
        nsub[upd, 0] = nx[upd] * inv[upd]
        nsub[upd, 1] = ny[upd] * inv[upd]
        nsub[upd, 2] = nz[upd] * inv[upd]

    def dome(
        self,
        center: tuple[float, float, float],
        half_w: float,
        height: float,
        pid: int,
    ) -> None:
        """Upper semi-ellipse dome (for shared umbrella silhouette in regional map)."""
        cx, cy, cz = center
        x0 = max(0, int(math.floor(cx - half_w - 2)))
        x1 = min(self.W, int(math.ceil(cx + half_w + 2)))
        y0 = max(0, int(math.floor(cy - height - 2)))
        y1 = min(self.H, int(math.ceil(cy + 2)))
        if x1 <= x0 or y1 <= y0:
            return
        xs = np.arange(x0, x1, dtype=np.float32) - cx
        ys = np.arange(y0, y1, dtype=np.float32) - cy
        gx, gy = np.meshgrid(xs, ys)
        hit = (gy <= 0.0) & (((gx / max(1.0, half_w)) ** 2 + (gy / max(1.0, height)) ** 2) <= 1.0)
        z_cur = self.z[y0:y1, x0:x1]
        upd = hit & (cz > z_cur)
        if np.any(upd):
            z_cur[upd] = cz
            self.pid[y0:y1, x0:x1][upd] = pid
            self.part[y0:y1, x0:x1][upd] = self.next_part()
            self.n[y0:y1, x0:x1][upd] = [0.0, 0.0, 1.0]

    def rounded_box(
        self,
        center: tuple[float, float, float],
        half_w: float,
        half_h: float,
        thickness: float,
        pid: int,
        tilt_deg: float = 0.0,
    ) -> None:
        """Flat rounded panel for props (guitar/book/etc.) in regional map."""
        cx, cy, cz = center
        rad = math.radians(tilt_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        rmax = math.hypot(half_w, half_h) + 2
        x0 = max(0, int(math.floor(cx - rmax)))
        x1 = min(self.W, int(math.ceil(cx + rmax)))
        y0 = max(0, int(math.floor(cy - rmax)))
        y1 = min(self.H, int(math.ceil(cy + rmax)))
        if x1 <= x0 or y1 <= y0:
            return
        xs = np.arange(x0, x1, dtype=np.float32) - cx
        ys = np.arange(y0, y1, dtype=np.float32) - cy
        gx, gy = np.meshgrid(xs, ys)
        lx = ca * gx + sa * gy
        ly = -sa * gx + ca * gy
        hit = (np.abs(lx) <= half_w) & (np.abs(ly) <= half_h)
        z_world = cz + thickness
        z_cur = self.z[y0:y1, x0:x1]
        upd = hit & (z_world > z_cur)
        if np.any(upd):
            z_cur[upd] = z_world
            self.pid[y0:y1, x0:x1][upd] = pid
            self.part[y0:y1, x0:x1][upd] = self.next_part()
            self.n[y0:y1, x0:x1][upd] = [0.0, 0.0, 1.0]


def _add_hand(
    zb: ZBuffer3D,
    wrist: tuple[float, float, float],
    forearm_dir: np.ndarray,
    hand_scale: float,
    pid: int,
    part_id: int,
    side: str,        # anatomical "right" or "left"
    facing: str,      # "front" or "back"
    gesture: str,     # "wave_open" | "relaxed" | "grip" | "spread" | "fret" | "strum"
) -> None:
    """Attach articulated palm + 5 two-segment fingers (anatomically oriented)."""
    wx, wy, wz = wrist
    # For front-facing: anatomical right hand waving has thumb on +x (inward toward head),
    # anatomical left hand waving has thumb on -x (inward toward head).
    inward_sign = 1.0 if side == "right" else -1.0
    if facing == "back":
        inward_sign = -inward_sign

    if gesture in ("wave_open", "spread"):
        # Palm upright facing camera, 5 fanned fingers clearly separated
        palm_up = _norm(np.array([-0.14 * inward_sign, -1.0, 0.08], dtype=np.float32))
        palm_lat = _norm(np.array([inward_sign * 1.0, -0.14, 0.0], dtype=np.float32))
        palm_fwd = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        pw, ph = hand_scale * 0.56, hand_scale * 0.62
        pc = np.array([wx, wy, wz], dtype=np.float32) + palm_up * (ph * 0.55)
        zb.ellipsoid((float(pc[0]), float(pc[1]), float(pc[2])), (pw, ph, hand_scale * 0.24), pid=pid, part_id=part_id)

        # Fingers: (lat_offset, ang_from_up_deg, len1, len2, r)
        # Positive angle tilts toward inward_sign (thumb side)
        specs = [
            (0.90, 56.0, 0.48, 0.40, 0.16),    # thumb (pointing inward toward head)
            (0.62, 18.0, 0.60, 0.48, 0.13),    # index
            (0.18, 2.0,  0.66, 0.52, 0.135),   # middle
            (-0.26, -12.0, 0.60, 0.48, 0.13),  # ring
            (-0.68, -26.0, 0.46, 0.36, 0.115), # pinky
        ]
        for lat_f, ang_deg, l1, l2, rf in specs:
            a = math.radians(ang_deg)
            fdir = _norm(palm_up * math.cos(a) + palm_lat * math.sin(a) + palm_fwd * 0.06)
            base = pc + palm_lat * (lat_f * pw * 0.90) + palm_up * (ph * (0.15 if lat_f > 0.7 else 0.72))
            mid = base + fdir * (l1 * hand_scale)
            tip = mid + _norm(fdir + palm_fwd * 0.10) * (l2 * hand_scale)
            r = rf * hand_scale
            zb.capsule(tuple(base), tuple(mid), r, r * 0.90, pid=pid, part_id=part_id)
            zb.capsule(tuple(mid), tuple(tip), r * 0.90, r * 0.72, pid=pid, part_id=part_id)
    else:
        # Relaxed / gripping / playing hand: aligned with forearm direction + subtle curved fingers
        fd = _norm(forearm_dir)
        # Lateral axis perpendicular to forearm in XY plane
        lat = _norm(np.array([-fd[1], fd[0], 0.0], dtype=np.float32))
        if lat[0] * inward_sign < 0:
            lat = -lat
        curl = 0.65 if gesture in ("grip", "fret", "strum") else 0.30
        pc = np.array([wx, wy, wz], dtype=np.float32) + fd * (hand_scale * 0.38)
        zb.ellipsoid((float(pc[0]), float(pc[1]), float(pc[2])), (hand_scale * 0.42, hand_scale * 0.44, hand_scale * 0.25), pid=pid, part_id=part_id)
        for i, lat_f in enumerate([0.75, 0.48, 0.12, -0.22, -0.56]):
            flen = (0.42 if i == 0 else (0.56 if i == 2 else 0.50)) * hand_scale
            spread = (0.35 if i == 0 else (0.08 * (2 - i))) * lat
            base = pc + lat * (lat_f * hand_scale * 0.38) + fd * (hand_scale * (0.05 if i == 0 else 0.25))
            mid = base + _norm(fd + spread + np.array([0.0, 0.0, curl * 0.4], dtype=np.float32)) * (flen * 0.55)
            tip = mid + _norm(fd + np.array([0.0, 0.0, curl * 0.95], dtype=np.float32)) * (flen * 0.45)
            r = (0.145 if i == 0 else 0.118) * hand_scale
            zb.capsule(tuple(base), tuple(mid), r, r * 0.90, pid=pid, part_id=part_id)
            zb.capsule(tuple(mid), tuple(tip), r * 0.90, r * 0.72, pid=pid, part_id=part_id)


def _shade_buffers(
    zb: ZBuffer3D,
    mode: str,
    props_colors: dict[int, tuple[int, int, int]],
) -> Image.Image:
    H, W = zb.H, zb.W
    rgb = np.zeros((H, W, 3), dtype=np.float32)

    if mode == "regional":
        for i in (1, 2):
            m = zb.pid == i
            if np.any(m):
                rgb[m] = PERSON_REGIONAL_COLORS[i - 1]
        for pid, col in props_colors.items():
            m = zb.pid == pid
            if np.any(m):
                rgb[m] = col
        return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")

    # Blinn-Phong lighting matching toyxyz 3D mesh references
    L = _norm(np.array([-0.42, -0.52, 0.74], dtype=np.float32))
    V = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    Hv = _norm(L + V)
    ndotl = np.clip(zb.n[:, :, 0] * L[0] + zb.n[:, :, 1] * L[1] + zb.n[:, :, 2] * L[2], 0.0, 1.0)
    ndoth = np.clip(zb.n[:, :, 0] * Hv[0] + zb.n[:, :, 1] * Hv[1] + zb.n[:, :, 2] * Hv[2], 0.0, 1.0)
    spec = np.power(ndoth, 24.0) * 0.42
    diff = 0.24 + 0.72 * ndotl

    palette = PERSON_MESH_COLORS if mode == "outline" else PERSON_SHADED_COLORS
    for i in (1, 2):
        m = zb.pid == i
        if not np.any(m):
            continue
        base = np.array(palette[i - 1], dtype=np.float32)
        for c in range(3):
            rgb[:, :, c][m] = base[c] * diff[m] + 255.0 * spec[m]

    if mode == "outline":
        # 4px complementary neon outline along silhouette, ID borders, and sharp depth edges
        for i in (1, 2):
            m = zb.pid == i
            if not np.any(m):
                continue
            outer = ndimage.binary_dilation(m, iterations=2) ^ ndimage.binary_erosion(m, iterations=1)
            # Internal depth jumps within same person (arm overlapping torso, fingers, etc.)
            z_p = np.where(m, zb.z, np.nan)
            dz_x = np.abs(np.diff(np.pad(z_p, ((0, 0), (0, 1)), constant_values=np.nan), axis=1))
            dz_y = np.abs(np.diff(np.pad(z_p, ((0, 1), (0, 0)), constant_values=np.nan), axis=0))
            dz = np.maximum(np.nan_to_num(dz_x, nan=0.0), np.nan_to_num(dz_y, nan=0.0))
            # Edge threshold scaled to resolution (~14 px depth discontinuity)
            edge_thr = max(11.0, min(W, H) * 0.020)
            inner_edge = m & (dz > edge_thr)
            inner_thick = ndimage.binary_dilation(inner_edge, iterations=1) & m
            # Also mark person-to-person overlap boundary
            other = (zb.pid > 0) & (zb.pid != i) & (zb.pid < 10)
            p_border = m & ndimage.binary_dilation(other, iterations=2)
            # Draw outline (only over bg or this person's edge pixels, never erase closer person)
            ocol = PERSON_OUTLINE_COLORS[i - 1]
            draw_outer = outer & (zb.pid == 0)
            draw_inner = (inner_thick | p_border) | (outer & m)
            rgb[draw_outer] = ocol
            rgb[draw_inner] = ocol

    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")


def make_half_masks(
    width: int,
    height: int,
    fade_lo: float = 0.43,
    fade_hi: float = 0.57,
) -> dict[str, Image.Image]:
    """Build smooth C1 cosine-feathered left/right ownership masks (sum == 1.0 everywhere)."""
    x = np.linspace(0.0, 1.0, int(width), dtype=np.float32)
    t = np.clip((x - fade_lo) / (fade_hi - fade_lo), 0.0, 1.0)
    right_1d = 0.5 * (1.0 - np.cos(np.pi * t))
    left_1d = 1.0 - right_1d
    left_arr = np.broadcast_to((left_1d * 255.0).round().clip(0, 255).astype(np.uint8)[None, :], (int(height), int(width)))
    right_arr = np.broadcast_to((right_1d * 255.0).round().clip(0, 255).astype(np.uint8)[None, :], (int(height), int(width)))
    return {
        "mask_left_half": Image.fromarray(left_arr.copy(), mode="L"),
        "mask_right_half": Image.fromarray(right_arr.copy(), mode="L"),
    }


def render_scene_controls(plan: dict[str, Any]) -> dict[str, Image.Image]:
    """Render an outline and two soft masks at the fixed control resolution."""
    W = int(plan["width"])
    H = int(plan["height"])
    zb_body = ZBuffer3D(W, H)
    zb_reg = ZBuffer3D(W, H)
    props_colors: dict[int, tuple[int, int, int]] = {}

    for idx, ch in enumerate(plan.get("characters", [])):
        pid = idx + 1
        facing = ch.get("facing", "front")
        kps = ch["keypoints_3d"]  # name -> (x_norm, y_norm, z_px)
        scale = float(ch.get("body_scale_px", min(W, H) * 0.16))

        def pt(name: str) -> tuple[float, float, float] | None:
            v = kps.get(name)
            if v is None:
                return None
            return (float(v[0]) * W, float(v[1]) * H, float(v[2]))

        neck, nose = pt("neck"), pt("nose")
        ls, rs = pt("l_shoulder"), pt("r_shoulder")
        lh, rh = pt("l_hip"), pt("r_hip")
        head_yaw = float(ch.get("head_yaw_deg", 0.0))

        # Torso (slimmer anime female proportions: clavicles/chest -> tapered waist -> pelvis)
        if ls and rs and lh and rh:
            chest_c = ((ls[0] + rs[0]) * 0.5, (ls[1] + rs[1]) * 0.5 + scale * 0.30, (ls[2] + rs[2]) * 0.5)
            pelvis_c = ((lh[0] + rh[0]) * 0.5, (lh[1] + rh[1]) * 0.5 - scale * 0.04, (lh[2] + rh[2]) * 0.5)
            sh_w = max(scale * 0.48, abs(ls[0] - rs[0]) * 0.48)
            hip_w = max(scale * 0.44, abs(lh[0] - rh[0]) * 0.56)
            torso_h = max(scale * 0.52, abs(pelvis_c[1] - chest_c[1]))
            torso_part = zb_body.next_part()
            for zb in (zb_body, zb_reg):
                # Smooth trapezius/shoulder bridge
                zb.capsule(rs, ls, scale * 0.16, scale * 0.16, pid=pid, part_id=torso_part)
                zb.ellipsoid(chest_c, (sh_w * 0.90, torso_h * 0.62, sh_w * 0.54), pid=pid, part_id=torso_part, rot_y_deg=head_yaw * 0.25)
                zb.ellipsoid(
                    ((chest_c[0] + pelvis_c[0]) * 0.5, (chest_c[1] + pelvis_c[1]) * 0.5, (chest_c[2] + pelvis_c[2]) * 0.5 - 2),
                    (hip_w * 0.68, torso_h * 0.52, sh_w * 0.42), pid=pid, part_id=torso_part,
                )
                zb.ellipsoid(pelvis_c, (hip_w * 0.92, scale * 0.30, sh_w * 0.48), pid=pid, part_id=torso_part)

        # Neck + Head + nose bump for clear facing direction
        if neck and nose:
            head_r = float(ch.get("head_r_px", scale * 0.36))
            head_c = (nose[0], nose[1] - head_r * 0.08, nose[2])
            for zb in (zb_body, zb_reg):
                zb.capsule(neck, head_c, scale * 0.145, scale * 0.135, pid=pid)
                zb.ellipsoid(head_c, (head_r * 0.84, head_r * 1.04, head_r * 0.90), pid=pid, rot_y_deg=head_yaw)
            if facing != "back":
                yr = math.radians(head_yaw)
                nx = head_c[0] + math.sin(yr) * head_r * 0.82
                nz = head_c[2] + math.cos(yr) * head_r * 0.82
                zb_body.ellipsoid((nx, head_c[1] + head_r * 0.10, nz), (head_r * 0.13, head_r * 0.18, head_r * 0.20), pid=pid)

        # Arms + articulated 5-finger hands
        gestures = ch.get("hand_gestures", {})
        for side, s_k, e_k, w_k in (
            ("right", "r_shoulder", "r_elbow", "r_wrist"),
            ("left", "l_shoulder", "l_elbow", "l_wrist"),
        ):
            s_p, e_p, w_p = pt(s_k), pt(e_k), pt(w_k)
            if s_p and e_p:
                arm_part = zb_body.next_part()
                for zb in (zb_body, zb_reg):
                    zb.capsule(s_p, e_p, scale * 0.155, scale * 0.125, pid=pid, part_id=arm_part)
                if w_p:
                    for zb in (zb_body, zb_reg):
                        zb.capsule(e_p, w_p, scale * 0.125, scale * 0.095, pid=pid, part_id=arm_part)
                    fdir = np.array([w_p[0] - e_p[0], w_p[1] - e_p[1], w_p[2] - e_p[2]], dtype=np.float32)
                    hand_sc = scale * 0.29
                    _add_hand(zb_body, w_p, fdir, hand_sc, pid=pid, part_id=arm_part, side=side, facing=facing, gesture=gestures.get(side, "relaxed"))
                    _add_hand(zb_reg, w_p, fdir, hand_sc, pid=pid, part_id=arm_part, side=side, facing=facing, gesture=gestures.get(side, "relaxed"))

        # Legs + Feet
        for side, h_k, k_k, a_k in (
            ("right", "r_hip", "r_knee", "r_ankle"),
            ("left", "l_hip", "l_knee", "l_ankle"),
        ):
            h_p, k_p, a_p = pt(h_k), pt(k_k), pt(a_k)
            if h_p and k_p:
                leg_part = zb_body.next_part()
                for zb in (zb_body, zb_reg):
                    zb.capsule(h_p, k_p, scale * 0.25, scale * 0.175, pid=pid, part_id=leg_part)
                if a_p:
                    for zb in (zb_body, zb_reg):
                        zb.capsule(k_p, a_p, scale * 0.17, scale * 0.105, pid=pid, part_id=leg_part)
                        # Simple foot capsule slightly forward/down
                        toe = (a_p[0] + (scale * 0.04 if side == "left" else -scale * 0.04), a_p[1] + scale * 0.14, a_p[2] + scale * 0.26)
                        zb.capsule(a_p, toe, scale * 0.10, scale * 0.085, pid=pid, part_id=leg_part)

    # Props in regional map ONLY (do NOT pollute 3D human body mesh for outline_7000!)
    for p_idx, prop in enumerate(plan.get("props", [])):
        prop_pid = 10 + p_idx
        kind = prop.get("kind", "book")
        props_colors[prop_pid] = PROP_REGIONAL_COLORS.get(kind, (250, 200, 60))
        bx, by, bw, bh = prop["bbox"]  # normalized x, y, w, h
        if kind == "umbrella":
            zb_reg.dome(((bx + bw * 0.5) * W, (by + bh) * H, 24.0), bw * 0.5 * W, bh * H, pid=prop_pid)
        else:
            cx, cy = (bx + bw * 0.5) * W, (by + bh * 0.5) * H
            zb_reg.rounded_box((cx, cy, 24.0), bw * 0.5 * W, bh * 0.5 * H, 10.0, pid=prop_pid, tilt_deg=float(prop.get("tilt_deg", 0.0)))

    out = {"mesh3d_outline": _shade_buffers(zb_body, "outline", props_colors)}
    # Soft feathered per-character masks for ConditioningSetMask
    chars = plan.get("characters", [])
    if len(chars) >= 2:
        for slot_i, slot in enumerate(("left", "right")):
            m = (zb_reg.pid == (slot_i + 1)).astype(np.float32)
            # Include props owned by this character
            cid = chars[slot_i].get("id")
            for p_idx, prop in enumerate(plan.get("props", [])):
                if prop.get("owner") == cid:
                    m = np.maximum(m, (zb_reg.pid == (10 + p_idx)).astype(np.float32))
            # Dilate generously for clothing/hair/instrument silhouette + feather
            m = ndimage.binary_dilation(m > 0.5, iterations=max(18, int(min(W, H) * 0.035))).astype(np.uint8) * 255
            mi = Image.fromarray(m, mode="L").filter(ImageFilter.GaussianBlur(radius=max(14, min(W, H) * 0.025)))
            out[f"mask_{slot}"] = mi
        out.update(make_half_masks(W, H))

    return out
