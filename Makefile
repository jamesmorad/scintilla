# Scintilla build. Run `make` for the list of targets.
#
# Hardware targets need KiCad 10 (kicad-cli and its bundled Python); everything else runs in the
# project's uv environment. Override tool paths with KICAD_CLI / KICAD_PYTHON if KiCad is not in
# /Applications.

BOARDS := module breakout led_board
PY     := uv run --quiet python

.DEFAULT_GOAL := help
.PHONY: help all hardware $(BOARDS) bom order-check simulation geant4 mechanical scene site serve check clean

help: ## List targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-z_-]+:.*## / {printf "  \033[1m%-13s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

all: hardware bom simulation mechanical scene site ## Rebuild everything

hardware: $(BOARDS) ## Build all boards: schematic, ERC, layout, DRC, fab files, renders

$(BOARDS):
	@python3 tools/build_board.py $@

bom: ## Per-board BOMs and the combined DigiKey order
	@python3 tools/bom.py

order-check: ## Check stock and lifecycle of every order line (needs DigiKey API keys in .env)
	@python3 tools/digikey.py order

simulation: ## Run the SPICE studies (needs ngspice)
	@$(PY) simulation/run.py

geant4: ## Geant4 gamma simulation: spectra and rates for the salt tub and the Cs-137 disc (needs ~/.geant4_pybind data)
	@$(PY) simulation/geant4/sim.py salt 20000000
	@$(PY) simulation/geant4/sim.py disc 4000000
	@$(PY) simulation/geant4/analyze.py

mechanical: ## Generate the printed dark-box parts and run the fit checks
	@$(PY) mechanical/dark_box/make_parts.py
	@$(PY) mechanical/dark_box/render.py
	@cd mechanical/dark_box && $(PY) box_model.py && $(PY) drawing.py

scene: ## Export the 3D scene used by the website viewer
	@$(PY) tools/build_scene.py

site: ## Build the website into site/dist
	@$(PY) site/build.py

serve: site ## Build the website and serve it on http://localhost:8000
	@python3 -m http.server 8000 -d site/dist

check: ## Rebuild every board without renders; fails on any ERC, DRC or parity issue
	@for b in $(BOARDS); do python3 tools/build_board.py $$b --no-render || exit 1; done

clean: ## Remove the website build
	@rm -rf site/dist
