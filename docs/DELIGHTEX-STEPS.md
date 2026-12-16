# Putting the kit into Delightex

Delightex Edu has no import of whole scenes — only individual assets. Order matters:
ground first, environment second, creatures last, otherwise you are dragging things
around a scene whose scale is already wrong.

## 0. Before you start

- Free account at <https://edu.delightex.com> (browser, WebGL-capable; Chrome/Firefox/Safari).
- Create a new project, empty scene.
- Per-model limit is 50 MB and the importer does not accept normal/specular maps on FBX.
  Nothing here is near the limit (largest file: 2.1 MB).

## 1. Ground

1. **Upload** (left panel) → **3D model** → `environment/cretaceous_ground_patch.glb`.
2. Drop it in the scene, then in the object inspector set **scale 1.0** — the file is
   authored in metres, so it arrives at 64 × 64 m.
3. Position it at the origin, rotate Y to taste. Build everything else on top of it.
4. If the water plane renders opaque or oddly, that is Delightex's material handling of
   transparency via glTF; nudge the object 2 cm up, or replace the water with a flat
   Delightex shape and colour it yourself.

## 2. Environment

1. **Upload** → **360 image** → pick one of:
   - `backgrounds/cretaceous_dawn_360.jpg` — dawn valley, volcano with ash plume (brightest, safest for school)
   - `backgrounds/cretaceous_swamp_360.jpg` — dusk wetland with open water
   - `backgrounds/cretaceous_ash_360.jpg` — dark ash sky, low orange sun (dramatic, dim)
2. Select it in the scene's environment/background slot (Environment → 360° image).
3. Set **orientation** so the sun sits where you want it for the shot; the panorama is
   seamless at 0°/360°, so any rotation is safe.
4. Match your scene lighting to the plate: dawn preset ≈ warm key from azimuth 118°,
   low; swamp ≈ backlight from 248°; ash ≈ dim, orange, from ~350°.

## 3. Dinosaurs

1. **Upload** → **3D model** → one file per species:

   | file | length | height | notes |
   |---|---|---|---|
   | `t_rex.glb` | 12.3 m | 6.0 m | the hero; put it 15–20 m from the camera |
   | `velociraptor.glb` | 2.4 m | 1.0 m | pack animal — place 3+ |
   | `triceratops.glb` | 9.0 m | 4.2 m | |
   | `stegosaurus.glb` | 9.0 m | 4.1 m | rust plates read well at distance |
   | `apatosaurus.glb` | 21.0 m | 4.9 m | the neck is the silhouette — keep it clear of trees |
   | `parasaurolophus.glb` | 9.5 m | 4.6 m | ochre crest |

2. **Scale 1.0 in Delightex = 1 m**, so do not rescale the models; scale the *scene* instead.
3. All six face **−Z** and stand with feet at **y = 0**.
4. Animations: each file carries 6 clips (`Idle`, `Walk`, `Run`, `Attack`, `Jump`, `Death`).
   Use CoBlocks → object → **play animation** (or the animation dropdown in the inspector).
   glTF animation support in Delightex is partial: skeletal clips generally play, but if a
   clip is missing from the dropdown, re-upload the same file as `.gltf` instead of `.glb`
   — the JSON flavour sometimes exposes them where the binary one doesn't.

## 4. Scene craft that makes it look like the films

- **Distance haze**: Delightex fog + a low sun gives the backlit look; keep the camera low
  (1.5–1.7 m) so the horizon sits high in frame.
- **Silhouettes beat detail**: place big animals against the bright part of the sky.
- **Rain/dust particles** in the particle tool, dense and small, sell scale cheaply.
- Keep one species per shot. Six dinosaurs in one frame reads as a toy box.

## 5. Sharing

Publish → link, or share into a class/assignment. Test the link on a Chromebook before
class; the 4096×2048 panoramas decode fine but older hardware dislikes heavy particle
effects more than it dislikes the panoramas.
