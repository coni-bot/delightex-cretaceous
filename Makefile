PY := .venv/bin/python
PIP := .venv/bin/pip

.PHONY: all venv dinos panos terrain previews check clean

all: venv dinos panos terrain previews check

venv:
	python3 -m venv .venv
	$(PIP) -q install --upgrade pip trimesh numpy pillow matplotlib

dinos:
	$(PY) scripts/prepare_dinosaurs.py --gltf

panos:
	$(PY) scripts/make_panorama.py

terrain:
	$(PY) scripts/make_terrain.py

previews:
	$(PY) scripts/render_previews.py
	$(PY) -c "import sys; sys.path.insert(0,'scripts'); import render_previews as r; \
r.single('previews/ground_patch.png','environment/cretaceous_ground_patch.glb', azimuth=35, \
title='Cretaceous ground patch - 64x64 m', figsize=(12,8))"

check:
	$(PY) scripts/check_assets.py

clean:
	rm -rf .venv previews/_debug*.png
