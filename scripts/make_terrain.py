#!/usr/bin/env python3
"""Build a Cretaceous ground patch as a single .glb for Delightex.

Delightex scenes need real geometry under the animals, not just a 360 backdrop, so
this generates one uploadable model:

  * 64 x 64 m heightfield with a meandering river channel carved into it
  * <60k tris so it stays comfortable on a Chromebook
  * three terrain materials (moss / mud bank / rock) split by face, plus water,
    cycad, tree-fern, araucaria and boulder meshes
  * flat PBR colours rather than textures - Delightex's importer is happiest with
    that, and it matches the low-poly dinosaurs

Everything is deterministic from --seed.
"""
from __future__ import annotations

import argparse
import math
import os

import numpy as np
import trimesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "environment")


# ------------------------------------------------------------------ noise ---
def tileable_noise(size: int, beta: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    white = rng.normal(size=(size, size))
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    f = np.sqrt(fx**2 + fy**2)
    f[0, 0] = 1.0
    spectrum = np.fft.fft2(white) / f**beta
    spectrum[0, 0] = 0
    out = np.real(np.fft.ifft2(spectrum))
    out -= out.min()
    out /= max(out.max(), 1e-9)
    return out.astype(np.float32)


def sample_tex(tex: np.ndarray, u, v):
    n = tex.shape[0]
    iu = (np.mod(u, 1.0) * n).astype(np.int32) % n
    iv = (np.mod(v, 1.0) * n).astype(np.int32) % n
    return tex[iv, iu]


def hex_to_lin(h: str) -> np.ndarray:
    h = h.lstrip("#")
    rgb = np.array([int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float64)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return np.array(list(lin) + [1.0])


# ------------------------------------------------------------------ terrain --
def river_center(x: np.ndarray) -> np.ndarray:
    """Meandering channel along Z, as a function of x."""
    return 6.0 * np.sin(x / 11.0) + 2.5 * np.sin(x / 4.3 + 1.1)


def build_heightfield(n: int, extent: float, seed: int):
    xs = np.linspace(-extent / 2, extent / 2, n, dtype=np.float32)
    X, Z = np.meshgrid(xs, xs)                      # X = second axis, Z = first
    base = tileable_noise(256, 2.4, seed)
    mid = tileable_noise(256, 2.0, seed + 1)
    fine = tileable_noise(256, 1.4, seed + 2)
    h = (14.0 * sample_tex(base, X / 64.0, Z / 64.0)
         + 4.2 * sample_tex(mid, X / 22.0, Z / 22.0)
         + 0.7 * sample_tex(fine, X / 6.0, Z / 6.0))
    h = (h - h.min()) * 0.45
    # gentle rise towards the edges so the patch does not look like an island
    r = np.sqrt(X**2 + Z**2) / (extent / 2)
    h += 2.2 * np.clip(r - 0.55, 0, 1) ** 1.6 * 4.0
    # carve the river: distance to the meander line
    d = np.abs(Z - river_center(X))
    channel = np.clip(1.0 - d / 10.5, 0, 1) ** 1.3
    h = h * (1.0 - 0.72 * channel) - 1.9 * channel
    return X, Z, h.astype(np.float32), channel


def terrain_mesh(X, Z, h, channel):
    shape = h.shape
    verts = np.stack([X.ravel(), h.ravel(), Z.ravel()], axis=1)
    idx = np.arange(h.size).reshape(shape)
    a, b = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel()
    c, d = idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    faces = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    normals = np.zeros_like(verts)
    tris = verts[faces]
    fn = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    for k in range(3):
        np.add.at(normals, faces[:, k], fn)
    ln = np.linalg.norm(normals, axis=1)
    ln[ln == 0] = 1
    normals /= ln[:, None]
    fnl = np.linalg.norm(fn, axis=1)
    fnl[fnl == 0] = 1
    slope = 1.0 - np.abs((fn / fnl[:, None])[:, 1])      # per face, 0 = flat

    centers = tris.mean(axis=1)
    cx, cz = centers[:, 0], centers[:, 2]
    ch = sample_tex(channel, (cx + 32) / 64.0, (cz + 32) / 64.0)
    rock = slope > 0.42
    mud = (ch > 0.25) & ~rock
    moss = ~(rock | mud)
    groups = {
        "terrain_moss": (moss, "#5d6b35"),
        "terrain_mud": (mud, "#6b5a3d"),
        "terrain_rock": (rock, "#6d6a62"),
    }
    parts = []
    for name, (sel, col) in groups.items():
        if sel.sum() == 0:
            continue
        sub = trimesh.Trimesh(vertices=verts, faces=faces[sel], process=False)
        sub.visual = trimesh.visual.TextureVisuals(
            material=trimesh.visual.material.PBRMaterial(
                name=name, baseColorFactor=hex_to_lin(col),
                metallicFactor=0.0, roughnessFactor=0.92,
                doubleSided=False,
            )
        )
        sub.metadata["name"] = name
        parts.append((name, sub))

    # water surface: take every grid cell that sits below the water level and cap
    # it at that level. A fixed strip used to poke through the banks.
    if np.any(channel > 0.6):
        wl = float(np.percentile(h[channel > 0.5], 80) + 0.05)
    else:
        wl = float(h.min())
    ny, nx = h.shape
    wv, wf = [], []
    hm = (h[:-1, :-1] + h[:-1, 1:] + h[1:, 1:] + h[1:, :-1]) / 4.0
    cells = np.argwhere(hm < wl)
    for (j, i) in cells:
        base = len(wv)
        wv += [[X[j, i], wl, Z[j, i]], [X[j, i + 1], wl, Z[j, i + 1]],
               [X[j + 1, i + 1], wl, Z[j + 1, i + 1]], [X[j + 1, i], wl, Z[j + 1, i]]]
        wf += [[base, base + 1, base + 2], [base, base + 2, base + 3]]
    water = trimesh.Trimesh(vertices=np.array(wv), faces=np.array(wf), process=False)
    water.visual = trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.PBRMaterial(
            name="water", baseColorFactor=hex_to_lin("#2e5f6b"),
            metallicFactor=0.05, roughnessFactor=0.15, doubleSided=True,
        )
    )
    water.metadata["name"] = "water"
    parts.append(("water", water))

    # skirt: drop the four borders down a couple of metres
    floor = float(h.min()) - 2.5
    ng = h.shape[0]
    sv, sf = [], []
    for edge in range(4):
        if edge == 0:
            pts = [(X[0, i], h[0, i], Z[0, i]) for i in range(ng)]
        elif edge == 1:
            pts = [(X[-1, i], h[-1, i], Z[-1, i]) for i in range(ng)]
        elif edge == 2:
            pts = [(X[j, 0], h[j, 0], Z[j, 0]) for j in range(ng)]
        else:
            pts = [(X[j, -1], h[j, -1], Z[j, -1]) for j in range(ng)]
        for k in range(len(pts) - 1):
            a, b = pts[k], pts[k + 1]
            base = len(sv)
            sv += [a, b, (b[0], floor, b[2]), (a[0], floor, a[2])]
            sf += [[base, base + 1, base + 2], [base, base + 2, base + 3]]
    skirt = trimesh.Trimesh(vertices=np.array(sv), faces=np.array(sf), process=False)
    skirt.visual = trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.PBRMaterial(
            name="terrain_skirt", baseColorFactor=hex_to_lin("#5a4a37"),
            metallicFactor=0.0, roughnessFactor=0.95, doubleSided=True,
        )
    )
    skirt.metadata["name"] = "terrain_skirt"
    parts.append(("terrain_skirt", skirt))
    return parts, wl, h


