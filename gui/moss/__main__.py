"""Launch the Kohaku Gems Web GUI directly in MOSS-Image mode."""

from __future__ import annotations

import sys

from gui.web.cli import main

if __name__ == "__main__":
    main(["--mode", "moss", *sys.argv[1:]])
