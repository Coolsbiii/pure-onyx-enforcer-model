#!/usr/bin/env python3
"""Software-render a GLB (textured) to PNG with numpy — no GL needed.

Usage: render_glb.py in.glb out.png [yaw_degrees]
Front view = yaw 0 (camera on +Z looking -Z), orthographic, simple lambert.
"""
import sys

import numpy as np
import trimesh
from PIL import Image


def rotation_y(deg: float) -> np.ndarray:
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def render(glb_path: str, out_path: str, yaw: float = 0.0, size: int = 1200) -> None:
    scene = trimesh.load(glb_path, force="scene")
    R = rotation_y(yaw)
    parts = []
    for name in scene.geometry:
        m = scene.geometry[name]
        v = np.asarray(m.vertices, dtype=np.float64) @ R.T
        f = np.asarray(m.faces)
        uv = None
        img = None
        vis = m.visual
        if hasattr(vis, "uv") and vis.uv is not None and len(vis.uv) == len(v):
            uv = np.asarray(vis.uv, dtype=np.float64)
        mat = getattr(vis, "material", None)
        tex = None
        if mat is not None:
            tex = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
        if tex is not None:
            img = np.asarray(tex.convert("RGB"), dtype=np.float64) / 255.0
        if uv is None and img is not None:
            uv = np.zeros((len(v), 2))
        parts.append((v, f, uv, img))

    allv = np.vstack([p[0] for p in parts])
    lo, hi = allv.min(axis=0), allv.max(axis=0)
    center = (lo + hi) / 2
    span = max((hi - lo)[0], (hi - lo)[1]) * 1.05
    scale = size / span

    buf = np.ones((size, size, 3), dtype=np.float64)
    zbuf = np.full((size, size), -1e9)
    light = np.array([0.25, 0.55, 0.8])
    light /= np.linalg.norm(light)

    def project(v):
        x = (v[:, 0] - center[0]) * scale + size / 2
        y = size / 2 - (v[:, 1] - center[1]) * scale
        z = v[:, 2] - center[2]
        return x, y, z

    for v, f, uv, img in parts:
        x, y, z = project(v)
        tri_n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        nlen = np.linalg.norm(tri_n, axis=1)
        nlen[nlen == 0] = 1
        tri_n = tri_n / nlen[:, None]
        shade = 0.45 + 0.55 * np.abs(tri_n @ light)
        for i in range(len(f)):
            a, b, c = f[i]
            xs = np.array([x[a], x[b], x[c]])
            ys = np.array([y[a], y[b], y[c]])
            if xs.max() < 0 or ys.max() < 0 or xs.min() >= size or ys.min() >= size:
                continue
            x0, x1 = int(max(0, np.floor(xs.min()))), int(min(size - 1, np.ceil(xs.max())))
            y0, y1 = int(max(0, np.floor(ys.min()))), int(min(size - 1, np.ceil(ys.max())))
            if x1 < x0 or y1 < y0:
                continue
            if x1 - x0 > size or y1 - y0 > size:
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
            if img is not None and uv is not None:
                u = w0 * uv[a, 0] + w1 * uv[b, 0] + w2 * uv[c, 0]
                vv = w0 * uv[a, 1] + w1 * uv[b, 1] + w2 * uv[c, 1]
                h, w = img.shape[:2]
                tx = np.clip((u * (w - 1)).astype(int), 0, w - 1)
                ty = np.clip(((1.0 - vv) * (h - 1)).astype(int), 0, h - 1)
                col = img[ty, tx] * shade[i]
            else:
                col = np.full((py.shape[0], py.shape[1], 3), shade[i] * 0.8)
            bsub = buf[y0 : y1 + 1, x0 : x1 + 1]
            bsub[upd] = col[upd]

    Image.fromarray((np.clip(buf, 0, 1) * 255).astype(np.uint8)).save(out_path)
    print("wrote", out_path)


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.0)
