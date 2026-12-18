# ChordScope local development tasks.
#
# make dev          Start the FastAPI backend and the Vite frontend together.
# make dev-backend  Start only the API (http://127.0.0.1:9477).
# make dev-frontend Start only the Vite UI (http://127.0.0.1:9441).
# make setup        Create the backend venv and install backend/frontend deps.

SHELL := /bin/bash

# Optional machine-local overrides (gitignored), e.g. a model worker interpreter:
#   CHORDSCOPE_MODEL_PYTHON=/path/to/model-runtime/htdemucs-py311/bin/python
-include .env.local
export CHORDSCOPE_MODEL_PYTHON

BACKEND_DIR := backend
FRONTEND_DIR := frontend
VENV_DIR := $(BACKEND_DIR)/.venv
PYTHON ?= python3
VENV_PYTHON := $(abspath $(VENV_DIR))/bin/python
API_HOST ?= 127.0.0.1
API_PORT ?= 9477
FRONTEND_PORT ?= 9441

.DEFAULT_GOAL := help
.PHONY: help setup install install-backend install-frontend dev dev-backend dev-frontend desktop desktop-build

help:
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

setup: install ## Alias for `make install`.

install: install-backend install-frontend ## Install backend and frontend dependencies.

install-backend: $(VENV_DIR)/pyvenv.cfg ## Create the venv and install the backend with dev extras.
	$(VENV_PYTHON) -m pip install --upgrade pip
	$(VENV_PYTHON) -m pip install -e './$(BACKEND_DIR)[dev]'

$(VENV_DIR)/pyvenv.cfg:
	$(PYTHON) -m venv $(VENV_DIR)

install-frontend: ## Install frontend dependencies.
	cd $(FRONTEND_DIR) && npm install

dev: ## Run the backend and frontend dev servers together (Ctrl-C stops both).
	@$(VENV_PYTHON) -c "import uvicorn" 2>/dev/null \
		|| { echo "Backend dependencies are missing. Run 'make install' first."; exit 1; }
	@[ -d $(FRONTEND_DIR)/node_modules ] \
		|| { echo "Frontend dependencies are missing. Run 'make install' first."; exit 1; }
	@echo "Starting backend on http://$(API_HOST):$(API_PORT) and frontend on http://localhost:$(FRONTEND_PORT)"
	@trap 'kill 0' INT TERM; \
	( cd $(BACKEND_DIR) && exec $(VENV_PYTHON) -m uvicorn app.main:app --host $(API_HOST) --port $(API_PORT) --reload ) & \
	( cd $(FRONTEND_DIR) && exec npm run dev ) & \
	wait

dev-backend: ## Run only the FastAPI dev server.
	@$(VENV_PYTHON) -c "import uvicorn" 2>/dev/null \
		|| { echo "Backend dependencies are missing. Run 'make install' first."; exit 1; }
	cd $(BACKEND_DIR) && exec $(VENV_PYTHON) -m uvicorn app.main:app --host $(API_HOST) --port $(API_PORT) --reload

dev-frontend: ## Run only the Vite dev server.
	@[ -d $(FRONTEND_DIR)/node_modules ] \
		|| { echo "Frontend dependencies are missing. Run 'make install' first."; exit 1; }
	cd $(FRONTEND_DIR) && exec npm run dev

desktop: ## Open the desktop app (automatically starts/stops its own API).
	cd $(FRONTEND_DIR) && npm run tauri -- dev

desktop-build: ## Build an installer for this OS (requires Rust and packaging extras).
	$(VENV_PYTHON) scripts/build_sidecar.py
	cd $(FRONTEND_DIR) && npm run tauri -- build --config tauri.release.conf.json
