#!/usr/bin/env python3
"""Procedural equirectangular (2:1) Cretaceous backgrounds for Delightex.

No game engine, no downloaded textures: the whole panorama is synthesised at
4096x2048, which is the format Delightex Edu wants for a 360 degree scene
background (Upload -> 360 image -> Environment).

Geometry model
--------------
Camera sits 1.7 m above a flat plain.  Every pixel below the horizon is a
ray/plane intersection, so the ground converges correctly all the way to the
horizon.  Every plant is a vertical billboard placed at a real world position and
projected through the same azimuth/elevation mapping the equirect image uses, with
a contact shadow cast on the ground beneath it.  That is what keeps the result
usable as an actual 360 environment instead of a painted backdrop.

Presets: dawn valley (volcano + mist), swamp at dusk (water + tree ferns),
volcanic ash (ominous, low sun through ash).
"""
from __future__ import annotations

import argparse
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "backgrounds")
W, H = 4096, 2048
CAM_Y = 1.7


# ------------------------------------------------------------------ noise ---
def tileable_noise(size: int, beta: float, seed: int) -> np.ndarray:
    """1/f^beta fractal noise that wraps in both axes (FFT filtering)."""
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


def sample_tex(tex: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Nearest-sample a tileable texture with wraparound; u/v in texture periods."""
    n = tex.shape[0]
    iu = (np.mod(u, 1.0) * n).astype(np.int32) % n
    iv = (np.mod(v, 1.0) * n).astype(np.int32) % n
    return tex[iv, iu]


def mix(a, b, t):
    """Blend a->b. t may be scalar, (.., 1) or (.., 3)."""
    t = np.asarray(t, dtype=np.float32)
    if t.ndim >= 1 and t.shape[-1] not in (1, 3):
        t = t[..., None]
    return a * (1 - t) + b * t


def hexc(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


# ---------------------------------------------------------------- sprites ---
def fern_sprite(seed: int, h: int, hue: str, bushiness: float = 1.0,
                trunk: bool = False) -> Image.Image:
    """Tree fern / cycad rosette: arching fronds with pinnate leaflets."""
    rng = np.random.default_rng(seed)
    S = h
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = np.array([int(hue[i : i + 2], 16) for i in (1, 3, 5)], dtype=float)
    nb = max(5, int(rng.integers(8, 14) * bushiness))
    for b in range(nb):
        spread = 165 / nb
        ang = math.radians(-90 + (b - (nb - 1) / 2) * spread + rng.normal(0, 5))
        length = S * (0.34 + 0.30 * rng.random())
        x0, y0 = S / 2, S * 0.98
        steps = 26
        shade = 0.45 + 0.55 * rng.random()
        col = tuple(int(c * shade) for c in base) + (255,)
        curl = rng.uniform(0.15, 0.5) * (1 if ang < 0 else -1)
        for i in range(steps):
            t0, t1 = i / steps, (i + 1) / steps
            a = ang + curl * t1**2
            r0, r1 = length * t0, length * t1
            px0 = x0 + r0 * math.cos(ang + curl * t0**2)
            py0 = y0 + r0 * math.sin(ang + curl * t0**2)
            px1 = x0 + r1 * math.cos(a)
            py1 = y0 + r1 * math.sin(a)
            wid = max(1.0, S * 0.014 * (1 - t1 * 0.75))
            d.line([(px0, py0), (px1, py1)], fill=col, width=int(round(wid)))
            if i > 1:
                leaf = S * (0.12 * (1 - t1) + 0.02)
                for s in (-1, 1):
                    la = a + s * math.radians(64)
                    d.line([(px1, py1),
                            (px1 + leaf * math.cos(la), py1 + leaf * math.sin(la))],
                           fill=col, width=max(1, int(round(wid * 0.85))))
    # tapered, slightly irregular trunk - only tree ferns/cycads have one; ground
    # ferns with a visible stem read as brown blocks in the near field
    if not trunk:
        return img.filter(ImageFilter.GaussianBlur(0.55))
    base_w = S * (0.013 + 0.008 * rng.random())
    top_w = base_w * 0.55
    y_top = S * (0.86 + 0.06 * rng.random())
    left, right = [], []
    n = 9
    for i in range(n):
        f = i / (n - 1)
        y = S - (S - y_top) * f
        w = base_w * (1 - f) + top_w * f
        jl = rng.normal(0, S * 0.003)
        jr = rng.normal(0, S * 0.003)
        left.append((S / 2 - w + jl, y))
        right.append((S / 2 + w + jr, y))
    trunk = left + right[::-1]
    d.polygon(trunk, fill=(40, 36, 26, 255))
    return img.filter(ImageFilter.GaussianBlur(0.55))


def araucaria_sprite(seed: int, h: int, hue: str, tight: float = 1.0) -> Image.Image:
    """Tall conifer with tiered spiky whorls - the classic Cretaceous tree."""
    rng = np.random.default_rng(seed)
    S = h
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = np.array([int(hue[i : i + 2], 16) for i in (1, 3, 5)], dtype=float)
    trunk_w = S * 0.019
    top = S * (0.02 + rng.random() * 0.06)
    d.polygon([(S / 2 - trunk_w, S), (S / 2 + trunk_w, S),
               (S / 2 + trunk_w * 0.5, top), (S / 2 - trunk_w * 0.5, top)],
              fill=(50, 40, 28, 255))
    tiers = int(rng.integers(10, 17))
    for t in range(tiers):
        f = t / (tiers - 1)
        y = top + (S * 0.94 - top) * f**0.9
        reach = S * 0.48 * ((1 - f) ** 1.25 * tight) + S * 0.025
        shade = 0.4 + 0.6 * (1 - f) * (0.55 + 0.45 * rng.random())
        col = tuple(int(c * shade) for c in base) + (255,)
        spikes = int(8 + 10 * (1 - f))
        for s in range(spikes):
            a = math.radians(rng.uniform(-95, 95))
            if s % 2:
                a = math.radians(180 - rng.uniform(-95, 95))
            ln = reach * (0.5 + 0.5 * rng.random())
            d.line([(S / 2, y),
                    (S / 2 + ln * math.sin(a), y - ln * 0.3 * rng.random())],
                   fill=col, width=max(1, int(S * 0.005)))
    return img.filter(ImageFilter.GaussianBlur(0.6))


def broadleaf_sprite(seed: int, h: int, hue: str) -> Image.Image:
    """Round-crowned broadleaf (ginkgo/fig-like) - Cretaceous angiosperm-ish filler."""
    rng = np.random.default_rng(seed)
    S = h
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = np.array([int(hue[i : i + 2], 16) for i in (1, 3, 5)], dtype=float)
    trunk_w = S * 0.026
    crown_base = S * rng.uniform(0.3, 0.5)
    d.polygon([(S / 2 - trunk_w, S), (S / 2 + trunk_w, S),
               (S / 2 + trunk_w * 0.5, crown_base), (S / 2 - trunk_w * 0.5, crown_base)],
              fill=(52, 42, 30, 255))
    for _ in range(int(rng.integers(3, 6))):
        bx = S / 2 + rng.normal(0, S * 0.05)
        by = crown_base - S * rng.uniform(0.0, 0.14)
        tipx = bx + rng.normal(0, S * 0.16)
        d.line([(S / 2, crown_base), (tipx, by)], fill=(52, 42, 30, 255),
               width=max(2, int(S * 0.012)))
    nblob = int(rng.integers(9, 16))
    for _ in range(nblob):
        cx = S / 2 + rng.normal(0, S * 0.14)
        cy = crown_base * rng.uniform(0.35, 1.0)
        r = S * rng.uniform(0.07, 0.17)
        shade = 0.45 + 0.6 * rng.random()
        col = tuple(int(min(255, c * shade)) for c in base) + (255,)
        pts = []
        for i in range(12):
            a = 2 * math.pi * i / 12
            j = 0.7 + 0.55 * rng.random()
            pts.append((cx + r * j * math.cos(a), cy + r * 0.85 * j * math.sin(a)))
        d.polygon(pts, fill=col)
    return img.filter(ImageFilter.GaussianBlur(0.8))


def grass_tuft(seed: int, h: int = 256, hue: str = "#4a5228") -> Image.Image:
    rng = np.random.default_rng(seed)
    S = h
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = np.array([int(hue[i : i + 2], 16) for i in (1, 3, 5)], dtype=float)
    for _ in range(int(rng.integers(10, 22))):
        x = S / 2 + rng.normal(0, S * 0.12)
        ln = S * rng.uniform(0.25, 0.9)
        bend = rng.normal(0, S * 0.16)
        shade = 0.5 + 0.5 * rng.random()
        col = tuple(int(c * shade) for c in base) + (255,)
        d.line([(x, S), (x + bend, S - ln)], fill=col, width=max(1, int(S * 0.012)))
    return img.filter(ImageFilter.GaussianBlur(0.4))


def rock_sprite(seed: int, h: int = 256, hue: str = "#6b6154") -> Image.Image:
    """Low, chunky boulder - reads as ground debris under the ferns."""
    rng = np.random.default_rng(seed)
    S = h
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = np.array([int(hue[i : i + 2], 16) for i in (1, 3, 5)], dtype=float)
    nb = int(rng.integers(3, 6))
    for k in range(nb):
        cx = S * (0.3 + 0.4 * rng.random())
        cy = S * (0.55 + 0.35 * rng.random())
        rx = S * (0.12 + 0.2 * rng.random())
        ry = rx * (0.45 + 0.3 * rng.random())
        pts = []
        for i in range(11):
            a = 2 * math.pi * i / 11
            j = 0.72 + 0.5 * rng.random()
            pts.append((cx + rx * j * math.cos(a), cy + ry * j * math.sin(a)))
        shade = 0.55 + 0.6 * rng.random()
        col = tuple(int(min(255, c * shade)) for c in base) + (255,)
        d.polygon(pts, fill=col)
        # light rim on the sun side (right)
        d.line(pts[1:6], fill=tuple(int(min(255, c * shade * 1.35)) for c in base) + (200,), width=2)
    return img.filter(ImageFilter.GaussianBlur(0.5))


def shadow_sprite(size: int = 256) -> Image.Image:
    """Elongated shadow with the root end at x=0: dense at the plant, fading down
    the length of the throw.  Stretched horizontally at draw time, so a low sun
    gives a long streak instead of a symmetric puddle under the plant."""
    yy, xx = np.mgrid[0:size, 0:size]
    nx = xx / (size - 1)
    ny = (yy - size / 2) / (size * 0.5)
    half = 0.5 * np.clip(1.0 - nx, 0.03, 1.0) ** 0.8         # tapers down the throw
    across = np.exp(-((np.abs(ny) / np.maximum(half, 0.02)) ** 2) * 2.2)
    along = np.exp(-(((nx - 0.22) / 0.5) ** 2))              # soft at both ends
    alpha = np.clip(across * along, 0, 1)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.putalpha(Image.fromarray((alpha * 255).astype(np.uint8)))
    return out


# ------------------------------------------------------------- panorama -----
class Preset:
    def __init__(self, name, **kw):
        self.name = name
        self.__dict__.update(kw)


PRESETS = {
    "dawn": Preset(
        "cretaceous_dawn_360",
        zenith="#52738d", horizon="#ecc99b", sun_az=118.0, sun_el=8.5,
        sun_color="#ffd9a0", sun_glow=1.1, cloud_amount=0.5, cloud_dark="#7d8296",
        ridge_far="#7d8c99", ridge_mid="#4e606f", forest_near="#22301d",
        ground_a="#5f6036", ground_b="#393c24", ground_c="#7d7148",
        fog="#dccfb6", fog_scale=200.0, volcano_az=205.0, volcano_h=1650.0,
        plume=0.8, water=False, plant_density=1.0, ash=0.0,
    ),
    "swamp": Preset(
        "cretaceous_swamp_360",
        zenith="#46607a", horizon="#d8ae76", sun_az=248.0, sun_el=3.0,
        sun_color="#ffb96b", sun_glow=1.5, cloud_amount=0.42, cloud_dark="#5f5f70",
        ridge_far="#5f7078", ridge_mid="#3a4a50", forest_near="#18251a",
        ground_a="#3d4326", ground_b="#252b1b", ground_c="#4f5530",
        fog="#c6bfa4", fog_scale=140.0, volcano_az=40.0, volcano_h=900.0,
        plume=0.45, water=True, plant_density=1.4, ash=0.0,
    ),
    "ash": Preset(
        "cretaceous_ash_360",
        zenith="#3a3532", horizon="#b07a5c", sun_az=15.0, sun_el=5.0,
        sun_color="#ff9a53", sun_glow=1.9, cloud_amount=0.9, cloud_dark="#3a3233",
        ridge_far="#5e5049", ridge_mid="#3d332d", forest_near="#16130f",
        ground_a="#3b3228", ground_b="#221d18", ground_c="#4c3d2d",
        fog="#8f6d58", fog_scale=110.0, volcano_az=352.0, volcano_h=2100.0,
        plume=1.0, water=False, plant_density=0.85, ash=1.0,
    ),
}


def render(p: Preset, W=W, H=H, seed=7) -> Image.Image:
    rng = np.random.default_rng(seed)
    u = (np.arange(W, dtype=np.float32) + 0.5) / W
    v = (np.arange(H, dtype=np.float32) + 0.5) / H
    phi = (u * 2 - 1) * np.pi                        # -pi..pi, 0 = +Z
    theta = (0.5 - v) * np.pi                        # +pi/2..-pi/2
    PHI, THETA = np.meshgrid(phi, theta)

    up = THETA >= 0
    img = np.zeros((H, W, 3), dtype=np.float32)

    # ---------------- sky -------------------------------------------------
    t_up = np.clip(THETA / (np.pi / 2), 0, 1) ** 0.55
    sky = mix(hexc(p.horizon), hexc(p.zenith), t_up)
    band = np.exp(-np.clip(THETA, 0, None) / 0.10)
    sky = mix(sky, hexc(p.horizon) * 1.06, band * 0.75 * up)

    saz, sel = np.radians(p.sun_az), np.radians(p.sun_el)
    sun_dir = np.array([math.cos(sel) * math.sin(saz), math.sin(sel),
                        math.cos(sel) * math.cos(saz)], dtype=np.float32)
    dirs = np.stack([np.cos(THETA) * np.sin(PHI), np.sin(THETA),
                     np.cos(THETA) * np.cos(PHI)], axis=-1).astype(np.float32)
    cosang = np.clip(dirs @ sun_dir, -1, 1)
    glow = (np.clip(cosang, 0, 1) ** 16) * p.sun_glow * 0.75
    disk = np.clip((cosang - 0.99992) * 4200, 0, 1)
    sky += hexc(p.sun_color) * (glow * 0.8)[..., None] * up[..., None]
    sky += hexc(p.sun_color) * (disk * 0.85)[..., None] * up[..., None]

    # clouds: fractal noise sharpened into cumulus-ish masses
    cl = (0.62 * sample_tex(tileable_noise(512, 2.4, seed), u[None, :] * 3.0, v[:, None] * 8.0)
          + 0.38 * sample_tex(tileable_noise(512, 1.5, seed + 1), u[None, :] * 7.0, v[:, None] * 16.0))
    cl_mask = np.clip((cl - (1.02 - p.cloud_amount)) * 3.6, 0, 1) ** 0.8
    cl_mask *= np.clip(1.0 - THETA / (np.pi / 2), 0, 1) ** 1.2 * up
    sunlit = np.clip(cosang, 0, 1)[..., None]
    cloud_col = mix(hexc(p.cloud_dark), hexc(p.sun_color) * 1.08, sunlit * 0.9 + 0.08)
    cloud_col = cloud_col * (0.75 + 0.45 * cl[..., None])
    sky = mix(sky, cloud_col, cl_mask[..., None] * 0.95)

    # ---------------- ground ---------------------------------------------
    down = ~up
    th = np.where(down, THETA, -1e-4)
    with np.errstate(divide="ignore", invalid="ignore"):
        dist = -CAM_Y / np.sin(th)                   # ray/plane distance
    horiz = dist * np.cos(th)
    gx = horiz * np.sin(PHI)
    gz = horiz * np.cos(PHI)

    # multi-scale ground with a fake normal from the coarse octave
    big = sample_tex(tileable_noise(256, 2.3, seed + 11), gx / 30.0, gz / 30.0)
    med = sample_tex(tileable_noise(256, 2.0, seed + 12), gx / 8.0, gz / 8.0)
    fine = sample_tex(tileable_noise(256, 1.3, seed + 13), gx / 1.5, gz / 1.5)
    detail = np.exp(-horiz / 40.0)
    gb_y, gb_x = np.gradient(big)
    relief = gb_x * np.cos(PHI) + gb_y * np.sin(PHI)
    lam = np.clip(0.82 + 2.6 * relief * detail, 0.35, 1.5)

    ground = mix(hexc(p.ground_b), hexc(p.ground_a), np.clip(big * 1.7 - 0.25, 0, 1))
    ground = mix(ground, hexc(p.ground_c), np.clip((med - 0.55) * 2.4, 0, 1) * 0.75)
    ground *= (0.55 + 0.75 * (0.45 * big + 0.35 * med + 0.2 * fine * detail + 0.3 * detail))[..., None]
    ground *= lam[..., None]
    ground += hexc(p.sun_color) * (np.clip(cosang, 0, 1) ** 3 * 0.18)[..., None]
    ground *= (0.82 + 0.18 * np.clip(-THETA / 0.10, 0, 1))[..., None]

    if p.water:
        depth_w = np.clip(1.0 - horiz / 58.0, 0, 1) ** 0.3
        ripple = sample_tex(tileable_noise(256, 1.1, seed + 21), gx / 2.0, gz / 2.0)
        ripple2 = sample_tex(tileable_noise(256, 1.7, seed + 22), gx / 6.0, gz / 6.0)
        water = mix(hexc("#1f2a26"), hexc(p.horizon) * 0.62, 0.3 + 0.5 * ripple)
        water += hexc(p.sun_color) * (np.clip(cosang, 0, 1) ** 5 * (0.5 + 0.5 * ripple2))[..., None]
        ground = mix(ground, water, depth_w[..., None])

    img[down] = ground[down]

    fog_t = 1 - np.exp(-horiz / p.fog_scale)
    if p.water:
        fog_t = np.where(horiz > 30, fog_t, fog_t * 0.65)
    fog = hexc(p.fog)
    ground_img = mix(img, fog, fog_t * 0.96)
    img = np.where(down[..., None], ground_img, img)
    img[up] = sky[up]

    # ---------------- distant ridges -------------------------------------
    def ridge(radius, base_h, color, sad, alpha=1.0):
        rn = tileable_noise(512, 1.8, sad)
        xs = (np.mod(np.degrees(PHI) / 360.0, 1.0) * 511).astype(np.int32)
        prof = rn[int(0.5 * 511)][xs] ** 1.2
        el = np.arctan2((base_h * prof) - CAM_Y, radius)
        mask = (THETA < el) & (THETA > np.arctan2(-CAM_Y, radius))
        shade = 0.6 + 0.5 * prof
        col = hexc(color)[None, None, :] * shade[..., None]
        hazy = mix(col, hexc(p.fog), min(0.8, radius / 7000.0))
        m = mask[..., None] * alpha
        return np.where(m, mix(img, hazy, m), img)

    img = ridge(4200.0, 1050.0, p.ridge_far, seed + 31, 0.96)
    img = ridge(2400.0, 380.0, p.ridge_mid, seed + 32, 0.98)

    # ---------------- volcano --------------------------------------------
    vaz = np.radians(p.volcano_az)
    dphi = np.mod(PHI - vaz + np.pi, 2 * np.pi) - np.pi
    vdist = np.abs(dphi)
    cone_w = 0.06
    vr = 5200.0
    peak_el = math.atan2(p.volcano_h - CAM_Y, vr)
    cone = np.clip(1.0 - vdist / cone_w, 0, 1) ** 1.4
    vnoise = sample_tex(tileable_noise(256, 1.7, seed + 41),
                        np.mod(dphi * 9.0, 1.0), np.mod(THETA * 3.0, 1.0))
    el_cone = peak_el * cone * (0.88 + 0.26 * vnoise)
    vmask = (THETA < el_cone) & (THETA > -0.02) & (np.abs(dphi) < cone_w * 1.2)
    vcol = mix(hexc("#4a3f37"), hexc("#2c2622"), np.clip(vnoise * 1.3, 0, 1))
    vcol = mix(vcol, hexc(p.fog), 0.42)
    img = np.where(vmask[..., None], vcol * 0.9, img)
    img += hexc("#ff7a3c") * (np.exp(-(dphi**2) / 2e-5)
                              * np.exp(-((THETA - peak_el) ** 2) / 4e-5) * 0.5 * p.plume)[..., None]

    pl = tileable_noise(256, 2.1, seed + 51)
    plume_n = sample_tex(pl, np.mod(dphi * 3.2 + 0.5, 1.0), np.mod((THETA - peak_el) * 0.9, 1.0))
    plume_mask = np.clip(plume_n - 0.5, 0, 1) * 3.0
    plume_ext = np.clip((peak_el + 0.26 - THETA) / 0.32, 0, 1) * np.clip(
        (THETA - peak_el + 0.03) / 0.06, 0, 1)
    plume_mask *= np.exp(-(dphi / 0.24) ** 2) * plume_ext * p.plume
    img = mix(img, hexc(p.fog) * 0.8, np.clip(plume_mask, 0, 1) * 0.75)

    canvas = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGB")
    canvas = add_vegetation(canvas, p, rng, W, H, seed)

    if p.ash > 0:
        arr = np.asarray(canvas).astype(np.float32) / 255.0
        fleck = tileable_noise(512, 1.1, seed + 71)
        f = sample_tex(fleck, u[None, :] * 40, v[:, None] * 22)
        spark = np.clip((f - 0.78) * 5.0, 0, 1) * p.ash * 0.22
        arr = np.clip(arr + spark[..., None] * hexc("#cbb49a"), 0, 1)
        canvas = Image.fromarray((arr * 255).astype(np.uint8), "RGB")

    blur = canvas.filter(ImageFilter.GaussianBlur(7))
    arr = np.asarray(canvas).astype(np.float32) / 255.0
    bl = np.asarray(blur).astype(np.float32) / 255.0
    arr = np.clip(arr + bl * 0.22 * (arr > 0.72), 0, 1)
    # highlight roll-off (exponential shoulder) + gentle contrast curve; without it
    # the low sun clips to a flat white blob
    arr = 1.0 - np.exp(-arr * 1.45)
    arr = np.clip((arr - 0.5) * 1.09 + 0.5, 0, 1)
    dither = (np.random.default_rng(seed + 999).random(arr.shape[:2]) - 0.5) / 255.0
    arr = np.clip(arr + dither[..., None], 0, 1)
    return Image.fromarray((arr * 255).astype(np.uint8), "RGB")


def add_vegetation(canvas: Image.Image, p: Preset, rng, W: int, H: int, seed: int):
    """Project world-space plants into the equirect image, far to near."""
    lib = {
        "fern": [fern_sprite(seed + 60 + i, 512, "#2c3a1d") for i in range(4)],
        "cycad": [fern_sprite(seed + 70 + i, 448, "#33441c", bushiness=0.7, trunk=True) for i in range(3)],
        "tree": [araucaria_sprite(seed + 80 + i, 896, "#1e2b16", tight=0.7 + 0.14 * i) for i in range(9)],
        "far": [araucaria_sprite(seed + 90 + i, 640, "#1a2313", tight=0.6 + 0.12 * i) for i in range(7)],
        "grass": [grass_tuft(seed + 100 + i, 224, "#4c5327") for i in range(4)],
        "rock": [rock_sprite(seed + 110 + i, 256) for i in range(4)],
        "broad": [broadleaf_sprite(seed + 120 + i, 768, "#2b3520") for i in range(4)],
    }
    hi_sprite = {"fern": (0.9, 2.8), "cycad": (1.1, 3.4), "tree": (8.0, 30.0),
                 "far": (7.0, 24.0), "grass": (0.15, 0.55), "rock": (0.25, 1.5),
                 "broad": (5.0, 18.0)}
    counts = {"fern": 110, "cycad": 55, "tree": 26, "far": 190, "grass": 320,
              "rock": 150, "broad": 45}

    items = []
    for kind, (hmin, hmax) in hi_sprite.items():
        for _ in range(int(counts[kind] * p.plant_density)):
            if kind in ("fern", "cycad"):
                r = 0.9 + 31.0 * rng.random() ** 1.8
            elif kind == "grass":
                r = 0.5 + 17.0 * rng.random() ** 2.2
            elif kind == "rock":
                r = 1.6 + 22.0 * rng.random() ** 1.6
            elif kind in ("tree", "broad"):
                # clump the big trees instead of scattering them evenly
                r = 12.0 + 65.0 * rng.random() ** 1.1
            else:
                r = 55.0 + 240.0 * rng.random()
            if p.water and r < 40.0 and kind in ("fern", "cycad", "grass") and rng.random() < 0.8:
                continue                      # keep the swamp pool readable
            items.append((r, rng.uniform(-np.pi, np.pi),
                          hmin + (hmax - hmin) * rng.random(), kind))
    # pull trees into stands: nudge each tree towards the previous one
    trees = [it for it in items if it[3] == "tree"]
    for i in range(1, len(trees)):
        r0, a0, h0, k = trees[i]
        rp, ap, _, _ = trees[i - 1]
        if rng.random() < 0.55:
            trees[i] = (r0 * 0.35 + rp * 0.65, a0 * 0.35 + ap * 0.65, h0, k)
    items = [it for it in items if it[3] != "tree"] + trees
    items.sort(key=lambda it: -it[0])

    sh = shadow_sprite(128)
    sun_az = math.radians(p.sun_az)

    def v_of(el):
        return (0.5 - el / np.pi) * H

    for r, a, hgt, kind in items:
        spr = lib[kind][int(rng.integers(0, len(lib[kind])))]
        if rng.random() < 0.5:
            spr = spr.transpose(Image.FLIP_LEFT_RIGHT)
        el_base = math.atan2(-CAM_Y, r)
        el_top = math.atan2(hgt - CAM_Y, r)
        ph = max(2, int(v_of(el_base) - v_of(el_top)))
        half_w = hgt * 0.55 * (spr.width / spr.height)
        pw = max(2, int((2 * math.atan2(half_w, max(r, 0.6))) / (2 * math.pi) * W))
        if ph < 3 or pw < 3:
            continue
        s = spr.resize((pw, ph), Image.LANCZOS)

        # per-instance colour jitter + sun-facing brightness
        arr = np.asarray(s).astype(np.float32) / 255.0
        jit = (0.86 + 0.26 * rng.random(), 0.9 + 0.2 * rng.random(), 0.84 + 0.24 * rng.random())
        face = 0.78 + 0.3 * math.cos(a - sun_az)
        arr[..., :3] *= np.array(jit, dtype=np.float32) * face
        s = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), "RGBA")

        fog_a = min(0.9, 1 - math.exp(-r / (p.fog_scale * 0.75)))
        if fog_a > 0.05:
            fg = tuple(int(c * 255) for c in hexc(p.fog))
            tint = Image.new("RGBA", s.size, fg + (0,))
            alpha = np.asarray(s)[..., 3].astype(np.float32) / 255.0
            tint.putalpha(Image.fromarray((alpha * fog_a * 255).astype(np.uint8)))
            s = Image.alpha_composite(s, tint)

        ux = (a + math.pi) / (2 * math.pi) * W
        uy = v_of(el_base)

        # contact shadow: only for the near/mid plants. A 24 m tree at 300 m would
        # otherwise throw a 160 m smear that reads as a dark band on the horizon.
        if 4.0 <= r < 55.0 and kind != "far":
            sun_el = math.radians(max(p.sun_el, 4.0))
            world_len = hgt / math.tan(sun_el)
            sh_px = max(3, int((2 * math.atan2(world_len / 2.0, max(r, 0.8))) / (2 * math.pi) * W))
            sh_px = min(sh_px, int(W * 0.07))   # cap the angular span
            shh = max(3, int(sh_px * 0.24))
            shadow = sh.resize((sh_px, shh), Image.LANCZOS)
            sa = np.asarray(shadow).astype(np.float32)
            fade = min(1.0, max(0.0, (55.0 - r) / 30.0))
            shadow.putalpha(Image.fromarray(
                np.clip(sa[..., 3] * 0.45 * fade * (1 - fog_a * 0.85), 0, 255).astype(np.uint8)))
            # the sprite has its root at x=0: flip it and anchor accordingly so the
            # shadow always falls away from the sun
            away = math.sin(a - sun_az + math.pi)
            if away < 0:
                shadow = shadow.transpose(Image.FLIP_LEFT_RIGHT)
                x0 = ux - sh_px
            else:
                x0 = ux
            by = int(uy - shh * 0.5)
            for wrap in (0, -W, W):
                bx = int(x0 + wrap)
                if bx + sh_px > 0 and bx < W:
                    canvas.paste(shadow, (bx, by), shadow)

        for wrap in (0, -W, W):
            x = int(ux - pw / 2 + wrap)
            y = int(uy - ph)
            if x + pw < 0 or x > W:
                continue
            canvas.paste(s, (x, y), s)
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="all", choices=list(PRESETS) + ["all"])
    ap.add_argument("--width", type=int, default=W)
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    names = list(PRESETS) if args.preset == "all" else [args.preset]
    for i, n in enumerate(names):
        p = PRESETS[n]
        im = render(p, W=args.width, H=args.width // 2, seed=11 + i * 3)
        path = os.path.join(OUT, f"{p.name}.jpg")
        im.save(path, quality=88, optimize=True, progressive=True)
        print(f"{path}  {os.path.getsize(path)/1e6:.2f} MB  {im.size}")


if __name__ == "__main__":
    main()
