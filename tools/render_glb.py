#!/usr/bin/env python3
"""Toon-style software render of the FemCop GLB (numpy rasteriser, no GL).

Usage: render_glb.py in.glb out.png [yaw_degrees]
Matches the game's look: quantised lambert bands, cool rim light, ink outline, night-city backdrop.
"""
import sys

import numpy as np
from PIL import Image

BANDS = (0.52, 0.78, 1.0)  # shadow / mid / lit multipliers
RIM = 0.55
BG_TOP = np.array([0.05, 0.06, 0.12])
BG_BOT = np.array([0.16, 0.08, 0.20])
OUTLINE = np.array([0.03, 0.04, 0.09])


def rotation_y(deg: float) -> np.ndarray:
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def load_parts(glb_path: str, yaw: float):
    import trimesh

    scene = trimesh.load(glb_path, force="scene")
    R = rotation_y(yaw)
    parts = []
    for name in scene.geometry:
        m = scene.geometry[name]
        v = np.asarray(m.vertices, dtype=np.float64) @ R.T
        f = np.asarray(m.faces)
        vis = m.visual
        uv = np.asarray(vis.uv, dtype=np.float64) if getattr(vis, "uv", None) is not None else None
        if uv is not None and len(uv) != len(v):
            uv = None
        mat = getattr(vis, "material", None)
        tex = None
        if mat is not None:
            tex = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
        img = np.asarray(tex.convert("RGB"), dtype=np.float64) / 255.0 if tex is not None else None
        parts.append((v, f, uv, img))
    return parts


def render(glb_path: str, out_path: str, yaw: float = 0.0, size: int = 1200) -> None:
    parts = load_parts(glb_path, yaw)
    allv = np.vstack([p[0] for p in parts])
    lo, hi = allv.min(axis=0), allv.max(axis=0)
    center = (lo + hi) / 2
    span = max((hi - lo)[0], (hi - lo)[1]) * 1.08
    scale = size / span

    grad = np.linspace(0, 1, size)[:, None, None]
    buf = BG_TOP[None, None, :] * (1 - grad) + BG_BOT[None, None, :] * grad
    buf = np.repeat(buf, size, axis=1).astype(np.float64)
    zbuf = np.full((size, size), -1e9)
    mask = np.zeros((size, size), dtype=bool)

    light = np.array([0.3, 0.5, 0.81])
    light /= np.linalg.norm(light)

    for v, f, uv, img in parts:
        x = (v[:, 0] - center[0]) * scale + size / 2
        y = size / 2 - (v[:, 1] - center[1]) * scale
        z = v[:, 2] - center[2]
        tri_n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        nlen = np.linalg.norm(tri_n, axis=1)
        nlen[nlen == 0] = 1
        tri_n = tri_n / nlen[:, None]
        ndl = tri_n @ light
        shade = np.where(ndl > 0.55, BANDS[2], np.where(ndl > 0.05, BANDS[1], BANDS[0]))
        # rim: faces nearly perpendicular to view get a cool edge glow
        rim = np.clip(1.0 - np.abs(tri_n[:, 2]), 0, 1) ** 3 * RIM
        for i in range(len(f)):
            a, b, c = f[i]
            xs = np.array([x[a], x[b], x[c]])
            ys = np.array([y[a], y[b], y[c]])
            x0, x1 = int(max(0, np.floor(xs.min()))), int(min(size - 1, np.ceil(xs.max())))
            y0, y1 = int(max(0, np.floor(ys.min()))), int(min(size - 1, np.ceil(ys.max())))
            if x1 < x0 or y1 < y0:
                continue
            px, py = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9:
                continue
            w0 = ((ys[1] - ys[2]) * (px - xs[2]) + (xs[2] - xs[1]) * (py - ys[2])) / den
            w1 = ((ys[2] - ys[0]) * (px - xs[2]) + (xs[0] - xs[2]) * (py - ys[2])) / den
            w2 = 1.0 - w0 - w1
            inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
            if not inside.any():
                continue
            zz = w0 * z[a] + w1 * z[b] + w2 * z[c]
            sub_z = zbuf[y0 : y1 + 1, x0 : x1 + 1]
            upd = inside & (zz > sub_z)
            if not upd.any():
                continue
            sub_z[upd] = zz[upd]
            mask[y0 : y1 + 1, x0 : x1 + 1][upd] = True
            if img is not None and uv is not None:
                u = w0 * uv[a, 0] + w1 * uv[b, 0] + w2 * uv[c, 0]
                vv = w0 * uv[a, 1] + w1 * uv[b, 1] + w2 * uv[c, 1]
                h, w = img.shape[:2]
                tx = np.clip((u * (w - 1)).astype(int), 0, w - 1)
                ty = np.clip(((1.0 - vv) * (h - 1)).astype(int), 0, h - 1)
                col = img[ty, tx] * shade[i]
                if rim[i] > 0.02:
                    col = col + rim[i] * np.array([0.35, 0.55, 0.9])
            else:
                col = np.full((py.shape[0], py.shape[1], 3), shade[i] * 0.8)
            sub_b = buf[y0 : y1 + 1, x0 : x1 + 1]
            sub_b[upd] = col[upd]

    # ink outline: darken covered pixels touching background
    pad = np.pad(mask, 1)
    edge = mask & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    buf[edge] = OUTLINE

    img = Image.fromarray((np.clip(buf, 0, 1) * 255).astype(np.uint8))
    img = img.resize((size, size), Image.LANCZOS) if img.size != (size, size) else img
    img.save(out_path)
    print("wrote", out_path)


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.0)
