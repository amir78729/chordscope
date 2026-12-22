"""PyInstaller entrypoint (absolute import also supports source execution)."""

import multiprocessing
import os


def main() -> None:
    # The PyPI Numba wheel includes an optional TBB extension, but PyInstaller
    # cannot resolve its optional tbb12.dll on Windows. ChordScope does not
    # need TBB; workqueue is deterministic and avoids that startup dependency.
    os.environ.setdefault("NUMBA_THREADING_LAYER", "workqueue")
    from app.desktop import main as desktop_main

    desktop_main()

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
