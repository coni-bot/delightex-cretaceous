#!/usr/bin/env python3
"""jurassic-pass: retint + rescale CC0 dinosaur rigs for the Delightex Cretaceous kit.

Why this script exists
----------------------
The source models (Quaternius, CC0, via poly.pizza) are untextured flat-shaded
low-poly rigs with a handful of solid-colour materials each and metallic=0.4.
That reads as "plastic toy". A Jurassic-World reading comes mostly from

  * palette      -> muted olive/brown/slate with countershaded bellies
  * surface      -> metallic 0, roughness ~0.75 (skin, not chrome)
  * proportions  -> real-world scale (a 2 m raptor next to a 12 m rex)

This script does exactly those three things, non-destructively: sources stay in
models/dinosaurs/_source/, output goes to models/dinosaurs/.

It does NOT invent new geometry or textures - no script can turn a 1.2 k-tri
CC0 rig into an ILM asset.
"""
from __future__ import annotations

import base64
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "models", "dinosaurs", "_source")
DST = os.path.join(ROOT, "models", "dinosaurs")

# ---------------------------------------------------------------- palettes ---
# name -> (sRGB hex, role).  Roles: main, dorsal, belly, accent, horn, mouth.
# Colours picked from Jurassic World on-screen creature reads, not from the films'
# actual texture maps.
PALETTES = {
    "t_rex": {
        "LightGreen":  ("#5c5a3e", "main"),      # olive hide
        "LightYellow": ("#b6a884", "belly"),     # countershaded underside
        "Green":       ("#33321f", "dorsal"),    # dark dorsal banding
        "Black":       ("#efe7d2", "horn"),      # teeth / claws
        "Red":         ("#5e2b2b", "mouth"),     # gums, tongue
    },
    "velociraptor": {
        "LightBrown":  ("#5a6b78", "main"),      # Blue-style slate hide
        "Brown":       ("#2e3a45", "dorsal"),    # darker back stripe
        "Black":       ("#e8e2d0", "horn"),      # teeth / claws
    },
    "triceratops": {
        "LightBrown":  ("#5f5d46", "main"),
        "Purple":      ("#33342b", "dorsal"),
        "Brown":       ("#c9bd9b", "horn"),      # horn + beak keratin
    },
    "stegosaurus": {
        "LightBrown":  ("#6b5c46", "main"),
        "DarkBrown":   ("#3b3327", "dorsal"),
        "Brown":       ("#8a4a33", "accent"),    # rust-coloured plates
    },
    "apatosaurus": {
        "Material":    ("#6d7264", "main"),      # grey-green sauropod hide
        "Brown":       ("#41473b", "dorsal"),
    },
    "parasaurolophus": {
        "Green":       ("#616b4c", "main"),
        "LightGreen":  ("#9aa07a", "belly"),
        "LightYellow": ("#b3874a", "accent"),    # ochre crest
        "Red":         ("#e8e2d0", "horn"),
    },
    # generic fallback palette if a species has no explicit entry
    "_default": {},
}

# Real-world scale, metres.  length = longest horizontal extent after scaling.
# JW film animals are consistently oversized vs. the fossil record; these follow
# the film proportions so a scene "reads" like the movies.
TARGET_LEN_M = {
    "t_rex": 12.3,           # Rexy
    "velociraptor": 2.4,     # Blue & co. - film raptors are ~2 m, not 0.6 m
    "triceratops": 9.0,
    "stegosaurus": 9.0,
    "apatosaurus": 21.0,
    "parasaurolophus": 9.5,
}