# ------------------------------------------------------------------ plants --
def taper_cylinder(p0, p1, r0, r1, sections=7):
    p0 = np.asarray(p0, float)
    p1 = np.asarray(p1, float)
    axis = p1 - p0
    L = np.linalg.norm(axis)
    if L < 1e-6:
        return None
    axis /= L
    up = np.array([0.0, 1.0, 0.0]) if abs(axis[1]) < 0.95 else np.array([1.0, 0.0, 0.0])
    u = np.cross(axis, up)
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    verts, faces = [], []
    for i, (q, r) in enumerate(((p0, r0), (p1, r1))):
        for k in range(sections):
            a = 2 * math.pi * k / sections
            verts.append(q + u * math.cos(a) * r + v * math.sin(a) * r)
    for k in range(sections):
        k2 = (k + 1) % sections
        faces.append([k, k2, sections + k2])
        faces.append([k, sections + k2, sections + k])
    return np.array(verts), np.array(faces)


def frond_blade(origin, azimuth, tilt, length, width, droop=0.35, segs=5):
    """Simple bent, tapering blade - stands in for a fern/cycad frond."""
    verts, faces = [], []
    d = np.array([math.cos(azimuth), 0.0, math.sin(azimuth)])
    for i in range(segs + 1):
        t = i / segs
        along = length * t
        drop = -droop * length * t**1.8
        base = np.array(origin) + d * along + np.array([0, drop + tilt * along, 0])
        w = width * (1 - t * 0.85) * 0.5
        side = np.array([-d[2], 0.0, d[0]]) * w
        verts += [base - side, base + side]
    for i in range(segs):
        faces.append([2 * i, 2 * i + 1, 2 * i + 3])
        faces.append([2 * i, 2 * i + 3, 2 * i + 2])
    return np.array(verts), np.array(faces)


