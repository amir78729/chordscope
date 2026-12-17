# Isolated Model Worker

The HTDemucs worker is intentionally separate from `backend/.venv` so optional
model dependencies cannot alter deterministic chord, key, or tempo analysis.

For the initial macOS arm64 prototype, create the worker at the configured
application data root:

```bash
python3.11 -m venv "$CHORDSCOPE_DATA_DIR/model-runtime/htdemucs-py311"
"$CHORDSCOPE_DATA_DIR/model-runtime/htdemucs-py311/bin/python" -m pip install \
  torch==2.8.0 demucs==4.1.0 soundfile==0.13.1
```

Then install the explicitly pinned model asset:

```bash
cd backend
"$CHORDSCOPE_DATA_DIR/model-runtime/htdemucs-py311/bin/python" \
  -m app.separation.assets install --model htdemucs --data-root "$CHORDSCOPE_DATA_DIR"
```

The source installer validates the expected asset size and SHA-256 before
publishing it. The model weights remain a private local prototype asset: the
upstream project says their license is unclear, so do not redistribute them.

Generate `model-worker-macos-arm64.lock` only from the known-good installed
worker after `pip check`; it records the empirical environment rather than
pretending the planning pins are a complete resolver lock. Do not commit the
worker environment, model weights, downloaded wheels, stems, or evaluation
audio.
