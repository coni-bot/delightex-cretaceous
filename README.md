# Cretaceous kit for Delightex

Uploadable assets for building a dinosaur world in [Delightex Edu](https://www.delightex.com/edu)
(formerly CoSpaces Edu), generated on this machine:

- **6 animated dinosaurs** — glTF 2.0 (`.glb` + single-file `.gltf` fallback), real-world
  lengths, Jurassic-World-ish palettes, all with Idle/Walk/Run/Attack/Jump/Death clips
- **3 × 360° Cretaceous backgrounds** — 4096×2048 equirectangular JPEG, ready for
  *Upload → 360 image*
- **1 Cretaceous ground patch** — 64 × 64 m heightfield with a river, cycads, tree ferns,
  araucarias and boulders as a single 96 k-tri model

Everything here is either public domain (source models, CC0) or procedurally generated
by the scripts in `scripts/`. See `CREDITS.md` for attribution and `docs/ASSETS.md` for
the verified inventory.

## Be clear about what this is

Delightex is a cloud editor with no file format and no API, so a world cannot be written
into it from outside. What it *does* accept is uploaded assets. So this kit produces the
two things that carry a scene: **models** and **360° environments**. Scene layout, CoBlocks
logic and grading still happen in the browser, by you.

The dinosaurs are the best legally usable rigged set available (Quaternius, CC0, via
poly.pizza) with a colour/scale/material pass — muted olive/brown/slate hides, metallic 0,
roughness 0.75, film-proportioned sizes (12.3 m rex, 2.4 m raptor). They are **1.2–2.3 k
triangle low-poly**, so they read as *stylized* Cretaceous, not as ILM assets. Nothing
procedural can close that gap; if you need film-grade creatures, the options are licensed
scans or commissioned sculpts.

## Layout

```
models/dinosaurs/    <- upload these (glb first, gltf if the importer balks)
  _source/           <- untouched downloads, for provenance
backgrounds/         <- 360° images
environment/         <- ground patch
previews/            <- contact sheet + panorama thumbnails
scripts/             <- generators (regenerate anything here)
docs/                <- asset inventory, Delightex upload steps
```

## Regenerate

```bash
python3 -m venv .venv && .venv/bin/pip install trimesh numpy pillow matplotlib
.venv/bin/python scripts/prepare_dinosaurs.py --gltf     # retint + rescale rigs
.venv/bin/python scripts/make_panorama.py                # 3 equirect panos (~5 min)
.venv/bin/python scripts/make_terrain.py                 # ground patch
.venv/bin/python scripts/render_previews.py              # contact sheet
.venv/bin/python scripts/check_assets.py                 # validate + docs/ASSETS.md
```

Palettes, target lengths and panorama presets are plain dicts at the top of
`prepare_dinosaurs.py` / `make_panorama.py` — edit and re-run, nothing is baked in.

## In Delightex

`docs/COBLOCKS-RECIPES.md` — CoBlocks recipes for the scene: non-sliding walk cycles,
keyboard walk with camera handling, the raptor pack that follows the player (three anchors
parented to the player, speed ramp, lunge, disengage), camera triggers with a shot list,
a cinematic intro, an ambient herd, and a table of the CoBlocks traps that cost the most
time.

See `docs/DELIGHTEX-STEPS.md`. Short version: project → *Upload → 3D model* for each
`.glb`; *Upload → 360 image* for a panorama, then set it as the environment; place the
ground patch first so the dinosaurs have something to stand on.
