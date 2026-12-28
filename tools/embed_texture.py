#!/usr/bin/env python3
"""Embed a PNG texture as baseColorTexture into a .glb (pygltflib).

Usage: embed_texture.py in.glb texture.png out.glb [material-substring]
Also normalises nothing else: geometry/UVs come straight from AssetStudio's FBX -> FBX2glTF.
"""
import sys
import pygltflib


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    src, tex_path, dst = sys.argv[1], sys.argv[2], sys.argv[3]
    want = sys.argv[4].lower() if len(sys.argv) > 4 else ""
    gltf = pygltflib.GLTF2().load(src)
    blob = gltf.binary_blob() or b""
    tex = open(tex_path, "rb").read()
    # pad to 4 bytes before the image view
    pad = (-len(blob)) % 4
    blob += b"\x00" * pad
    offset = len(blob)
    blob += tex + b"\x00" * ((-len(tex)) % 4)
    view = pygltflib.BufferView(buffer=0, byteOffset=offset, byteLength=len(tex))
    gltf.bufferViews.append(view)
    gltf.buffers[0].byteLength = len(blob)
    img_idx = len(gltf.images)
    gltf.images.append(pygltflib.Image(bufferView=len(gltf.bufferViews) - 1, mimeType="image/png"))
    tex_idx = len(gltf.textures)
    gltf.textures.append(pygltflib.Texture(source=img_idx, sampler=0))
    if not gltf.samplers:
        gltf.samplers.append(pygltflib.Sampler(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497))
    for m in gltf.materials or []:
        if want and want not in (m.name or "").lower():
            continue
        if m.pbrMetallicRoughness is None:
            m.pbrMetallicRoughness = pygltflib.PbrMetallicRoughness()
        m.pbrMetallicRoughness.baseColorTexture = pygltflib.TextureInfo(index=tex_idx)
        m.pbrMetallicRoughness.baseColorFactor = [1.0, 1.0, 1.0, 1.0]
    gltf.set_binary_blob(blob)
    gltf.save(dst)
    print(f"wrote {dst}: {len(gltf.meshes)} meshes, {len(gltf.materials or [])} materials, {len(tex)}B texture")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
