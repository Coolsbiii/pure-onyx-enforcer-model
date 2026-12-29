#!/usr/bin/env python3
"""Assemble the FemCop OBJ parts (AssetStudio export) into one textured .glb.

Env used: MESH_DIR (root of exported femcop objs), TEX_DIR (exported textures), OUT (glb path).
Parts taken: body + outfit + hair + face bits, no liquid overlays, no torn/alt variants.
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

# Base part names to include (everything else in the FemCop folder is FX/liquid/alt outfit).
WANTED = re.compile(
    r"^Police_Girl_(Body|Suit_Bottom|Suit_Top|Suit_Shoulders|Jacket|Glove_[LR]|Hair_Base|Hair_Long|"
    r"Hair_Bangs|Hair_Tail|Beret|Visor|Visor_InnerRim|Boot_[LR]|Brows|Eyelashes|geoEye_[LR]|FaceDeco|"
    r"Teeth_Lower|Teeth_Upper|Tongue|Barcode|Baton1)$"
)
SKIN_PARTS = re.compile(r"^(Body|Brows|Eyelashes|geoEye_[LR]|FaceDeco|Teeth_Lower|Teeth_Upper|Tongue)$")


def find_texture(*names):
    for n in names:
        hits = [p for p in glob.glob(os.path.join(TEX_DIR, "**", n), recursive=True) if "/BAK/" not in p]
        if hits:
            return hits[0]
    return None


def collect_parts():
    parts = {}
    for p in glob.glob(os.path.join(MESH_DIR, "**", "Police_Girl_*.obj"), recursive=True):
        base = os.path.basename(p)[: -len(".obj")]
        base = re.sub(r" #\d+$", "", base)
        if not WANTED.match(base):
            continue
        # Prefer the shorter path (canonical root copy over Addressables/Prefabs copies).
        if base not in parts or len(p) < len(parts[base]):
            parts[base] = p
    return parts


def main() -> int:
    parts = collect_parts()
    print("parts:", sorted(parts))
    if not parts:
        print("no femcop parts found", file=sys.stderr)
        return 1

    skin_tex = find_texture("Police_Girl_d_1.png")
    suit_tex = find_texture("Police_Girl_d_2.png", "Police_Girl_d_1.png")
    print("skin tex:", skin_tex, "| suit tex:", suit_tex)
    if not skin_tex:
        print("no diffuse texture", file=sys.stderr)
        return 1
    img_skin = Image.open(skin_tex).convert("RGB")
    img_suit = Image.open(suit_tex).convert("RGB") if suit_tex else img_skin

    scene = trimesh.Scene()
    for name, path in sorted(parts.items()):
        try:
            m = trimesh.load(path, force="mesh", process=False)
        except Exception as e:  # noqa: BLE001
            print("skip", name, e)
            continue
        if m.vertices.shape[0] == 0:
            print("empty", name)
            continue
        uv = None
        if hasattr(m.visual, "uv"):
            uv = m.visual.uv
        img = img_skin if SKIN_PARTS.match(name) else img_suit
        if uv is not None and len(uv) == len(m.vertices):
            m.visual = trimesh.visual.TextureVisuals(uv=uv, image=img)
        else:
            m.visual = trimesh.visual.TextureVisuals(image=img)
        scene.add_geometry(m, geom_name=name, node_name=name)
        print(f"{name}: {len(m.vertices)}v {len(m.faces)}f uv={'yes' if uv is not None else 'no'}")

    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    scene.export(OUT)
    print("wrote", OUT, os.path.getsize(OUT), "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
