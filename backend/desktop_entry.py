"""PyInstaller entrypoint (absolute import also supports source execution)."""

import multiprocessing

from app.desktop import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