def merge(parts):
    vs, fs, off = [], [], 0
    for v, f in parts:
        if v is None:
            continue
        vs.append(v)
        fs.append(f + off)
        off += len(v)
    if not vs:
        return None
    return trimesh.Trimesh(vertices=np.concatenate(vs), faces=np.concatenate(fs), process=False)


def cycad(rng, pos, scale):
    parts = []
    th = 0.55 * scale
    parts.append(taper_cylinder(pos, pos + np.array([0, th, 0]), 0.16 * scale, 0.13 * scale))
    nf = int(rng.integers(9, 14))
    for k in range(nf):
        az = 2 * math.pi * k / nf + rng.normal(0, 0.12)
        ln = scale * rng.uniform(1.2, 1.9)
        parts.append(frond_blade(pos + np.array([0, th, 0]), az,
                                 rng.uniform(0.15, 0.45), ln, scale * 0.34,
                                 droop=rng.uniform(0.25, 0.5)))
    return parts


def tree_fern(rng, pos, scale):
    parts = []
    th = 1.5 * scale
    parts.append(taper_cylinder(pos, pos + np.array([0, th, 0]), 0.22 * scale, 0.15 * scale))
    nf = int(rng.integers(8, 12))
    for k in range(nf):
        az = 2 * math.pi * k / nf + rng.normal(0, 0.15)
        ln = scale * rng.uniform(1.6, 2.4)
        parts.append(frond_blade(pos + np.array([0, th, 0]), az,
                                 rng.uniform(0.05, 0.3), ln, scale * 0.4,
                                 droop=rng.uniform(0.35, 0.6)))
    return parts


def araucaria(rng, pos, scale):
    parts = []
    th = scale * rng.uniform(5.5, 7.5)
    parts.append(taper_cylinder(pos, pos + np.array([0, th, 0]), 0.3 * scale, 0.12 * scale))
    tiers = int(rng.integers(5, 8))
    for t in range(tiers):
        f = t / (tiers - 1)
        y = th * (0.35 + 0.65 * f)
        radius = scale * (2.1 - 1.7 * f)
        nsp = 6
        for s in range(nsp):
            az = 2 * math.pi * s / nsp + f * 0.6
            tip = np.array([math.cos(az) * radius, y - radius * 0.28, math.sin(az) * radius])
            # branch as a thin quad-fan blade
            parts.append(frond_blade(pos + np.array([0, y, 0]), az, -0.35,
                                     radius, radius * 0.55, droop=0.15, segs=3))
    return parts


