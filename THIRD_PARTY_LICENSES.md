# Third-Party License Review

ChordScope's own source code is MIT-licensed (see [LICENSE](LICENSE)). This file records
the licenses of the third-party code that ships inside ChordScope desktop builds and what
each license requires. It is an engineering review, not legal advice.

Reviewed: 2026-12-22, ChordScope 0.1.5, from `backend/.venv` (macOS arm64),
`frontend/package-lock.json` (production dependencies), and `cargo metadata` for
`src-tauri`.

## Summary

- No GPL-only, AGPL, or non-commercial license ships in the desktop build. Every shipped
  license is compatible with releasing ChordScope under MIT.
- Releases must include third-party notices and license texts. Builds up to v0.1.5 do not
  include them yet (see [Open actions](#open-actions)).
- FFmpeg is **not** bundled. The backend calls a user-installed `ffmpeg` from `PATH`
  (`backend/app/stems.py`), so ChordScope has no FFmpeg distribution obligations.
- The optional local model worker (Demucs, PyTorch) is installed separately and is not part
  of this review. Its weight licensing is still unclear upstream; see `README.md`.

## Shipped components

### Python sidecar (PyInstaller bundle, `scripts/build_sidecar.py`)

| Component | License | Obligation |
| --- | --- | --- |
| CPython runtime | PSF-2.0 | Include license text |
| FastAPI, pydantic, anyio, h11, python-multipart, uvicorn, starlette, httptools, uvloop, watchfiles, websockets | MIT / BSD-3-Clause / Apache-2.0 | Include notices |
| numpy, scipy, scikit-learn, joblib, threadpoolctl, numba, llvmlite, psutil | BSD / Apache-2.0 WITH LLVM-exception | Include notices |
| librosa, audioread, pooch, lazy-loader, msgpack, decorator | ISC / MIT / BSD / Apache-2.0 | Include notices |
| **libsndfile** (bundled inside the `soundfile` wheel) | **LGPL-2.1-or-later** | Include LGPL text and a source link; allow users to replace the library |
| **python-soxr / libsoxr** (`--collect-all soxr`) | **LGPL-2.1-or-later** | Same as libsndfile |
| libgfortran, libgcc_s (bundled with scipy wheels) | GPL-3.0 WITH GCC Runtime Library Exception | The exception allows bundling; include notice |
| libquadmath (bundled with scipy wheels) | LGPL-2.1-or-later | Include LGPL text and a source link |
| certifi (bundled only if imported) | MPL-2.0 | Used unmodified; include notice and a source link |

On LGPL replaceability: the sidecar is a PyInstaller one-file executable, so users can't
easily swap a library inside it. Users can still rebuild the sidecar with a modified
libsndfile or libsoxr using the MIT-licensed `scripts/build_sidecar.py`. The notices must
say so and link to the library sources.

### Frontend bundle (`frontend/dist`)

| Component | License | Obligation |
| --- | --- | --- |
| React, react-router, Radix UI, lucide-react, wavesurfer.js, class-variance-authority, and other runtime packages | MIT / ISC / Apache-2.0 / BSD | Include notices |
| Geist font (`@fontsource-variable/geist`) | OFL-1.1 | Include the font copyright and OFL text; do not sell the font on its own |

Build-only packages that do not ship (`lightningcss` MPL-2.0, `caniuse-lite` CC-BY-4.0,
`BlueOak-1.0.0` utilities, Vite, TypeScript, Tailwind CLI) need no notice.

### Tauri shell (`src-tauri`)

About 200 crates. Almost all are `MIT OR Apache-2.0`. Others: Unicode-3.0 (ICU crates),
MPL-2.0 (`cssparser`, `selectors`, `dtoa-short`, `option-ext`, used unmodified),
BSD-3-Clause (`alloc-stdlib`), and Zlib (`zlib-rs`, `foldhash`). All are compatible;
include notices.

### Build tools (not shipped)

PyInstaller is GPL-2.0 with a bootloader exception, which explicitly allows distributing
bundled applications under any license. Ruff, mypy, pytest, and the Rust toolchain are not
shipped.

## Open actions

1. Generate a notices file during release packaging (for example with `pip-licenses`,
   `license-checker`, and `cargo-about`). Bundle it with each installer and include the
   LGPL-2.1 and OFL-1.1 texts.
2. Link to the exact libsndfile, libsoxr, and libquadmath source versions in that file.
3. Repeat this review when dependencies change or a new platform target is added. Linux
   and Windows wheels may bundle different native libraries.
