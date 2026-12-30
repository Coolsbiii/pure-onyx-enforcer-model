#!/usr/bin/env python3
"""Assemble the FemCop OBJ parts (AssetStudio export) into textured .glb files.

Two builds: clothed (in-game default) and nude (Body + face/hair only, hid suit/jacket).
Texture atlas mapping from the game's own files:
  Police_Girl_d.png   — nude body/face atlas (skin, tits, pussy, face, hands)
  Police_Girl_d_0.png — hair
  Police_Girl_d_1.png — jacket, gloves, boots, belt
  Police_Girl_d_2.png — leotard suit, beret, visor
Env: MESH_DIR, TEX_DIR, OUT (clothed), OUT_NUDE (nude).
"""
import glob
import os
import re
import sys

import trimesh
from PIL import Image

MESH_DIR = os.environ.get("MESH_DIR", "out_mesh")
TEX_DIR = os.environ.get("TEX_DIR", "out_tex")
OUT = os.environ.get("OUT", "final/Female_Enforcer.glb")
OUT_NUDE = os.environ.get("OUT_NUDE", "final/Female_Enforcer_Nude.glb")

SKIN = re.compile(r"^(Body|Brows|Eyelashes|geoEye_[LR]|FaceDeco|Teeth_Lower|Teeth_Upper|Tongue|Barcode)$")
HAIR = re.compile(r"^Hair_")
SUIT = re.compile(r"^(Suit_|Beret|Visor)")
# Everything else that is allowed at all (jacket, gloves, boots, baton) uses d_1.
WANTED = re.compile(
    r"^Police_Girl_(Body|Suit_Bottom|Suit_Top|Suit_Shoulders|Jacket|Glove_[LR]|Hair_Base|Hair_Long|"
    r"Hair_Bangs|Hair_Tail|Beret|Visor|Visor_InnerRim|Boot_[LR]|Brows|Eyelashes|geoEye_[LR]|FaceDeco|"
    r"Teeth_Lower|Teeth_Upper|Tongue|Barcode|Baton1)$"
)
NUDE_PARTS = re.compile(
    r"^(Body|Brows|Eyelashes|geoEye_[LR]|FaceDeco|Teeth_Lower|Teeth_Upper|Tongue|Hair_Base|Hair_Long|"
    r"Hair_Bangs|Hair_Tail)$"
)


def find_texture(name):
    hits = [p for p in glob.glob(os.path.join(TEX_DIR, "**", name), recursive=True) if "/BAK/" not in p]
    return hits[0] if hits else None


def collect_parts():
    parts = {}
    for p in glob.glob(os.path.join(MESH_DIR, "**", "Police_Girl_*.obj"), recursive=True):
        base = re.sub(r" #\d+$", "", os.path.basename(p)[: -len(".obj")])
        if not WANTED.match(base):
            continue
        if base not in parts or len(p) < len(parts[base]):
            parts[base] = p
    return parts


def texture_for(short):
    if SKIN.match(short):
        return find_texture("Police_Girl_d.png")
    if HAIR.match(short):
        return find_texture("Police_Girl_d_0.png")
    if SUIT.match(short):
        return find_texture("Police_Girl_d_2.png")
    return find_texture("Police_Girl_d_1.png")


def build(parts, out_path, nude_only=False):
    scene = trimesh.Scene()
    images = {}
    for full, path in sorted(parts.items()):
        short = full.replace("Police_Girl_", "")
        if nude_only and not NUDE_PARTS.match(short):
            continue
        tex_path = texture_for(short)
        if tex_path is None:
            print("no texture for", full)
            continue
        if tex_path not in images:
            images[tex_path] = Image.open(tex_path).convert("RGB")
        try:
            m = trimesh.load(path, force="mesh", process=False)
        except Exception as e:  # noqa: BLE001
            print("skip", full, e)
            continue
        if m.vertices.shape[0] == 0:
            continue
        uv = getattr(m.visual, "uv", None)
        if uv is not None and len(uv) == len(m.vertices):
            m.visual = trimesh.visual.TextureVisuals(uv=uv, image=images[tex_path])
        else:
            m.visual = trimesh.visual.TextureVisuals(image=images[tex_path])
        scene.add_geometry(m, geom_name=full, node_name=full)
        print(f"{full} <- {os.path.basename(tex_path)} ({len(m.vertices)}v)")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    scene.export(out_path)
    print("wrote", out_path, os.path.getsize(out_path), "bytes")


def main() -> int:
    parts = collect_parts()
    if not parts:
        print("no femcop parts found", file=sys.stderr)
        return 1
    build(parts, OUT, nude_only=False)
    build(parts, OUT_NUDE, nude_only=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
