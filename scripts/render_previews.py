#!/usr/bin/env python3
"""CPU-only preview renderer (no GL, no pyrender) + contact sheets.

Used to eyeball the dinosaur pass and the terrain patch on a headless ARM box.
Flat Lambert shading, painter's algorithm, orthographic 3/4 view.
"""
from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from matplotlib.collections import PolyCollection

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIGHT = np.array([0.45, 0.8, 0.35])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def linear_to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def material_colors(scene: trimesh.Scene):
    """[(geometry_name, srgb rgb, transform)] with node transforms applied."""
    out = []
    for name, geom in scene.geometry.items():
        try:
            T, _ = scene.graph.get(frame_to=name)
        except Exception:
            T = np.eye(4)
        col = [0.6, 0.6, 0.55]
        mat = getattr(geom.visual, "material", None)
        if mat is not None and getattr(mat, "baseColorFactor", None) is not None:
            bcf = np.asarray(mat.baseColorFactor, dtype=float)[:3]
            if bcf.max() > 1.5:      # sRGB 0-255 rounded in some exporters
                bcf = bcf / 255.0
            col = linear_to_srgb(bcf)
            if col.max() > 0.98 and col.min() > 0.95:   # all-white placeholder
                col = np.array([0.6, 0.6, 0.55])
        out.append((name, np.asarray(col, dtype=float), T))
    return out


def project(tris: np.ndarray, azimuth_deg: float, elev_deg: float = 12.0):
    """Rotate about Y (yaw), tilt slightly, then drop the X axis."""
    a = np.radians(azimuth_deg)
    e = np.radians(elev_deg)
    yaw = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    pitch = np.array([[1, 0, 0], [0, np.cos(e), -np.sin(e)], [0, np.sin(e), np.cos(e)]])
    R = pitch @ yaw
    t = tris @ R.T
    return t[..., [2, 1, 0]]      # screen x = -Z-ish, screen y = up


def render(ax, scene: trimesh.Scene, azimuth=28.0, elev=12.0, shade=0.55, lw=0.0):
    tris_all, cols_all = [], []
    for name, col, T in material_colors(scene):
        geom = scene.geometry[name]
        tris = geom.triangles @ T[:3, :3].T + T[:3, 3]
        if len(tris) == 0:
            continue
        p = project(tris, azimuth, elev)
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        nl = np.linalg.norm(n, axis=1)
        nl[nl == 0] = 1
        n = n / nl[:, None]
        lam = np.clip(np.abs(n @ LIGHT), 0, 1)
        colr = np.clip(col[None, :] * (shade + (1 - shade) * lam[:, None]), 0, 1)
        tris_all.append(p)
        cols_all.append(np.column_stack([colr, np.ones(len(colr))]))
    if not tris_all:
        return
    P = np.concatenate(tris_all)
    C = np.concatenate(cols_all)
    t_xy = P[..., :2]
    order = np.argsort(P[..., 2].mean(axis=1))
    coll = PolyCollection(t_xy[order], facecolors=C[order], edgecolors="none", linewidths=lw)
    ax.add_collection(coll)
    lo = np.nanmin(t_xy.reshape(-1, 2), axis=0)
    hi = np.nanmax(t_xy.reshape(-1, 2), axis=0)
    pad = max(hi - lo) * 0.04
    ax.set_xlim(hi[0] + pad, lo[0] - pad)     # face the animal the same way
    ax.set_ylim(lo[1] - pad, hi[1] + pad)
    ax.set_aspect("equal")
    ax.axis("off")


def dino_sheet(out_png: str, path_dir: str):
    files = sorted(f for f in os.listdir(path_dir) if f.endswith(".glb"))
    fig, axes = plt.subplots(len(files), 2, figsize=(13, 3.1 * len(files)), facecolor="#f4f1e8")
    labels = []
    for row, f in enumerate(files):
        scene = trimesh.load(os.path.join(path_dir, f), force="scene")
        b = scene.bounds
        L, H = b[1][2] - b[0][2], b[1][1] - b[0][1]
        for col, azim in enumerate((24, 96)):
            ax = axes[row][col]
            ax.set_facecolor("#e9e5d8")
            render(ax, scene, azimuth=azim)
            if col == 0:
                ax.set_ylabel("")
            ax.set_title(f"{f.replace('.glb','')}  -  {L:.1f} m long, {H:.1f} m tall",
                         fontsize=9, loc="left")
        labels.append(f)
    fig.suptitle("Cretaceous kit - dinosaur pass (Quaternius CC0 rigs, retinted & rescaled)",
                 fontsize=12, x=0.012, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(out_png, dpi=110)
    plt.close(fig)
    return out_png


def single(out_png: str, glb: str, azimuth=30.0, title=None, figsize=(11, 7)):
    scene = trimesh.load(glb, force="scene")
    fig, ax = plt.subplots(figsize=figsize, facecolor="#f4f1e8")
    ax.set_facecolor("#e9e5d8")
    render(ax, scene, azimuth=azimuth)
    if title:
        ax.set_title(title, fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(out_png, dpi=110)
    plt.close(fig)
    return out_png


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "previews"), exist_ok=True)
    p = dino_sheet(os.path.join(ROOT, "previews", "dinosaurs.png"),
                   os.path.join(ROOT, "models", "dinosaurs"))
    print("wrote", p)