METALLIC = 0.0
ROUGHNESS = 0.75


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linearrgba(hx: str) -> list[float]:
    hx = hx.lstrip("#")
    rgb = [int(hx[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [round(srgb_to_linear(c), 6) for c in rgb] + [1.0]


# ------------------------------------------------------------------ io ------
def read_glb(path: str):
    blob = open(path, "rb").read()
    magic, version, length = struct.unpack_from("<III", blob, 0)
    assert magic == 0x46546C67 and version == 2, f"{path}: not a glTF 2.0 binary"
    off, gltf, binc = 12, None, None
    while off < length:
        clen, ctype = struct.unpack_from("<II", blob, off)
        off += 8
        chunk = blob[off : off + clen]
        off += clen
        if ctype == 0x4E4F534A:
            gltf = json.loads(chunk.decode("utf-8"))
        elif ctype == 0x004E4942:
            binc = chunk
    assert gltf is not None
    return gltf, binc


def write_glb(path: str, gltf: dict, binc: bytes) -> None:
    js = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    binc_p = binc + b"\x00" * ((4 - len(binc) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(binc_p)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(binc_p), 0x004E4942))
        f.write(binc_p)


def write_gltf_embedded(path: str, gltf: dict, binc: bytes) -> None:
    """Self-contained .gltf (buffer as data URI) - fallback if Delightex's
    importer prefers the JSON flavour over .glb."""
    g = json.loads(json.dumps(gltf))
    uri = "data:application/octet-stream;base64," + base64.b64encode(binc).decode("ascii")
    g["buffers"] = [{"byteLength": len(binc), "uri": uri}]
    g["asset"].setdefault("extras", {})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(g, f, separators=(",", ":"))


# --------------------------------------------------------------- helpers ----
def world_bounds(path: str):
    """Accessor min/max are in bone-bind space (Blender's Z-up), so they lie about
    the animal's real footprint. Go through the node hierarchy instead."""
    import trimesh  # only used for bounds, the glb itself is rewritten by hand

    scene = trimesh.load(path, force="scene")
    lo, hi = scene.bounds
    return [float(v) for v in lo], [float(v) for v in hi]


def root_nodes(gltf: dict) -> list[int]:
    scene = gltf["scenes"][gltf.get("scene", 0)]
    return scene["nodes"]


def apply_scale(gltf: dict, factor: float) -> None:
    """Scale at the root node level so the rig's own transforms stay intact."""
    for idx in root_nodes(gltf):
        node = gltf["nodes"][idx]
        if "scale" in node:
            node["scale"] = [round(v * factor, 6) for v in node["scale"]]
        else:
            node["scale"] = [factor, factor, factor]


def retint(gltf: dict, palette: dict[str, tuple[str, str]]) -> list[str]:
    log = []
    # fall back: order materials by luminance, brightest = main
    unresolved = [m for m in gltf.get("materials", []) if m.get("name") not in palette]
    for mat in gltf.get("materials", []):
        name = mat.get("name", "")
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        pbr["metallicFactor"] = METALLIC
        pbr["roughnessFactor"] = ROUGHNESS
        if name in palette:
            hx, role = palette[name]
            pbr["baseColorFactor"] = hex_to_linearrgba(hx)
            log.append(f"{name or '<unnamed>'} -> {hx} ({role})")
        else:
            lum = sum(pbr.get("baseColorFactor", [0.5] * 4)[:3]) / 3
            pbr["baseColorFactor"] = hex_to_linearrgba("#6a6a5a" if lum > 0.05 else "#3a3a30")
            log.append(f"{name or '<unnamed>'} -> fallback {pbr['baseColorFactor'][:3]}")
    if unresolved:
        log.append(f"  note: no explicit colour for {[m.get('name') for m in unresolved]}")
    return log


def strip_preview_meta(gltf: dict) -> None:
    gltf.get("asset", {}).pop("extras", None)


def process(stem: str) -> dict:
    src = os.path.join(SRC, f"{stem}.glb")
    gltf, binc = read_glb(src)
    lo, hi = world_bounds(src)          # Y up, Z = body length
    size = [hi[i] - lo[i] for i in range(3)]
    target = TARGET_LEN_M[stem]
    factor = target / size[2]           # scale by body length, not bbox diagonal

    palette = PALETTES.get(stem) or PALETTES["_default"]
    log = retint(gltf, palette)
    apply_scale(gltf, factor)

    gltf.setdefault("asset", {})["generator"] = (
        "jurassic-pass (delightex-cretaceous-3d kit)"
    )
    gltf["asset"]["copyright"] = (
        "Source model Quaternius (CC0 1.0, poly.pizza) - retinted & rescaled"
    )
    strip_preview_meta(gltf)

    # give the scene a species-readable name
    for n in root_nodes(gltf):
        node = gltf["nodes"][n]
        if node.get("name", "").lower().startswith(("armature", "root", "")):
            node["name"] = stem

    out_glb = os.path.join(DST, f"{stem}.glb")
    write_glb(out_glb, gltf, binc)
    if "--gltf" in sys.argv:
        write_gltf_embedded(os.path.join(DST, f"{stem}.gltf"), gltf, binc)

    return {
        "species": stem,
        "size_m": [round(v * factor, 2) for v in size],
        "factor": round(factor, 4),
        "animations": len(gltf.get("animations", [])),
        "materials": len(gltf.get("materials", [])),
        "out_kb": round(os.path.getsize(out_glb) / 1024, 1),
        "log": log,
    }


def main() -> None:
    stems = sorted(TARGET_LEN_M)
    results = []
    for stem in stems:
        if not os.path.exists(os.path.join(SRC, f"{stem}.glb")):
            print(f"!! missing source {stem}.glb", file=sys.stderr)
            continue
        res = process(stem)
        results.append(res)
        print(f"{stem:16} -> {res['out_kb']:7.1f} KB  "
              f"{res['size_m'][0]}x{res['size_m'][1]}x{res['size_m'][2]} m  "
              f"anims={res['animations']} mats={res['materials']}")
        for line in res["log"]:
            print("   ", line)
    json.dump(results, open(os.path.join(ROOT, "docs", "dinosaur-pass.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
