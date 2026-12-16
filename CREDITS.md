# Credits and licences

## 3D dinosaur models

Source: **Quaternius** — *Animated Dinosaurs Pack*, distributed via
[poly.pizza](https://poly.pizza/u/Quaternius).

- T-Rex, Velociraptor, Triceratops, Stegosaurus, Apatosaurus, Parasaurolophus
- Licence: **CC0 1.0 Universal (public domain)** — no attribution required, commercial
  use allowed
- Untouched downloads live in `models/dinosaurs/_source/` for provenance
- Modifications by `scripts/prepare_dinosaurs.py`: material colours replaced with
  custom palettes, metallic/roughness corrected, uniformly rescaled, asset metadata added.
  Geometry, rigs and animation clips are unmodified.

poly.pizza model pages: `https://poly.pizza/m/UYtneO5FpF` (T-Rex), `/m/cnlGH2UcDd`
(Velociraptor), `/m/IGvrUqGrRM` (Triceratops), `/m/eFcNbOlpvl` (Stegosaurus),
`/m/fvo0x8Zk3z` (Apatosaurus), `/m/KeeQrrouRK` (Parasaurolophus).

## Procedurally generated content

- `backgrounds/*.jpg` — ray-traced equirectangular panoramas, `scripts/make_panorama.py`
- `environment/cretaceous_ground_patch.glb` — heightfield, vegetation and boulders,
  `scripts/make_terrain.py`
- `previews/*` — CPU renders, `scripts/render_previews.py`
- `scripts/*` — original code

No third-party textures, photos, skyboxes or music are included. Everything is synthesised
from noise functions and primitive geometry, so there is nothing to clear.
Treat these as yours to use, modify and redistribute.

## Not included, deliberately

No assets from the *Jurassic Park* / *Jurassic World* films. Those creature designs,
sounds and logos are Universal's intellectual property; putting them in a school project
and publishing it to a gallery would be a straightforward infringement. The palette and
proportions here are an homage to the *look* of those films, built from public-domain
source models.