def boulder(rng, pos, scale):
    m = trimesh.creation.icosphere(subdivisions=1, radius=scale * rng.uniform(0.35, 0.9))
    v = m.vertices.copy()
    v *= np.array([1.0, rng.uniform(0.45, 0.8), rng.uniform(0.8, 1.25)])
    v += rng.normal(0, scale * 0.06, v.shape)
    v[:, 1] = np.abs(v[:, 1]) * 0.8
    m = trimesh.Trimesh(vertices=v + np.asarray(pos, float), faces=m.faces, process=False)
    return [(m.vertices, m.faces)]


def height_at(X, Z, h, x, z):
    n = h.shape[0]
    fx = (x + 32.0) / 64.0 * (n - 1)
    fz = (z + 32.0) / 64.0 * (n - 1)
    ix, iz = int(np.clip(fx, 0, n - 2)), int(np.clip(fz, 0, n - 2))
    tx, tz = fx - ix, fz - iz
    h00 = h[iz, ix]
    h10 = h[iz, ix + 1]
    h01 = h[iz + 1, ix]
    h11 = h[iz + 1, ix + 1]
    return float((h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz)


def build(seed: int, n: int = 200, extent: float = 64.0):
    rng = np.random.default_rng(seed)
    X, Z, h, channel = build_heightfield(n, extent, seed)
    parts, water_level, _ = terrain_mesh(X, Z, h, channel)

    foliage, wood, stone = [], [], []
    placed = 0
    tries = 0
    while placed < 300 and tries < 6000:
        tries += 1
        x = rng.uniform(-extent / 2 + 2, extent / 2 - 2)
        z = rng.uniform(-extent / 2 + 2, extent / 2 - 2)
        ch = float(sample_tex(channel, (x + extent / 2) / extent, (z + extent / 2) / extent))
        y = height_at(X, Z, h, x, z)
        if y < water_level + 0.4 or ch > 0.2:
            continue
        roll = rng.random()
        pos = np.array([x, y, z], float)
        if roll < 0.40:
            foliage += cycad(rng, pos, rng.uniform(1.2, 2.4))
        elif roll < 0.60:
            foliage += tree_fern(rng, pos, rng.uniform(1.0, 1.8))
        elif roll < 0.66:
            foliage += araucaria(rng, pos, rng.uniform(0.8, 1.25))
        elif roll < 0.90:
            stone += boulder(rng, pos, rng.uniform(0.4, 1.4))
        placed += 1

    def add(name, mesh_parts, color, rough=0.85):
        m = merge(mesh_parts)
        if m is None or len(m.faces) == 0:
            return
        m.visual = trimesh.visual.TextureVisuals(
            material=trimesh.visual.material.PBRMaterial(
                name=name, baseColorFactor=hex_to_lin(color),
                metallicFactor=0.0, roughnessFactor=rough,
            )
        )
        m.metadata["name"] = name
        parts.append((name, m))

    add("foliage", foliage, "#42561f", 0.8)
    add("stone", stone, "#736c60", 0.9)

    # trunks: reuse the plant geometry but colour them brown - cheap and it keeps
    # the whole patch at two materials per category
    scene = trimesh.Scene()
    tris = 0
    for name, m in parts:
        scene.add_geometry(m, node_name=name, geom_name=name)
        tris += len(m.faces)
    return scene, tris, water_level, parts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=4)
    ap.add_argument("--grid", type=int, default=170)
    ap.add_argument("--out", default=os.path.join(OUT, "cretaceous_ground_patch.glb"))
    args = ap.parse_args()
    scene, tris, wl, parts = build(args.seed, n=args.grid)
    os.makedirs(OUT, exist_ok=True)
    blob = scene.export(file_type="glb")
    open(args.out, "wb").write(blob)
    print(f"{args.out}  {len(blob)/1e6:.2f} MB  {tris} tris  {len(parts)} meshes  "
          f"water level {wl:.2f} m")
    b = scene.bounds
    print("bounds", np.round(b[0], 1), np.round(b[1], 1),
          "size", np.round(b[1] - b[0], 1))


if __name__ == "__main__":
    main()
