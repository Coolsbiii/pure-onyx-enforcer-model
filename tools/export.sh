#!/usr/bin/env bash
# Build Female Enforcer .glb from the Pure Onyx v0.142.0 Unity build.
# Env: DATA = path to pure-onyx_Data, ASCLI = command for AssetStudioModCLI, FBX2GLTF = binary.
set -euo pipefail

mkdir -p out_tex out_fbx dist

# femcop container path: Assets/PureOnyx/Actors/Enemies/FemCop/... textures Police_Girl_*
$ASCLI "$DATA" -m splitObjects --filter-with-regex --filter-by-name '(?i)femcop|police_girl|policegirl' \
  --fbx-animation skip --fbx-dump-materials -o out_fbx 2>&1 | tail -15 || true

$ASCLI "$DATA" -t tex2d --filter-with-regex --filter-by-text '(?i)police_girl' -o out_tex 2>&1 | tail -8 || true

echo '=== models ==='; find out_fbx -type f | sort
echo '=== textures ==='; find out_tex -type f | sort

pip install --quiet pygltflib pillow

shopt -s nullglob
for f in $(find out_fbx -name '*.fbx'); do
  base=$(basename "${f%.fbx}" | tr ' ' '_')
  "$FBX2GLTF" -b -i "$f" -o "dist/$base.glb" 2>&1 | tail -3 || true
done

# Diffuse for the Enforcer body (Police_Girl_d_1.png); fallback to any Police_Girl diffuse.
TEX=$(find out_tex -iname 'Police_Girl_d_1.png' | head -1)
[ -z "$TEX" ] && TEX=$(find out_tex -iname 'Police_Girl*d*.png' | head -1)
echo "DIFFUSE=$TEX"

for g in dist/*.glb; do
  if [ -n "$TEX" ]; then
    python3 tools/embed_texture.py "$g" "$TEX" "${g%.glb}__tex.glb" || true
  fi
done
mkdir -p final
for g in dist/*__tex.glb; do cp "$g" "final/$(basename "$g" __tex.glb).glb"; done
ls -la final
